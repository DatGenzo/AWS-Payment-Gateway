#!/usr/bin/env bash
# Tạo 3 bảng DynamoDB của Payment Gateway trên account đang đăng nhập (chạy trong CloudShell).
# Cách chạy: bash create_tables.sh <MSSV người tạo> <tuần>
# Ví dụ:     bash create_tables.sh 24110192 2
set -euo pipefail

OWNER="${1:?Thiếu MSSV, ví dụ: bash create_tables.sh 24110192 2}"
WEEK="${2:?Thiếu tuần, ví dụ: bash create_tables.sh 24110192 2}"
REGION="us-east-1"
TAGS="Key=Project,Value=payment-gateway Key=Owner,Value=${OWNER} Key=Week,Value=${WEEK}"

create_table() {
  local name="$1" key="$2"
  echo "== Tạo bảng ${name} (khóa ${key})"
  aws dynamodb create-table \
    --region "$REGION" \
    --table-name "$name" \
    --attribute-definitions "AttributeName=${key},AttributeType=S" \
    --key-schema "AttributeName=${key},KeyType=HASH" \
    --billing-mode PAY_PER_REQUEST \
    --tags $TAGS \
    --query 'TableDescription.[TableName,TableStatus]' --output text
}

create_table Wallets walletId
create_table Transactions txId
create_table Idempotency requestId

echo "== Chờ 3 bảng chuyển ACTIVE"
for t in Wallets Transactions Idempotency; do
  aws dynamodb wait table-exists --region "$REGION" --table-name "$t"
done

echo "== Bật TTL cho Idempotency trên thuộc tính expiresAt"
aws dynamodb update-time-to-live \
  --region "$REGION" \
  --table-name Idempotency \
  --time-to-live-specification "Enabled=true,AttributeName=expiresAt" \
  --query 'TimeToLiveSpecification' --output text

echo "== Kết quả"
aws dynamodb list-tables --region "$REGION" --output table
