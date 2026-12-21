# Giám sát và cảnh báo (CloudWatch Alarm + SNS)

Tài liệu chốt 3 CloudWatch Alarm của hệ thống Payment Gateway: đo metric nào, ngưỡng bao nhiêu, vì sao chọn ngưỡng đó. Script `scripts/create_alarms.sh` tạo Alarm **đúng theo các thông số ở mục 3**; muốn đổi ngưỡng thì sửa tài liệu này trước rồi mới sửa script.

- Người chốt ngưỡng: Đỗ Thành Đạt (A). Người viết script SNS/Alarm: Bùi Đức Duy (B).
- Áp dụng cho stack `payment-gateway-ci` (tham số `Stage=ci`). Với stage khác, thay hậu tố `-ci` bằng `-<stage>`.
- Kênh thông báo: SNS topic `payment-gateway-alerts`, subscription email cho cả hai thành viên.

## 1. Hành vi của code quyết định chọn metric nào

Ngưỡng chỉ đúng khi biết lỗi nào sinh ra metric nào. Kiểm tra code hiện tại:

| Hàm | Khi có lỗi | Hệ quả với metric |
|---|---|---|
| `pg-authorizer` | Token sai/hết hạn/thiếu → `raise Exception("Unauthorized")` (đây là cách API Gateway yêu cầu để trả 401) | **Mỗi token sai làm tăng `AWS/Lambda Errors`** của authorizer. Đây là hành vi đúng, không phải sự cố |
| `pg-transfer` | Bọc `transact_write_items` trong `try/except`: lỗi nghiệp vụ trả 4xx; lỗi khác in `Unexpected error` và trả `500 INTERNAL_ERROR` | Lỗi DynamoDB **không** làm tăng `Errors` (hàm vẫn trả về bình thường) mà làm tăng **`5XXError` của API Gateway**. `Errors` chỉ tăng khi hàm chết thật: timeout, hết bộ nhớ, lỗi import, lỗi ngoài khối `try` |
| `pg-transfer` | Mọi lần `TransactWriteItems` bị hủy đều in một dòng `Transaction canceled: [mã lý do]` **trước** khi đổi sang mã HTTP | Đếm được bằng metric filter. Dòng này xuất hiện cho cả 422 (không đủ tiền), 404 (ví không tồn tại), 409 (trùng request, xung đột) |
| `pg-get-wallet` | Không có `try/except` quanh `get_item` | Lỗi DynamoDB (mất quyền, sai tên bảng) làm tăng `Errors`; API Gateway trả 502, tăng `5XXError` |

**Đối chiếu với số liệu thật tuần 2** (account `771378210330`, 16/12–19/12, giờ địa phương, `Sum`):
- [`01-Lambda-Errors-Week2.png`](https://github.com/DatGenzo/AWS-Payment-Gateway/blob/main/minhchung/tuan3/dat/01-Lambda-Errors-Week2.png): `Errors` của `pg-authorizer` có giá trị vào ngày 17/12, trùng ngày chạy bộ test có các ca token sai; `pg-transfer` và `pg-get-wallet` không có lỗi trong cùng khoảng thời gian, dù đã xử lý smoke test, 20 ca test và double-spend test.
- [`02-ApiGateway-5XX-17-12.png`](https://github.com/DatGenzo/AWS-Payment-Gateway/blob/main/minhchung/tuan3/dat/02-ApiGateway-5XX-17-12.png): `5XXError` của `payment-gateway-api` có một điểm 6 lỗi vào ngày 17/12, trùng buổi tái hiện sự cố `500 {"message":null}` khi phiên lab tắt.

DynamoDB **không** có metric gốc đếm `TransactionCanceledException` theo từng ứng dụng, nên dùng **CloudWatch Logs metric filter** trên log của `pg-transfer`.

## 2. Nguyên tắc chung

- **Chỉ cảnh báo lỗi phía server hoặc dấu hiệu bất thường**, không cảnh báo lỗi phía client (401, 403, 400). Lỗi client là hệ thống đang làm đúng việc từ chối.
- **`--treat-missing-data notBreaching`** cho cả 3 Alarm: hệ thống dev/demo có lúc không có request nào; không có dữ liệu nghĩa là không có lỗi, Alarm phải ở trạng thái OK, không chuyển sang INSUFFICIENT_DATA rồi gây hiểu nhầm.
- Dùng thống kê **`Sum`** (đếm số lần), không dùng `Average`: lưu lượng thấp, tỷ lệ phần trăm dao động mạnh và khó giải thích.
- Một datapoint vượt ngưỡng là đủ báo (`evaluation-periods 1`, `datapoints-to-alarm 1`): hệ thống thanh toán ưu tiên phát hiện sớm; nhiễu đã được lọc bằng ngưỡng và độ dài chu kỳ.

## 3. Ba Alarm đã chốt

### 3.1. `pg-lambda-errors-ci` — Lambda xử lý nghiệp vụ bị lỗi

| Thông số | Giá trị |
|---|---|
| Metric | `AWS/Lambda` `Errors`, `FunctionName` = `pg-transfer-ci` và `pg-get-wallet-ci`, cộng bằng metric math `FILL(e1,0) + FILL(e2,0)` |
| Thống kê / chu kỳ | `Sum` / 60 giây |
| Điều kiện | `>= 1` trong 1 chu kỳ (1/1) |
| Không áp dụng | `pg-authorizer-ci` |

**Lý do:**
- Với cách viết code ở mục 1, `Errors` của hai hàm này **không bao giờ** tăng do lỗi nghiệp vụ, chỉ tăng khi hàm chết (timeout 15 giây, lỗi code, mất quyền đọc bảng ở `pg-get-wallet`). Lúc bình thường giá trị là 0, nên **một lần lỗi đã là bất thường** → ngưỡng 1.
- Chu kỳ 60 giây để báo nhanh nhất có thể với metric độ phân giải chuẩn.
- **Không đặt cho authorizer** vì mỗi token sai đều tính là `Errors` (mục 1): chạy bộ test 20 ca (có 5 ca token sai/hết hạn/sai `iss`/sai `aud`) hoặc một người gửi token rác cũng làm Alarm kêu, cảnh báo giả liên tục thì người trực sẽ bỏ qua cả cảnh báo thật. Sự cố thật của authorizer (không gọi được, như lỗi 500 ngày 17/12) đã được Alarm 5xx ở mục 3.3 bắt.
- Dùng `FILL(…, 0)` vì khi chỉ một trong hai hàm có dữ liệu ở một phút, phép cộng hai chuỗi thiếu điểm sẽ không ra giá trị; `FILL` coi phút không có dữ liệu là 0.

### 3.2. `pg-transaction-canceled-ci` — Giao dịch bị hủy tăng đột biến

| Thông số | Giá trị |
|---|---|
| Metric filter | Log group `/aws/lambda/pg-transfer-ci`, pattern `"Transaction canceled"` → metric `TransactionCanceled`, namespace `PaymentGateway`, giá trị `1` mỗi dòng khớp, không đặt default value |
| Thống kê / chu kỳ | `Sum` / 300 giây (5 phút) |
| Điều kiện | `>= 10` trong 1 chu kỳ (1/1) |

**Lý do:**
- Giao dịch bị hủy **có một phần là bình thường**: người dùng chuyển quá số dư (422), bấm gửi lại (409 trùng request). Vì vậy không đặt ngưỡng 1.
- **10 lần trong 5 phút** là mức vượt xa thao tác bình thường của người dùng trong môi trường demo (vài lệnh mỗi phút), nhưng bắt được các tình huống cần người xem:
  - nhiều lệnh đồng thời tranh nhau một ví (kiểu double-spend: bộ `double_spend_test.py` 5 vòng × 4 lệnh tạo khoảng 15 lần hủy trong chưa tới 1 phút → Alarm **sẽ kêu, đúng thiết kế**);
  - client gửi lại liên tục (retry storm) bằng cùng `Idempotency-Key`;
  - lỗi dữ liệu làm điều kiện luôn sai (ví bị xóa → 404 hàng loạt).
- Chu kỳ 5 phút thay vì 1 phút: số lần hủy tính theo đợt, chu kỳ dài gom được cả đợt và đỡ báo giả khi chỉ có 2–3 lệnh lỗi rải rác.
- Lưu ý cho load test tuần 4: kịch bản dùng `Idempotency-Key` khác nhau và số dư đủ thì không có lệnh bị hủy; nếu Alarm này kêu trong lúc load test thì đó là tín hiệu cần phân tích (thường là `TransactionConflict` khi nhiều lệnh cùng chạm một ví).

### 3.3. `pg-api-5xx-ci` — API Gateway trả lỗi phía server

| Thông số | Giá trị |
|---|---|
| Metric | `AWS/ApiGateway` `5XXError`, dimension `ApiName` = `payment-gateway-api-ci`, `Stage` = `ci` |
| Thống kê / chu kỳ | `Sum` / 300 giây |
| Điều kiện | `>= 3` trong 1 chu kỳ (1/1) |

**Lý do:**
- 5xx là lỗi phía server mà người dùng nhìn thấy, gom được mọi nguồn: `pg-transfer` trả `500 INTERNAL_ERROR`, Lambda timeout/chết (502/504), **authorizer không gọi được** (`500 {"message":null}` như sự cố 17/12 khi phiên lab tắt).
- **3 lần trong 5 phút** thay vì 1: một lỗi 5xx đơn lẻ có thể là lỗi thoáng qua (Lambda khởi động lạnh, DynamoDB tạm thời từ chối), còn lỗi do hàm chết thì Alarm 3.1 đã báo ngay từ lần đầu. Sự cố thật như ngày 17/12 làm **mọi** request đều 500, chỉ 3 request là đủ chạm ngưỡng.
- Không cảnh báo `4XXError`: 401/403/409/422 là phản hồi đúng của hệ thống.

## 4. Kiểm chứng ngưỡng

| Alarm | Cách kích | Kết quả mong đợi |
|---|---|---|
| Đường gửi email (mọi Alarm) | `aws cloudwatch set-alarm-state --alarm-name <tên> --state-value ALARM --state-reason "test"` | Email ALARM tới cả hai địa chỉ |
| `pg-transaction-canceled-ci` | `scripts/trigger_alarms.py`: 12 lệnh tuần tự, W003 chuyển 10.000.000 (vượt số dư), mỗi lệnh một `Idempotency-Key` mới → 12 lần 422 trong < 5 phút | Sum = 12 ≥ 10 → ALARM → email; số dư W003 không đổi |
| `pg-api-5xx-ci` | (tùy chọn) End Lab rồi gọi API có token hợp lệ ≥ 3 lần sau khi bật lại lab — tái hiện sự cố 17/12 | ALARM |

Kết quả thật ghi vào báo cáo tuần 3 kèm ảnh (không ghi trước khi chạy).

## 5. Giới hạn

- Metric độ phân giải chuẩn và cách CloudWatch đánh giá Alarm làm cảnh báo đến chậm khoảng 1–5 phút sau sự cố.
- Metric filter chỉ đếm từ lúc được tạo; log group `/aws/lambda/pg-transfer-ci` phải tồn tại (hàm đã chạy ít nhất 1 lần) trước khi tạo filter.
- Ngưỡng chọn cho môi trường demo lưu lượng thấp; với lưu lượng thật nên chuyển Alarm 3.2 và 3.3 sang tỷ lệ phần trăm trên tổng request.
