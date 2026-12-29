# Phân tích load test tuần 4

Phân tích lượt load test chính thức trên stack `payment-gateway-ci` ngày 28/12/2026, chạy theo [docs/load-test-plan.md](load-test-plan.md). Mọi con số dưới đây lấy từ file chữ trong repo (mục 1); không dùng số chỉ có trong ảnh.

## 1. Dữ liệu dùng để phân tích

| File | Nội dung | Ai tạo |
|---|---|---|
| [tests/load/load-week4-summary.md](../tests/load/load-week4-summary.md) | Kết quả phía client: mã HTTP theo loại lệnh, p50/p95, 10 đợt xung đột, tiêu chí T1–T6 | Duy chạy `scripts/load_test.py` |
| [tests/load/load-week4-requests.csv](../tests/load/load-week4-requests.csv) | 320 request, mỗi dòng một request (thời điểm, loại, ví, mã HTTP, độ trễ) | như trên |
| [tests/load/metrics-week4.md](../tests/load/metrics-week4.md) | Metric CloudWatch của Lambda, API Gateway, DynamoDB, metric filter, lịch sử Alarm | Đạt chạy `scripts/export_metrics.py` |
| [tests/load/logs-canceled-week4.txt](../tests/load/logs-canceled-week4.txt) | 81 dòng log `Transaction canceled` của `pg-transfer-ci` trong lúc chạy (mỗi dòng log kèm một dòng trống) | Đạt lấy bằng `aws logs filter-log-events` |
| [tests/smoke/smoke-week4.txt](../tests/smoke/smoke-week4.txt) | Smoke test 7 case, request đầu là khởi động lạnh | Duy chạy `scripts/smoke_api.py` lúc 23:23 |

Thời gian chạy: **22:53:21 → 23:03:19** (598,4 giây), giờ Việt Nam. Client chạy từ máy Duy ở Việt Nam, gọi API ở `us-east-1`.

## 2. Kết quả theo tiêu chí

| # | Tiêu chí | Kết quả | Đạt |
|---|---|---|:---:|
| T1 | ≥ 300 request, ≤ 11 phút | 320 request trong 10,0 phút | ✓ |
| T2 | Tổng số dư 30 ví giữ nguyên, không ví âm | Trước và sau đều 30.000.000; không ví âm | ✓ |
| T3 | Không trừ đúp | 10/10 đợt xung đột có đúng 2 lệnh 201, ví nguồn còn 200.000 | ✓ |
| T4 | Lệnh trùng trả 409 với `txId` gốc | 50/50 | ✓ |
| T5 | Lệnh hợp lệ không 201 phải giải thích được | 200/200 lệnh valid được 201, không có lệnh nào cần giải thích | ✓ |
| T6 | Đo throughput ở đợt bùng | 19 lệnh 201, 1 lệnh 409 CONFLICT; không throttle (mục 4) | ghi nhận |

## 3. Tính nhất quán

### 3.1. Ba nguồn độc lập cùng ra 81 lệnh bị hủy

| Nguồn | Con số |
|---|---:|
| Client: 50 lệnh trùng (409) + 29 lệnh thiếu tiền (422) + 2 lệnh CONFLICT (409) | 81 |
| API Gateway `4XXError` | 81 |
| Metric filter `PaymentGateway/TransactionCanceled` | 81 |
| Số dòng `Transaction canceled` trong log | 81 |

Phân loại 81 dòng log theo danh sách mã lỗi DynamoDB trả về (thứ tự 4 thao tác: trừ ví nguồn, cộng ví đích, ghi giao dịch, ghi idempotency):

| Mã lỗi trong log | Số dòng | Mã HTTP trả client |
|---|---:|---|
| `['None', 'None', 'None', 'ConditionalCheckFailed']` (key đã dùng) | 50 | 409 DUPLICATE_REQUEST |
| `['ConditionalCheckFailed', 'None', 'None', 'None']` (không đủ tiền) | 29 | 422 INSUFFICIENT_FUNDS |
| `['TransactionConflict', 'TransactionConflict', 'None', 'None']` | 1 | 409 CONFLICT |
| `['None', 'TransactionConflict', 'None', 'None']` | 1 | 409 CONFLICT |

Bốn nguồn khớp nhau nghĩa là mọi lệnh bị từ chối đều có lý do ghi lại được và client nhận đúng mã lỗi tương ứng. Không có lệnh nào lỗi 5xx (`5XXError` = 0, `Errors` của cả 3 Lambda = 0).

### 3.2. Vì sao `TransactionConflict` là 3 trong khi client chỉ thấy 2 lệnh CONFLICT

Metric `TransactionConflict` của DynamoDB đếm theo **item** bị xung đột, không đếm theo lệnh. Log cho thấy:

- 22:53:52 (đợt xung đột 1, ví L021 → L001): một lệnh xung đột ở **cả 2 item** (ví nguồn và ví đích) → cộng 2.
- 23:02:22 (đợt bùng, lệnh L002 → L008): xung đột ở **1 item** là ví đích L008. Cùng lúc đó có lệnh L008 → L018 đang trừ tiền ví L008 → cộng 1.

Tổng 2 + 1 = 3, khớp metric. Giả thuyết ban đầu "một lệnh vừa thiếu tiền vừa xung đột nên bị trả 422" là **sai**: không dòng log nào có cả `ConditionalCheckFailed` và `TransactionConflict`.

### 3.3. Không trừ đúp dưới tải

Mỗi đợt xung đột gửi 5 lệnh đồng thời, mỗi lệnh 400.000 từ ví có 1.000.000. Điều kiện `balance >= :amount` nằm trong cùng `TransactWriteItems` với lệnh trừ tiền, nên DynamoDB kiểm tra và trừ trong một bước. Kết quả 10/10 đợt: 2 lệnh 201, ví còn 200.000; 29 lệnh bị 422; 1 lệnh bị 409 CONFLICT (đợt 1). Lệnh CONFLICT không làm sai tiền vì cả transaction bị hủy, không thao tác nào được ghi.

### 3.4. Idempotency dưới tải

50 lệnh trùng được gửi lại với đúng `Idempotency-Key` của các lệnh đã 201. Cả 50 nhận `409 DUPLICATE_REQUEST` kèm `txId` khớp lệnh gốc (cột `tx_id` và `original_tx_id` trong CSV). Code xét trùng key trước khi xét số dư, nên lệnh gửi lại vẫn báo trùng kể cả khi ví nguồn không còn đủ tiền.

## 4. Throughput và giới hạn 10 Lambda đồng thời

| Metric (CloudWatch) | Giá trị |
|---|---:|
| `ConcurrentExecutions` toàn account, lớn nhất | **9** (phút 23:02, đúng lúc đợt bùng) |
| `ConcurrentExecutions` lớn nhất theo hàm | authorizer 5, transfer 7, get-wallet 1 |
| `Throttles` (cả khung, mọi hàm) | **0** |
| Invocations toàn account | 760 = authorizer 380 + transfer 320 + get-wallet 60 |

Đợt bùng gửi 20 request cùng lúc (20 luồng chờ ở một `threading.Barrier` rồi bắn cùng nhau) nhưng số Lambda chạy đồng thời chỉ lên 9, chưa chạm giới hạn 10 nên không có throttle. Lý do: một lần chạy `pg-transfer` khi đã nóng chỉ mất khoảng 36 ms (p50) và authorizer khoảng 2 ms, ngắn hơn nhiều so với độ lệch thời điểm các request tới API Gateway, nên 20 request không thực sự cùng lúc chiếm Lambda.

**Đính chính giả định trong kế hoạch.** [load-test-plan.md](load-test-plan.md) mục 3 và [integration-test-week2.md](integration-test-week2.md) ghi "mỗi request chiếm 2 Lambda cùng lúc". Chính xác hơn: mỗi request dùng **2 lần gọi** Lambda nhưng **nối tiếp nhau** (API Gateway chờ authorizer trả policy rồi mới gọi `pg-transfer`), nên tại một thời điểm mỗi request chỉ giữ 1 Lambda. Giả định cũ thận trọng quá mức, không làm sai kết quả nhưng làm ước tính "10 Lambda ≈ 5 request đồng thời" thấp hơn thực tế.

**Ước tính khi nào bị throttle (chưa đo, chỉ là tính toán).** Số Lambda đồng thời ≈ tốc độ request × thời gian chạy của một request. Với thời gian chạy khi nóng khoảng 0,04–0,1 giây cho cả authorizer và transfer (p50 và p95 trong `metrics-week4.md`), giới hạn 10 tương ứng khoảng 100 request/giây trở lên, cao hơn nhiều so với nhịp nền khoảng 0,4 request/giây của bài test (250 lệnh valid và duplicate trong 600 giây). Trường hợp dễ bị throttle hơn là lúc phải khởi động lạnh: mỗi môi trường mới mất vài giây khởi tạo (mục 6) và chiếm suất đồng thời suốt thời gian đó.

**So sánh cache authorizer 0 giây và 300 giây.** [integration-test-week2.md](integration-test-week2.md) có ghi tuần 4 sẽ so sánh hai mức cache này. Nhóm **chưa chạy** so sánh đo thật. Dựa trên số đã đo: authorizer chiếm 380/760 lần gọi Lambda nhưng thời gian chạy chỉ khoảng 2 ms (p50), nên bật cache giảm một nửa số lần gọi Lambda nhưng gần như không giảm số Lambda đồng thời. Đổi lại, khi bật cache, API Gateway dùng lại policy đã lưu theo token, nên một token hết hạn trong thời gian cache vẫn được cho qua đến khi cache hết hạn. Vì vậy nhóm giữ cache 0 giây (D-20), ưu tiên kiểm tra `exp` ở mọi request.

## 5. Độ trễ

| Loại | p50 client (ms) | p95 client (ms) |
|---|---:|---:|
| valid | 812 | 844 |
| duplicate | 797 | 844 |
| conflict | 813 | 6.250 |
| burst | 1.797 | 2.250 |
| **tất cả** | **812** | **1.813** |

| Đo phía AWS (CloudWatch) | p50 (ms) | p95 (ms) |
|---|---:|---:|
| API Gateway `Latency` | 81,6 | 338,9 |
| API Gateway `IntegrationLatency` | 51,4 | 303,3 |
| `pg-transfer-ci` Duration | 36,0 | 77,7 |
| `pg-authorizer-ci` Duration | 1,9 | 25,5 |

**Phần lớn độ trễ client nằm ngoài AWS.** p50 phía client là 812 ms, còn API Gateway chỉ đo được 82 ms từ lúc nhận request đến lúc trả lời. Khoảng 730 ms còn lại là mạng và thiết lập kết nối từ Việt Nam sang `us-east-1`. Lệnh nhanh nhất trong cả lượt mất 312 ms, cho thấy mức sàn của đường mạng. Nhóm chưa tách được chi tiết thời gian mạng; muốn đo độ trễ của hệ thống thì nên chạy client trong cùng region.

**8 request trên 5 giây đều rơi vào lúc phải khởi động thêm Lambda** (tra trong CSV, cột `latency_ms`):

| Thời điểm trong lượt chạy | Request | Độ trễ (ms) |
|---|---|---|
| 0 – 5 giây | 3 lệnh valid đầu tiên (4 luồng nền bắt đầu cùng lúc) | 7.407; 7.984; 8.016 |
| 90 giây | đợt xung đột 2 (L022): 2/5 lệnh | 5.797; 6.250 |
| 270 giây | đợt xung đột 5 (L025): 1/5 lệnh | 6.422 |
| 540 giây | đợt bùng: 1/20 lệnh | 8.860 |
| 570 giây | đợt xung đột 10 (L030): 1/5 lệnh | 7.094 |

Mỗi khi số request đồng thời vượt số môi trường Lambda đang nóng, Lambda phải tạo môi trường mới và request đó chờ thêm vài giây. Đây là lý do p95 của loại conflict lên 6.250 ms trong khi p50 vẫn 813 ms.

**Đợt bùng chậm hơn nhịp nền** (p50 1.797 ms so với 812 ms) dù không có throttle. API Gateway p95 cả khung chỉ 339 ms trên 380 request, tức tối đa khoảng 19 request vượt 339 ms bên trong AWS. Trong khi đó đã có ít nhất 11 request chắc chắn vượt mức này bên trong AWS: 8 request khởi động lạnh trên 5 giây và ít nhất 3 lệnh GET (Duration p95 của `pg-get-wallet` là 718 ms trên 60 lần gọi). Nếu 12 request đợt bùng ở mức 1,7–2,3 giây cũng chậm bên trong AWS thì tổng lên ít nhất 23, vượt 19. Vậy ít nhất một phần độ trễ đợt bùng nằm ở phía client và mạng (20 luồng cùng mở kết nối), không phải ở Lambda hay DynamoDB. Phân vị của CloudWatch là giá trị ước lượng, nên kết luận này chỉ ở mức định tính.

## 6. Khởi động lạnh

| Lần đo | Request đầu (GET ví) | POST chuyển tiền | Nguồn |
|---|---:|---:|---|
| 28/12 23:23, khoảng 20 phút sau request cuối của load test | 13.694 ms | 7.730 ms | [smoke-week4.txt](../tests/smoke/smoke-week4.txt) |

Request GET đầu tiên phải khởi tạo 2 môi trường nối tiếp (authorizer rồi `pg-get-wallet`), nên chậm hơn POST, lúc đó authorizer đã nóng và chỉ `pg-transfer` phải khởi tạo. Lambda khởi động lạnh lại chỉ sau khoảng 20 phút không có request, nên với hệ thống ít lưu lượng, người dùng đầu tiên sau mỗi khoảng nghỉ sẽ chờ hơn 10 giây.

## 7. Capacity DynamoDB

| Bảng | `ConsumedWriteCapacityUnits` | Giải thích |
|---|---:|---|
| `Wallets-ci` | 1.280 | 320 lệnh × 2 item ví × 2 |
| `Transactions-ci` | 640 | 320 × 1 item × 2 |
| `Idempotency-ci` | 640 | 320 × 1 item × 2 |

DynamoDB ghi mỗi item trong transaction 2 lần (một lần chuẩn bị, một lần commit), nên mỗi lệnh chuyển tiền tốn 8 WCU. Số WCU khớp **320 lệnh**, không phải 239 lệnh thành công: tài liệu AWS ([Capacity management for transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html)) xác nhận transaction bị hủy, kể cả do điều kiện sai, vẫn tiêu capacity như transaction thành công. Như vậy 81 lệnh bị hủy tiêu 648 WCU, khoảng 25% tổng số.

Hệ quả cho thiết kế: kiểm tra trùng key nằm trong transaction để đảm bảo tính nguyên tử, nên mỗi lệnh gửi lại vẫn tốn đủ 8 WCU. Muốn rẻ hơn có thể đọc bảng `Idempotency` trước (1 lần đọc), nhưng giữa lúc đọc và lúc ghi vẫn có khoảng trống cho request trùng chen vào, nên vẫn phải giữ điều kiện trong transaction. Ở quy mô đồ án, nhóm giữ cách hiện tại. Chi phí theo dịch vụ tính trong [cost-report.md](cost-report.md) (Duy, F5).

Không có throttle phía DynamoDB (`WriteThrottleEvents` và `ReadThrottleEvents` không có điểm dữ liệu).

## 8. Alarm dưới tải

| Alarm | Trạng thái trong lượt chạy | Đánh giá |
|---|---|---|
| `pg-transaction-canceled-ci` | OK → **ALARM** lúc 22:56:37 (3 phút 16 giây sau khi bắt đầu); email SNS về cả 2 người | Đúng dự kiến: 81 lệnh bị hủy trong 10 phút, vượt ngưỡng 10 lần/5 phút |
| `pg-lambda-errors-ci` | OK suốt lượt | Đúng: `Errors` = 0 |
| `pg-api-5xx-ci` | OK suốt lượt | Đúng: `5XXError` = 0 |

Alarm `TransactionCanceled` đang đếm chung lệnh trùng, lệnh thiếu tiền (lỗi nghiệp vụ bình thường) và lệnh xung đột. Dưới tải thật, alarm này sẽ kêu thường xuyên dù hệ thống không có sự cố.

## 9. Điểm yếu phát hiện và đề xuất

Các đề xuất dưới đây **chưa sửa** trong đồ án, để giữ nguyên hệ thống đúng như lúc đo.

| # | Phát hiện | Bằng chứng | Đề xuất |
|---|---|---|---|
| 1 | `pg-get-wallet` chậm hơn `pg-transfer` dù chỉ đọc 1 item | Duration p50 292,6 ms, p95 718 ms so với transfer 36 / 78 ms. Trong `backend/get_wallet/lambda_function.py`, hàm `get_item()` tạo `boto3.resource(...)` ở **mỗi lần gọi** | Tạo client một lần ở cấp module, như `get_client()` trong hàm transfer |
| 2 | Lệnh 409 CONFLICT bắt client tự gửi lại | 2 lệnh CONFLICT trong lượt chạy | Hàm transfer tự thử lại 1–2 lần với độ trễ ngắn khi chỉ có `TransactionConflict`; hoặc ghi rõ trong API contract là client được phép gửi lại cùng key |
| 3 | Khởi động lạnh hơn 10 giây | Mục 6 | Môi trường thật: provisioned concurrency cho authorizer và transfer, hoặc giảm thời gian khởi tạo (ít thư viện nạp lúc khởi động) |
| 4 | Alarm `TransactionCanceled` kêu với lỗi nghiệp vụ bình thường | Mục 8 | Tách metric filter riêng cho `TransactionConflict`, giữ ngưỡng cho xung đột; lỗi trùng/thiếu tiền chỉ theo dõi trên dashboard |
| 5 | Độ trễ đo từ Việt Nam bị chi phối bởi mạng | Mục 5 | Chạy client load test trong cùng region (ví dụ CloudShell hoặc CodeBuild ở `us-east-1`) để đo đúng độ trễ của hệ thống |

## 10. Giới hạn của lượt test

- Chỉ một lượt chạy, một máy client, 10 phút, tải nền thấp (khoảng 0,4 request/giây); kết quả không đại diện cho tải cao kéo dài.
- Giới hạn 10 Lambda đồng thời là giới hạn của Learner Lab, không phải của Lambda ở account thường.
- Phân vị phía client tính theo nearest-rank trên dữ liệu thật; phân vị của CloudWatch là giá trị ước lượng.
- Chưa đo so sánh cache authorizer 0 và 300 giây (mục 4).
