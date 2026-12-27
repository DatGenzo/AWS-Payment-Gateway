# Kế hoạch load test — stack `payment-gateway-ci`

Tài liệu chốt kịch bản load test tuần 4 trước khi viết và chạy script. Script `scripts/load_test.py` và lượt chạy chính thức phải làm **đúng các thông số ở mục 3–5**; đổi thông số thì sửa tài liệu này trước.

- Người viết kế hoạch và script: Đỗ Thành Đạt (A). Người chạy lượt chính thức: Bùi Đức Duy (B).
- Môi trường: account `771378210330`, `us-east-1`, stack `payment-gateway-ci`, `ApiUrl = https://raokbh67l7.execute-api.us-east-1.amazonaws.com/ci`.
- Yêu cầu của đề: ≥ 100 lệnh chuyển trong 10 phút, có lệnh trùng và lệnh xung đột; ghi tỷ lệ thành công/thất bại, độ trễ p50/p95, chi phí; phân tích nhất quán và throughput trong giới hạn 10 Lambda chạy đồng thời của Learner Lab.

## 1. Mục tiêu đo

| # | Câu hỏi cần trả lời | Đo bằng |
|---|---|---|
| 1 | Hệ thống có giữ đúng tiền khi chịu tải không (không mất, không sinh, không âm)? | Tổng số dư các ví tải trước và sau; số dư từng ví trong các đợt xung đột |
| 2 | Idempotency có chặn đúng lệnh gửi lại không? | 50 lệnh trùng phải trả `409 DUPLICATE_REQUEST` kèm đúng `txId` của lệnh gốc |
| 3 | Double-spend có bị chặn khi nhiều lệnh cùng lúc tranh một ví không? | Mỗi đợt xung đột: số lệnh 201 không vượt số lệnh ví đủ tiền |
| 4 | Độ trễ người dùng thấy là bao nhiêu? | p50, p95 phía client theo từng loại lệnh |
| 5 | Giới hạn 10 Lambda đồng thời ảnh hưởng thế nào? | Đợt bùng 20 request; `Throttles`, `ConcurrentExecutions`, `5XXError` trên CloudWatch |

## 2. Dữ liệu

Nạp bằng `seed_wallets.py --table Wallets-ci --reset --load-wallets 30` (task F1):

| Ví | Số dư ban đầu | Dùng cho |
|---|---:|---|
| W001, W002, W003 | 1.000.000 / 500.000 / 100.000 (như cũ) | Không dùng trong load test |
| L001 … L020 | 1.000.000 mỗi ví | Lệnh hợp lệ, lệnh trùng, đợt bùng |
| L021 … L030 | 1.000.000 mỗi ví | Ví nguồn của các đợt xung đột (mỗi ví dùng đúng 1 đợt) |

Tổng số dư 30 ví tải: **30.000.000**. Mọi lệnh trong load test chỉ chuyển giữa các ví `L001…L030`, nên tổng này phải giữ nguyên sau khi chạy.

Token: script tự tạo token cho từng ví nguồn bằng hàm của `make_token.py` (khóa lấy từ `JWT_SECRET`), `sub` = ví nguồn, thời hạn 30 phút để đủ cho cả lượt chạy. Không in token ra màn hình hay file.

## 3. Kịch bản (≈ 10 phút, 320 request)

| Loại | Số request | Cách tạo | Kết quả đúng |
|---|---:|---|---|
| **Hợp lệ** (`valid`) | 200 | Cặp ví ngẫu nhiên khác nhau trong `L001…L020`, số tiền 1.000, mỗi lệnh một `Idempotency-Key` mới. Gửi đều trong 10 phút | `201` |
| **Trùng** (`duplicate`) | 50 | Chọn ngẫu nhiên 50 lệnh hợp lệ **đã nhận 201**, gửi lại **đúng body và đúng `Idempotency-Key`**. Xen kẽ với lệnh hợp lệ | `409 DUPLICATE_REQUEST`, `txId` trùng với `txId` của lệnh gốc |
| **Xung đột** (`conflict`) | 50 = 10 đợt × 5 | Mỗi phút một đợt: 5 lệnh **gửi đồng thời** (cùng một barrier) từ ví `L021+k` sang `L001`, mỗi lệnh 400.000, key khác nhau. Ví nguồn 1.000.000 chỉ đủ cho tối đa 2 lệnh | Tối đa 2 lệnh `201`; các lệnh còn lại `422 INSUFFICIENT_FUNDS` hoặc `409 CONFLICT` |
| **Bùng** (`burst`) | 20 | Một lần ở phút thứ 9: 20 lệnh hợp lệ **đồng thời** giữa các ví `L001…L020`, số tiền 1.000 | Ghi nhận thực tế (201 / 5xx / 429) — đây là phép đo, không có đáp án định trước |

**Nhịp gửi:** 250 request `valid` + `duplicate` chia đều 600 giây (khoảng 2,4 giây một request), gửi qua một hàng đợi có tối đa **4 luồng**, để một request chậm không làm lệch lịch. Các đợt `conflict` và `burst` chạy thêm vào đúng mốc thời gian của chúng.

**Vì sao chọn các con số này:**
- 320 request gấp hơn 3 lần mức tối thiểu 100 của đề, vẫn dư nếu một phần bị lỗi.
- Nhịp nền chỉ khoảng 0,4 request/giây, thấp hơn nhiều so với giới hạn, để độ trễ p50/p95 đo ở trạng thái bình thường, không bị lẫn với hiện tượng nghẽn.
- Authorizer đang tắt cache (`AuthorizerCacheTtl = 0`, quyết định D-20) nên **mỗi request chiếm 2 Lambda cùng lúc** (authorizer, rồi `pg-transfer`). Giới hạn 10 Lambda vì thế chỉ tương đương khoảng 5 request xử lý đồng thời. Đợt xung đột 5 lệnh chạm sát mức này; đợt bùng 20 lệnh vượt rõ để đo điều gì xảy ra khi vượt giới hạn.
- Số tiền xung đột 400.000 với số dư 1.000.000: 2 lệnh hết 800.000, lệnh thứ 3 cần 1.200.000 nên chắc chắn bị từ chối. Đếm số 201 là biết có trừ đúp hay không.

## 4. Cách chạy

Thứ tự trong phiên chung (Đạt bật lab account chính):

1. Duy chạy smoke test lưu chữ (task F4) — làm trước tiên khi stack còn "lạnh".
2. Đạt reset và nạp ví tải: `py scripts/seed_wallets.py --table Wallets-ci --reset --load-wallets 30`.
3. Đạt kiểm tra 3 Alarm đang OK, ghi lại giờ bắt đầu.
4. Duy chạy: `py scripts/load_test.py` (đọc `API_URL`, `JWT_SECRET` từ biến môi trường). Chạy thử trước bằng `--dry-run` (không gọi API, chỉ in số request từng loại và mốc thời gian).
5. Duy báo giờ kết thúc. Đạt lấy metric CloudWatch trong khung [bắt đầu − 1 phút, kết thúc + 5 phút].
6. Đạt reset ví (`--reset --load-wallets 30`), End Lab sau khi xong mọi việc trong phiên.

**Alarm sẽ kêu, đúng dự kiến:** lệnh trùng (50) và các lệnh thua trong đợt xung đột (khoảng 30) đều sinh dòng log `Transaction canceled`, vượt xa ngưỡng 10 lần/5 phút của `pg-transaction-canceled-ci`. Đợt bùng có thể làm `pg-api-5xx-ci` kêu nếu bị throttle. Cả hai email được ghi nhận làm minh chứng Alarm hoạt động dưới tải.

## 5. Kết quả phải ghi lại

Script ghi vào `tests/load/`:

| File | Nội dung |
|---|---|
| `load-week4-requests.csv` | Mỗi request một dòng: thời điểm gửi, loại, ví nguồn, ví đích, số tiền, mã HTTP, mã lỗi, `txId`, độ trễ (ms). Không chứa token, không chứa `Idempotency-Key` đầy đủ (chỉ 8 ký tự đầu để đối chiếu) |
| `load-week4-summary.md` | Thời gian chạy thực tế; số request theo loại × mã HTTP; tỷ lệ 201 và tỷ lệ "đúng kỳ vọng" theo loại; p50/p95 theo loại và toàn bộ; bảng 10 đợt xung đột (số 201, số dư ví nguồn sau đợt); kết quả 50 lệnh trùng (số `txId` khớp); tổng số dư 30 ví trước/sau |

Đạt ghi thêm `tests/load/metrics-week4.md` từ CloudWatch (lấy bằng `aws cloudwatch get-metric-statistics`, lưu dạng chữ):

| Nguồn | Metric |
|---|---|
| Lambda (`pg-authorizer-ci`, `pg-transfer-ci`) | `Invocations`, `Errors`, `Throttles` (Sum), `Duration` (p50, p95) |
| Lambda (toàn account) | `ConcurrentExecutions` (Maximum) |
| API Gateway (`payment-gateway-api-ci`, stage `ci`) | `Count`, `4XXError`, `5XXError` (Sum), `Latency`, `IntegrationLatency` (p50, p95) |
| DynamoDB (`Wallets-ci`) | `TransactionConflict`, `ThrottledRequests`, `ConsumedWriteCapacityUnits` (Sum) |
| CloudWatch Alarm | Lịch sử chuyển trạng thái của 3 Alarm trong khung giờ chạy |

## 6. Tiêu chí đạt

| # | Tiêu chí | Đạt khi |
|---|---|---|
| T1 | Khối lượng | ≥ 300 request đã gửi, thời gian chạy ≤ 11 phút |
| T2 | Bảo toàn tiền | Tổng số dư `L001…L030` sau = 30.000.000; không ví nào âm |
| T3 | Không trừ đúp | Cả 10 đợt xung đột: số `201` ≤ 2 và số dư ví nguồn = 1.000.000 − 400.000 × (số `201`) |
| T4 | Idempotency | 50/50 lệnh trùng trả `409 DUPLICATE_REQUEST` với `txId` trùng lệnh gốc |
| T5 | Lệnh hợp lệ | Mọi lệnh `valid` không nhận `201` đều được liệt kê và giải thích bằng log/metric |
| T6 | Đo throughput | Có số liệu đợt bùng (phân bố mã HTTP) đối chiếu với `Throttles` và `ConcurrentExecutions` |

T5 và T6 là tiêu chí ghi nhận, không phải tiêu chí "phải 100%": mục đích là đo thật và giải thích được, không phải làm cho số đẹp.

## 7. Rủi ro và cách xử lý

| Rủi ro | Cách xử lý |
|---|---|
| Lab account chính tắt giữa chừng → toàn bộ 500 | Đạt bật lab ngay trước phiên, xem thời gian còn lại; dưới 1 giờ thì bấm Start Lab lại trước khi chạy |
| Máy chạy test bận làm độ trễ đo sai | Duy không chạy việc nặng khác trong 10 phút chạy; ghi cấu hình máy và mạng vào summary |
| Token hết hạn giữa chừng | Token 30 phút, tạo ngay lúc bắt đầu |
| Chạy nhầm khi chưa reset → tổng số dư ban đầu sai | Script đọc số dư trước khi chạy; tổng khác 30.000.000 thì dừng, không gửi request |
