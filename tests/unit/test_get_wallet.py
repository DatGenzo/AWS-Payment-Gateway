"""Kiểm thử pg-get-wallet bằng dữ liệu giả, không cần tài khoản AWS."""

import json
from decimal import Decimal

from backend.get_wallet import lambda_function as wallet


def fake_get_item(wallet_id):
    if wallet_id == "W001":
        return {
            "walletId": "W001",
            "balance": Decimal("1000000"),
            "ownerName": "Test User 1",
        }
    return None


def no_read(wallet_id):
    raise AssertionError(f"Không được đọc DynamoDB cho ví {wallet_id}")


def test_200_own_wallet():
    result = wallet.handle("W001", "W001", fake_get_item)
    assert result["statusCode"] == 200
    assert result["headers"]["Content-Type"] == "application/json"
    body = json.loads(result["body"])
    assert body == {"walletId": "W001", "balance": 1_000_000}
    assert type(body["balance"]) is int


def test_400_missing_id():   
    result = wallet.handle(None, "W001", no_read)
    assert result["statusCode"] == 400
    assert json.loads(result["body"]) == {"error": "BAD_REQUEST"}


def test_403_other_wallet():
    result = wallet.handle("W002", "W001", no_read)
    assert result["statusCode"] == 403
    assert json.loads(result["body"]) == {"error": "FORBIDDEN_WALLET"}


def test_404_missing_wallet():
    # Hai mã phải trùng nhau để vượt qua bước kiểm tra chủ ví.
    result = wallet.handle("W999", "W999", fake_get_item)
    assert result["statusCode"] == 404
    assert json.loads(result["body"]) == {"error": "WALLET_NOT_FOUND"}


def test_lambda_reads_proxy_event(monkeypatch):
    monkeypatch.setattr(wallet, "get_item", fake_get_item)
    event = {
        "pathParameters": {"id": "W001"},
        "requestContext": {"authorizer": {"walletId": "W001"}},
    }
    result = wallet.lambda_handler(event, None)
    assert result["statusCode"] == 200
    assert json.loads(result["body"])["walletId"] == "W001"


def test_lambda_missing_authorizer(monkeypatch):
    monkeypatch.setattr(wallet, "get_item", no_read)
    event = {"pathParameters": {"id": "W001"}}
    result = wallet.lambda_handler(event, None)
    assert result["statusCode"] == 403
    assert json.loads(result["body"]) == {"error": "FORBIDDEN_WALLET"}
