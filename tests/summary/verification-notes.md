# Ghi nhận kiểm thử của Bùi Đức Duy

Các dòng dưới đây được chép lại từ kết quả terminal và xác nhận của người chạy. Đây là bản ghi bổ sung cho những lượt chưa lưu stdout riêng. Giờ Việt Nam, năm 2026.

| Ngày | Kiểm tra | Kết quả quan sát |
|---|---|---|
| 23/12 | Python 3.12, pytest -q tests/unit | 64 passed, 1 warning in 1.42s |
| 23/12 | D4, đặt pg-api-5xx-ci sang ALARM thủ công | Đã xác nhận SNS và nhận email thử. Chỉ kiểm tra đường gửi thông báo. |
| 24/12 | D5, kích pg-transaction-canceled-ci bằng giao dịch | 12/12 phản hồi 422, W003 giữ nguyên. Alarm chuyển trạng thái và đã nhận email. |
| 28/12 lúc 01:02 | Python 3.12, pytest -q tests/unit | 85 passed, 1 warning in 1.76s |
| 28/12 lúc 18:09 | Dry-run và pytest -q tests/unit/test_load_test.py | Lịch 200 + 50 + 10 × 5 + 20 = 320 trong 600 giây, không gọi API. 16 passed in 1.27s. |

Cảnh báo PyJWT ở hai lượt toàn bộ liên quan đến độ dài khóa HMAC trong kiểm thử. Mốc 85 ca phản ánh mã tại thời điểm chạy, trước khi bổ sung test xuất metric. Không cộng 16 ca chạy riêng vào 85.

Đối chiếu [nhật ký tuần 3](../../worklogs/week3.md), [cấu hình cảnh báo](../../docs/monitoring.md) và [ảnh dry-run](../../minhchung/tuan4/duy/01-LoadTest-DryRun.png).
