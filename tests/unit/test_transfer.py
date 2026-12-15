"""Kiểm thử pg-transfer bằng client DynamoDB giả, không cần tài khoản AWS."""

import json

import pytest

from backend.transfer import lambda_function as transfer


def make_event(body=None, key="key-001", caller="W001", raw_body=None):
    headers = {"Idempotency-Key": key} if key is not None else {}
    return {
        "headers": headers,
        "body": raw_body if raw_body is not None else json.dumps(body),
        "requestContext": {"authorizer": {"walletId": caller}},
    }


VALID = {"from": "W001", "to": "W002", "amount": 50000}


def status_and_body(result):
    return result["statusCode"], json.loads(result["body"])


# ---------- validate_request ----------

def test_valid_request():
    data, err = transfer.validate_request(make_event(VALID))
    assert err is None
    assert data == {"from": "W001", "to": "W002", "amount": 50000, "key": "key-001"}


def test_header_is_case_insensitive():
    event = make_event(VALID, key=None)
    event["headers"] = {"idempotency-key": "abc"}
    data, err = transfer.validate_request(event)
    assert err is None and data["key"] == "abc"


@pytest.mark.parametrize(
    "event",
    [
        make_event(VALID, key=None),                                   # thiếu key
        make_event(VALID, key="   "),                                  # key rỗng
        make_event(VALID, key="x" * 129),                              # key quá dài
        make_event(raw_body="not-json"),                               # body không phải JSON
        make_event(raw_body="[1, 2]"),                                 # JSON không phải object
        make_event({"to": "W002", "amount": 1}),                       # thiếu from
        make_event({"from": "W001", "amount": 1}),                     # thiếu to
        make_event({"from": "W001", "to": "W002", "amount": 0}),       # amount = 0
        make_event({"from": "W001", "to": "W002", "amount": -5}),      # amount âm
        make_event({"from": "W001", "to": "W002", "amount": 10.5}),    # số thực
        make_event({"from": "W001", "to": "W002", "amount": "100"}),   # chuỗi
        make_event({"from": "W001", "to": "W002", "amount": True}),    # bool
        make_event({"from": "W001", "to": "W001", "amount": 100}),     # from == to
    ],
)
def test_bad_requests_return_400(event):
    data, err = transfer.validate_request(event)
    assert data is None
    assert status_and_body(err)[0] == 400


def test_other_wallet_returns_403():
    data, err = transfer.validate_request(make_event(VALID, caller="W002"))
    assert status_and_body(err) == (403, {"error": "FORBIDDEN_WALLET"})


def test_missing_authorizer_context_returns_403():
    event = make_event(VALID)
    event["requestContext"] = {}
    _, err = transfer.validate_request(event)
    assert status_and_body(err)[0] == 403


# ---------- build_transact_items ----------

def test_transact_items_order_and_conditions():
    data = {"from": "W001", "to": "W002", "amount": 50000, "key": "k1"}
    items = transfer.build_transact_items(data, "TX-1", "2026-12-15T00:00:00+00:00", 1000)
    assert [list(i)[0] for i in items] == ["Update", "Update", "Put", "Put"]
    assert items[0]["Update"]["Key"] == {"walletId": {"S": "W001"}}
    assert "balance >= :amt" in items[0]["Update"]["ConditionExpression"]
    assert items[1]["Update"]["Key"] == {"walletId": {"S": "W002"}}
    assert items[2]["Put"]["TableName"] == transfer.TRANSACTIONS_TABLE
    idem = items[3]["Put"]
    assert idem["Item"]["expiresAt"] == {"N": str(1000 + 86400)}
    assert idem["ReturnValuesOnConditionCheckFailure"] == "ALL_OLD"
    assert items[0]["Update"]["ExpressionAttributeValues"][":amt"] == {"N": "50000"}


# ---------- map_cancellation ----------

def reasons(*codes, item3=None):
    result = [{"Code": c} for c in codes]
    if item3 is not None:
        result[3]["Item"] = item3
    return result


def test_map_duplicate_key():
    r = reasons("None", "None", "None", "ConditionalCheckFailed", item3={"txId": {"S": "TX-old"}})
    assert status_and_body(transfer.map_cancellation(r)) == (409, {"error": "DUPLICATE_REQUEST", "txId": "TX-old"})


def test_map_duplicate_wins_over_insufficient():
    r = reasons("ConditionalCheckFailed", "None", "None", "ConditionalCheckFailed", item3={"txId": {"S": "TX-old"}})
    assert status_and_body(transfer.map_cancellation(r))[1]["error"] == "DUPLICATE_REQUEST"


def test_map_insufficient_funds():
    r = reasons("ConditionalCheckFailed", "None", "None", "None")
    assert status_and_body(transfer.map_cancellation(r)) == (422, {"error": "INSUFFICIENT_FUNDS"})


def test_map_wallet_not_found():
    r = reasons("None", "ConditionalCheckFailed", "None", "None")
    assert status_and_body(transfer.map_cancellation(r)) == (404, {"error": "WALLET_NOT_FOUND"})


def test_map_transaction_conflict():
    r = reasons("TransactionConflict", "None", "None", "None")
    code, body = status_and_body(transfer.map_cancellation(r))
    assert (code, body["error"]) == (409, "CONFLICT")


def test_map_unknown_returns_none():
    assert transfer.map_cancellation(reasons("ValidationError", "None", "None", "None")) is None


# ---------- lambda_handler với client giả ----------

class FakeCanceled(Exception):
    def __init__(self, reasons_list):
        super().__init__("TransactionCanceledException")
        self.response = {
            "Error": {"Code": "TransactionCanceledException"},
            "CancellationReasons": reasons_list,
        }


class FakeClient:
    def __init__(self, raise_exc=None):
        self.raise_exc = raise_exc
        self.calls = []

    def transact_write_items(self, TransactItems):
        self.calls.append(TransactItems)
        if self.raise_exc:
            raise self.raise_exc
        return {}


def test_handler_success_201():
    client = FakeClient()
    code, body = status_and_body(transfer.lambda_handler(make_event(VALID), None, client=client))
    assert code == 201
    assert body["txId"].startswith("TX-") and body["amount"] == 50000
    assert len(client.calls) == 1 and len(client.calls[0]) == 4


def test_handler_does_not_call_dynamodb_on_bad_request():
    client = FakeClient()
    transfer.lambda_handler(make_event(VALID, caller="W002"), None, client=client)
    assert client.calls == []


def test_handler_insufficient_422():
    client = FakeClient(FakeCanceled(reasons("ConditionalCheckFailed", "None", "None", "None")))
    assert transfer.lambda_handler(make_event(VALID), None, client=client)["statusCode"] == 422


def test_handler_unexpected_error_500():
    client = FakeClient(RuntimeError("boom"))
    code, body = status_and_body(transfer.lambda_handler(make_event(VALID), None, client=client))
    assert (code, body) == (500, {"error": "INTERNAL_ERROR"})
