"""Lambda pg-get-wallet cho GET /wallets/{id}."""

import json
import os


def response(status_code, body):
    # API Gateway yêu cầu body là chuỗi JSON.
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def get_item(wallet_id):
    # Chỉ dùng boto3 khi thực sự cần đọc DynamoDB.
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.Table(os.environ.get("WALLETS_TABLE", "Wallets"))
    result = table.get_item(Key={"walletId": wallet_id}, ConsistentRead=True)
    return result.get("Item")


def handle(wallet_id, caller_wallet_id, get_item):
    if not wallet_id:
        return response(400, {"error": "BAD_REQUEST"})

    # Kiểm tra chủ ví trước khi tra cứu để tránh tiết lộ ví khác có tồn tại.
    if wallet_id != caller_wallet_id:
        return response(403, {"error": "FORBIDDEN_WALLET"})

    wallet = get_item(wallet_id)
    if wallet is None:
        return response(404, {"error": "WALLET_NOT_FOUND"})

    # DynamoDB trả số dư kiểu Decimal. API dùng số nguyên theo đơn vị đồng.
    return response(200, {
        "walletId": wallet["walletId"],
        "balance": int(wallet["balance"]),
    })


def lambda_handler(event, context):
    path = event.get("pathParameters") or {}
    request_context = event.get("requestContext") or {}
    authorizer = request_context.get("authorizer") or {}

    wallet_id = path.get("id")
    caller_wallet_id = authorizer.get("walletId")
    return handle(wallet_id, caller_wallet_id, get_item)

