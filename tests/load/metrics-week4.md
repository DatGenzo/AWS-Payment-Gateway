# Metric CloudWatch — load test tuần 4

- Load test chạy: 28/12/2026 22:53:21 → 23:03:19 (giờ Việt Nam, Duy báo từ output script)
- Khung lấy metric: 22:52 → 23:09 (bắt đầu − 1 phút, kết thúc + 5 phút)
- Account `771378210330`, region `us-east-1`, stack `payment-gateway-ci`
- Xuất lúc 28/12/2026 23:14:01 bằng `scripts/export_metrics.py` (API GetMetricStatistics, chu kỳ 60 giây; p50/p95 tính một lần cho cả khung)
- `—` = CloudWatch không có điểm dữ liệu (metric không phát sinh trong khung, ví dụ không có throttle)

## 1. Lambda theo hàm

| Hàm | Invocations | Errors | Throttles | ConcurrentExecutions (Max) | Duration p50 (ms) | Duration p95 (ms) |
|---|---|---|---|---|---|---|
| pg-authorizer-ci | 380 | 0 | 0 | 5 | 1,9 | 25,5 |
| pg-transfer-ci | 320 | 0 | 0 | 7 | 36,0 | 77,7 |
| pg-get-wallet-ci | 60 | 0 | 0 | 1 | 292,6 | 718,0 |

## 2. Lambda toàn account theo từng phút (giờ Việt Nam)

| Phút | Invocations (Sum) | ConcurrentExecutions (Max) | Throttles (Sum) |
|---|---|---|---|
| 22:52 | 20 | 2 | 0 |
| 22:53 | 82 | 4 | 0 |
| 22:54 | 60 | 4 | 0 |
| 22:55 | 60 | 3 | 0 |
| 22:56 | 60 | 3 | 0 |
| 22:57 | 60 | 5 | 0 |
| 22:58 | 60 | 4 | 0 |
| 22:59 | 60 | 3 | 0 |
| 23:00 | 60 | 5 | 0 |
| 23:01 | 62 | 2 | 0 |
| 23:02 | 98 | 9 | 0 |
| 23:03 | 78 | 2 | 0 |
| **cả khung** | 760 | 9 | 0 |

## 3. API Gateway (stage `ci`)

| API | Count | 4XXError | 5XXError | Latency p50 (ms) | Latency p95 (ms) | IntegrationLatency p50 (ms) | IntegrationLatency p95 (ms) |
|---|---|---|---|---|---|---|---|
| payment-gateway-api-ci | 380 | 81 | 0 | 81,6 | 338,9 | 51,4 | 303,3 |

## 4. DynamoDB

| Bảng | ConsumedWriteCapacityUnits | TransactionConflict | WriteThrottleEvents | ReadThrottleEvents |
|---|---|---|---|---|
| Wallets-ci | 1.280 | 3 | — | — |
| Transactions-ci | 640 | — | — | — |
| Idempotency-ci | 640 | — | — | — |

## 5. Metric filter `PaymentGateway/TransactionCanceled`

| Metric | Sum cả khung |
|---|---|
| TransactionCanceled | 81 |

## 6. Lịch sử trạng thái Alarm

| Alarm | Lúc (giờ VN) | Thay đổi |
|---|---|---|
| pg-lambda-errors-ci | — | không chuyển trạng thái trong khung |
| pg-transaction-canceled-ci | 22:56:37 | Alarm updated from OK to ALARM |
| pg-transaction-canceled-ci | 23:08:37 | Alarm updated from ALARM to OK |
| pg-api-5xx-ci | — | không chuyển trạng thái trong khung |
