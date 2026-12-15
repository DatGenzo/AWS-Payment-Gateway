"""Lambda pg-transfer cho POST /transfers.

Một lệnh chuyển tiền = một DynamoDB TransactWriteItems gồm 4 thao tác (đúng thứ tự):
  0. trừ ví gửi, điều kiện ví tồn tại và balance >= amount
  1. cộng ví nhận, điều kiện ví nhận tồn tại
  2. ghi lịch sử vào Transactions
  3. ghi Idempotency-Key, điều kiện key chưa có (hoặc đã hết hạn)
Cả 4 cùng thành công hoặc cùng bị hủy. Bị hủy thì đọc CancellationReasons theo vị trí
để trả đúng mã lỗi (xem docs/api-design.md).
"""

import json
import os
import time
import uuid
from datetime import datetime, timezone

WALLETS_TABLE = os.environ.get("WALLETS_TABLE", "Wallets")
TRANSACTIONS_TABLE = os.environ.get("TRANSACTIONS_TABLE", "Transactions")
IDEMPOTENCY_TABLE = os.environ.get("IDEMPOTENCY_TABLE", "Idempotency")
IDEMPOTENCY_TTL_SECONDS = 24 * 60 * 60  # D-11: key sống 24 giờ
MAX_KEY_LENGTH = 128

_client = None


def get_client():
    global _client
    if _client is None:
        import boto3  # chỉ cần khi chạy trên AWS, unit test truyền client giả

        _client = boto3.client("dynamodb", region_name="us-east-1")
    return _client


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def error(status_code, code, message=None):
    body = {"error": code}
    if message:
        body["message"] = message
    return response(status_code, body)


def get_header(headers, name):
    """Header HTTP không phân biệt hoa thường."""
    for key, value in (headers or {}).items():
        if key.lower() == name.lower():
            return value
    return None


def validate_request(event):
    """Kiểm tra input. Trả (data, None) nếu hợp lệ, (None, response lỗi) nếu sai."""
    caller = ((event.get("requestContext") or {}).get("authorizer") or {}).get("walletId")

    key = get_header(event.get("headers"), "Idempotency-Key")
    if not key or not key.strip() or len(key) > MAX_KEY_LENGTH:
        return None, error(400, "BAD_REQUEST", "Idempotency-Key header is required (1-128 chars)")

    try:
        body = json.loads(event.get("body") or "")
    except (TypeError, ValueError):
        return None, error(400, "BAD_REQUEST", "Body must be valid JSON")
    if not isinstance(body, dict):
        return None, error(400, "BAD_REQUEST", "Body must be a JSON object")

    from_wallet = body.get("from")
    to_wallet = body.get("to")
    amount = body.get("amount")

    if not isinstance(from_wallet, str) or not from_wallet.strip():
        return None, error(400, "BAD_REQUEST", "'from' must be a non-empty string")
    if not isinstance(to_wallet, str) or not to_wallet.strip():
        return None, error(400, "BAD_REQUEST", "'to' must be a non-empty string")
    # bool là lớp con của int trong Python nên phải loại riêng (true không phải số tiền)
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        return None, error(400, "BAD_REQUEST", "'amount' must be a positive integer")
    if from_wallet == to_wallet:
        return None, error(400, "BAD_REQUEST", "'from' and 'to' must be different")

    # D-09: chỉ chủ ví (sub trong JWT) mới được chuyển tiền từ ví đó
    if from_wallet != caller:
        return None, error(403, "FORBIDDEN_WALLET")

    return {"from": from_wallet, "to": to_wallet, "amount": amount, "key": key}, None


def build_transact_items(data, tx_id, now_iso, now_epoch):
    amount = {"N": str(data["amount"])}
    return [
        {  # 0. trừ ví gửi
            "Update": {
                "TableName": WALLETS_TABLE,
                "Key": {"walletId": {"S": data["from"]}},
                "UpdateExpression": "SET balance = balance - :amt, updatedAt = :now",
                "ConditionExpression": "attribute_exists(walletId) AND balance >= :amt",
                "ExpressionAttributeValues": {":amt": amount, ":now": {"S": now_iso}},
            }
        },
        {  # 1. cộng ví nhận
            "Update": {
                "TableName": WALLETS_TABLE,
                "Key": {"walletId": {"S": data["to"]}},
                "UpdateExpression": "SET balance = balance + :amt, updatedAt = :now",
                "ConditionExpression": "attribute_exists(walletId)",
                "ExpressionAttributeValues": {":amt": amount, ":now": {"S": now_iso}},
            }
        },
        {  # 2. ghi lịch sử giao dịch
            "Put": {
                "TableName": TRANSACTIONS_TABLE,
                "Item": {
                    "txId": {"S": tx_id},
                    "fromWallet": {"S": data["from"]},
                    "toWallet": {"S": data["to"]},
                    "amount": amount,
                    "requestId": {"S": data["key"]},
                    "createdAt": {"S": now_iso},
                },
                "ConditionExpression": "attribute_not_exists(txId)",
            }
        },
        {  # 3. ghi idempotency key; key đã hết hạn nhưng TTL chưa kịp xóa thì cho ghi đè (D-11)
            "Put": {
                "TableName": IDEMPOTENCY_TABLE,
                "Item": {
                    "requestId": {"S": data["key"]},
                    "txId": {"S": tx_id},
                    "createdAt": {"S": now_iso},
                    "expiresAt": {"N": str(now_epoch + IDEMPOTENCY_TTL_SECONDS)},
                },
                "ConditionExpression": "attribute_not_exists(requestId) OR expiresAt < :nowEpoch",
                "ExpressionAttributeValues": {":nowEpoch": {"N": str(now_epoch)}},
                # bị trùng thì DynamoDB trả luôn item cũ trong CancellationReasons -> lấy txId cũ
                "ReturnValuesOnConditionCheckFailure": "ALL_OLD",
            }
        },
    ]


def map_cancellation(reasons):
    """Đổi CancellationReasons (theo vị trí thao tác) thành response."""
    codes = [(r or {}).get("Code") for r in reasons]

    def failed(position):
        return len(codes) > position and codes[position] == "ConditionalCheckFailed"

    # Xét trùng key trước: gửi lại lệnh đã thành công thì phải báo trùng,
    # kể cả khi số dư hiện tại không còn đủ.
    if failed(3):
        old_item = reasons[3].get("Item") or {}
        old_tx_id = old_item.get("txId", {}).get("S")
        return response(409, {"error": "DUPLICATE_REQUEST", "txId": old_tx_id})
    if failed(0):
        return error(422, "INSUFFICIENT_FUNDS")
    if failed(1):
        return error(404, "WALLET_NOT_FOUND")
    if "TransactionConflict" in codes:
        return error(409, "CONFLICT", "Concurrent transaction on the same wallet, retry later")
    return None


def lambda_handler(event, context, client=None):
    data, err = validate_request(event)
    if err:
        return err

    client = client or get_client()
    tx_id = "TX-" + uuid.uuid4().hex
    now_epoch = int(time.time())
    now_iso = datetime.now(timezone.utc).isoformat()

    try:
        client.transact_write_items(
            TransactItems=build_transact_items(data, tx_id, now_iso, now_epoch)
        )
    except Exception as exc:  # không import botocore để unit test chạy được không cần boto3
        error_info = getattr(exc, "response", {}) or {}
        if error_info.get("Error", {}).get("Code") == "TransactionCanceledException":
            reasons = error_info.get("CancellationReasons", [])
            print(f"Transaction canceled: {[r.get('Code') for r in reasons]}")
            mapped = map_cancellation(reasons)
            if mapped:
                return mapped
        print(f"Unexpected error: {type(exc).__name__}: {exc}")
        return error(500, "INTERNAL_ERROR")

    print(f"Transfer OK: {tx_id} {data['from']} -> {data['to']} {data['amount']}")
    return response(201, {
        "txId": tx_id,
        "from": data["from"],
        "to": data["to"],
        "amount": data["amount"],
        "createdAt": now_iso,
    })
