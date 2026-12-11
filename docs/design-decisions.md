# Quyết định thiết kế

Ghi lại các lựa chọn của nhóm và lý do. Cập nhật khi có thay đổi.

| ID | Quyết định | Lý do |
|---|---|---|
| D-01 | Hai endpoint: `POST /transfers`, `GET /wallets/{id}` | Đủ yêu cầu đề, ít endpoint, dễ kiểm thử. Không làm API đăng nhập vì đề không yêu cầu |
| D-02 | Ba bảng DynamoDB `Wallets`, `Transactions`, `Idempotency` | Tách theo trách nhiệm, dễ giải thích |
| D-03 | Chuyển tiền bằng một `TransactWriteItems` 4 thao tác | Cả 4 cùng thành công hoặc cùng không xảy ra. Double-spend và request trùng đều bị DynamoDB từ chối bằng điều kiện, nhóm không tự viết khóa |
| D-04 | Python 3.12, PyJWT đóng gói thành Lambda layer | Đề bắt PyJWT; runtime Lambda không có sẵn. HS256 chỉ cần PyJWT thuần Python, không cần thư viện biên dịch |
| D-05 | Token test cấp bằng script Python chạy trên máy | Không có API đăng nhập; script đọc khóa từ Secrets Manager, không hard-code |
| D-06 | Tuần 1–2 dựng tay trên Console, tuần 3 chuyển sang SAM + CI/CD | Hiểu từng dịch vụ trước khi viết template |
| D-07 | API Gateway loại REST API | Lambda Authorizer có cache và truyền `context`; đề yêu cầu Lambda Authorizer |
| D-08 | JWT HS256, `iss`/`aud` cố định, `exp` 15 phút, `sub` = mã ví | Yêu cầu nâng cao số 2 bắt kiểm `exp`, `iss`, `aud` |
| D-09 | Lambda chuyển tiền kiểm tra `from` trùng `sub` của token | Authorizer chỉ xác thực người gọi; nếu không kiểm tra chủ ví thì token hợp lệ bất kỳ chuyển được tiền từ ví người khác |
| D-10 | `amount` là số nguyên, đơn vị đồng | Tránh sai số số thực và lỗi kiểu `Decimal` khi ghi DynamoDB |
| D-11 | Idempotency key sống 24 giờ, lưu `expiresAt` | TTL của DynamoDB xóa trễ nên code tự kiểm tra hạn |
| D-12 | Trùng key trả `409` kèm `txId` cũ | Client biết lệnh đã xử lý; phân biệt với thiếu số dư qua `CancellationReasons` |
| D-13 | Bảng mã lỗi thống nhất (xem [api-design.md](api-design.md)) | Kiểm thử và load test đếm kết quả theo từng loại |
| D-14 | Load test bằng script Python (`concurrent.futures` + `requests`) chạy trên máy | Không thêm công cụ ngoài; độ trễ đo được gồm cả mạng từ máy tới AWS |
| D-15 | Sơ đồ kiến trúc vẽ bằng draw.io, lưu file gốc trong repo | Sửa lại được khi kiến trúc đổi |
| D-16 | Không dùng VPC | Lambda không truy cập tài nguyên private; thêm VPC phải có NAT/VPC endpoint, tốn phí |
| D-17 | Tag `Project`, `Owner`, `Week` cho mọi tài nguyên | Đề yêu cầu `Project`/`Owner`; thêm `Week` để đối chiếu tài nguyên với báo cáo từng tuần |
| D-18 | Account Learner Lab của Đạt là môi trường chính | Learner Lab không chia quyền giữa hai account; một account chính giúp minh chứng và chi phí thống nhất |
