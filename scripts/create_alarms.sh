#!/usr/bin/env bash
# CloudShell: bash create_alarms.sh ci email1 [email2]
set -euo pipefail
export AWS_PAGER=""
if (( $# < 2 || $# > 3 )) || [[ ! $1 =~ ^[a-zA-Z0-9_-]+$ ]]; then
  echo "Cách dùng: bash create_alarms.sh <stage> <email1> [email2]" >&2
  exit 2
fi
stage=$1
shift
for address in "$@"; do
  if [[ ! $address =~ ^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$ ]]; then
    echo "Địa chỉ email không hợp lệ." >&2
    exit 2
  fi
done

region=us-east-1
tags=("Key=Project,Value=payment-gateway" "Key=Owner,Value=24110177" "Key=Week,Value=3")
lambda_alarm="pg-lambda-errors-$stage"
tx_alarm="pg-transaction-canceled-$stage"
api_alarm="pg-api-5xx-$stage"
group="/aws/lambda/pg-transfer-$stage"

echo "1. Tạo hoặc lấy SNS topic tại $region"
topic=$(aws sns create-topic --region "$region" --name payment-gateway-alerts \
  --tags "${tags[@]}" --query TopicArn --output text)
echo "Topic ARN: $topic"

echo "2. Kiểm tra đăng ký email"
# Đọc cả đăng ký đang chờ xác nhận để tránh gửi lại khi chạy nhiều lần.
existing=$(aws sns list-subscriptions-by-topic --region "$region" --topic-arn "$topic" \
  --query "Subscriptions[?Protocol=='email'].Endpoint" --output json)
for address in "$@"; do
  if jq -e --arg email "$address" 'index($email) != null' <<< "$existing" >/dev/null; then
    echo "Đã có đăng ký, bỏ qua."
  else
    aws sns subscribe --region "$region" --topic-arn "$topic" \
      --protocol email --notification-endpoint "$address" --output text
    existing=$(jq --arg email "$address" '. + [$email]' <<< "$existing")
  fi
done
echo "Mỗi người mở thư AWS và bấm Confirm subscription nếu còn chờ."

echo "3. Kiểm tra log group $group"
found=$(aws logs describe-log-groups --region "$region" --log-group-name-prefix "$group" \
  --query "logGroups[?logGroupName=='$group'].logGroupName" --output text)
if [[ $found == "$group" ]]; then
  aws logs put-metric-filter --region "$region" --log-group-name "$group" \
    --filter-name "$tx_alarm" --filter-pattern '"Transaction canceled"' \
    --metric-transformations 'metricName=TransactionCanceled,metricNamespace=PaymentGateway,metricValue=1'
  echo "Đã cấu hình bộ lọc TransactionCanceled."
else
  echo "CẢNH BÁO: chưa có $group, bỏ qua bộ lọc. Chạy lại sau lần gọi Lambda đầu tiên." >&2
fi

# Cả ba alarm đánh giá 1/1, cùng đích SNS. Chỉ báo lỗi phía máy chủ.
put_alarm() {
  local name=$1
  shift
  aws cloudwatch put-metric-alarm --region "$region" --alarm-name "$name" \
    --comparison-operator GreaterThanOrEqualToThreshold --evaluation-periods 1 \
    --datapoints-to-alarm 1 --treat-missing-data notBreaching --alarm-actions "$topic" \
    --tags "${tags[@]}" "$@"
  echo "Đã cấu hình $name"
}

echo "4. Tạo hoặc cập nhật 3 Alarm"
# Chỉ cộng hai Lambda nghiệp vụ. Authorizer có thể báo Errors khi từ chối JWT.
metrics=$(cat <<JSON
[
  {"Id":"e1","ReturnData":false,"MetricStat":{
    "Metric":{"Namespace":"AWS/Lambda","MetricName":"Errors",
      "Dimensions":[{"Name":"FunctionName","Value":"pg-transfer-$stage"}]},
    "Period":60,"Stat":"Sum"}},
  {"Id":"e2","ReturnData":false,"MetricStat":{
    "Metric":{"Namespace":"AWS/Lambda","MetricName":"Errors",
      "Dimensions":[{"Name":"FunctionName","Value":"pg-get-wallet-$stage"}]},
    "Period":60,"Stat":"Sum"}},
  {"Id":"total","ReturnData":true,"Expression":"FILL(e1,0)+FILL(e2,0)"}
]
JSON
)
put_alarm "$lambda_alarm" --threshold 1 --metrics "$metrics"
put_alarm "$tx_alarm" --namespace PaymentGateway --metric-name TransactionCanceled \
  --statistic Sum --period 300 --threshold 10
put_alarm "$api_alarm" --namespace AWS/ApiGateway --metric-name 5XXError \
  --dimensions "Name=ApiName,Value=payment-gateway-api-$stage" "Name=Stage,Value=$stage" \
  --statistic Sum --period 300 --threshold 3

echo "5. Trạng thái Alarm"
aws cloudwatch describe-alarms --region "$region" \
  --alarm-names "$lambda_alarm" "$tx_alarm" "$api_alarm" \
  --query 'MetricAlarms[].[AlarmName,StateValue]' --output table
