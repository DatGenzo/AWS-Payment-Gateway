# Tổng hợp kiểm thử cổng thanh toán mô phỏng

Ba lượt kiểm thử API đều đạt 20/20. Trong phiên tải chính thức, 320 yêu cầu tạo 239 giao dịch. Tổng số dư 30 ví giữ nguyên 30.000.000 đồng và không có ví âm. Cả 50 yêu cầu gửi trùng đều trả đúng mã giao dịch gốc.

## Kết quả theo từng lượt

Ngày theo giờ Việt Nam, tháng 12/2026. Commit chỉ phiên bản mã hoặc minh chứng của lượt tương ứng. Bản ghi bổ sung ghi rõ các số liệu chép từ terminal. Không cộng các lượt lặp thành số ca độc lập.

| Loại | Ngày | Quy mô và kết quả | Văn bản đối chiếu | Commit |
|---|---|---|---|---|
| Smoke dev sau triển khai | 15/12 | 7/7 đạt | [Tích hợp tuần 2](integration-test-week2.md) | e0c1c85 |
| API dev | 17/12 | 20/20 đạt | [Kết quả](../tests/api/results-week2.md) | aa71431 |
| Smoke dev sau đổi khóa và bật lại lab | 17/12 | 7/7 lúc 06:06 và 7/7 lúc 06:20. Có lỗi khi lab tắt giữa hai lượt. | [Diễn biến](integration-test-week2.md) | 69f8783 |
| Double-spend dev | 17/12 | 5/5 vòng, mỗi vòng đúng 1 trong 4 lệnh thành công. Tổng 1.600.000 đồng. | [Từng vòng](../tests/api/double-spend-week2.md) | f65c9bf |
| Smoke ci | 22/12 | 7/7 đạt | [Nhật ký C4](../worklogs/week3.md) | 1d2113c |
| API ci qua --stack | 22/12 | 20/20 đạt | [Lượt 18:57](../tests/api/results-week3.md) | 1d2113c |
| Unit tuần 3 | 23/12 | 64 đạt, 1 cảnh báo | [Ghi nhận](../tests/summary/verification-notes.md) | b2427b4 |
| API ci qua API_URL | 23/12 | 20/20 đạt | [Lượt 22:45](../tests/api/results-week3.md) | c503168 |
| D4, thử SNS thủ công | 23/12 | Nhận email sau khi đặt ALARM | [Ghi nhận](../tests/summary/verification-notes.md) | 645432c |
| D5, kích cảnh báo bằng giao dịch | 24/12 | 12/12 trả 422, W003 không đổi, nhận email | [Ghi nhận](../tests/summary/verification-notes.md) · [Nhật ký](../worklogs/week3.md) | 755ae81, 432b95b |
| Unit tuần 4 sau F1 | 28/12 | 85 đạt, 1 cảnh báo | [Ghi nhận](../tests/summary/verification-notes.md) | fb19fef |
| F2, dry-run và unit tải | 28/12 | 320 lệnh dự kiến, 16 test đạt | [Ghi nhận](../tests/summary/verification-notes.md) | 89a5ab6 |
| Tải thử ci | 28/12 | 20 lệnh, 56,4 giây. Chỉ dùng kiểm tra kịch bản. | [Lượt thử](../tests/load/load-trial-summary.md) | 30d8193 |
| F3, tải chính thức | 28/12 | 320 lệnh trong 598,4 giây | [Tổng hợp](../tests/load/load-week4-summary.md) · [CSV](../tests/load/load-week4-requests.csv) · [CloudWatch](../tests/load/metrics-week4.md) | 244a95e, b7b2ac2 |
| F4, smoke ci lúc 23:23 | 28/12 | 7/7 đạt, GET đầu 13.694 ms, POST đầu 7.730 ms | [Output đủ 12 dòng](../tests/smoke/smoke-week4.txt) | 8e6ffc1 |

Độ trễ smoke được đo từ máy khách. Con số 13.694 ms bao gồm thời gian mạng và xử lý dịch vụ. Muốn tách riêng thời gian khởi tạo Lambda cần đối chiếu Init Duration. Lệnh POST lặp trả 409 cùng txId với POST đầu. Ba ca thiếu token, token hết hạn và sai audience đều trả 401.

## Đối chiếu phiên tải 22:53:21–23:03:19 ngày 28/12

| Nhóm | Lệnh | HTTP 201 | Phản hồi còn lại | p50 (ms) | p95 (ms) |
|---|---:|---:|---|---:|---:|
| Hợp lệ | 200 | 200 | Không | 812 | 844 |
| Gửi trùng | 50 | 0 | 50 × 409 DUPLICATE_REQUEST | 797 | 844 |
| Cùng tranh số dư | 50 | 20 | 29 × 422 và 1 × 409 CONFLICT | 813 | 6.250 |
| Bùng tải | 20 | 19 | 1 × 409 CONFLICT | 1.797 | 2.250 |
| Toàn phiên | 320 | 239 | 81 phản hồi 4XX | 812 | 1.813 |

- **T1.** 320 lệnh trong 598,4 giây, trung bình 0,535 lệnh/giây theo lịch gửi. Đây chưa phải công suất tối đa. Các phân vị dùng nearest-rank trên CSV, không tính 60 GET đối chiếu ví.
- **T2–T3.** Tổng tiền trước và sau bằng nhau. Mỗi ví L021–L030 chỉ chấp nhận 2 trong 5 lệnh, còn 1.000.000 − 2 × 400.000 = 200.000 đồng. Cả 10 vòng đều khớp.
- **T4–T5.** 50/50 lệnh gửi lại có txId khớp. Cả 200 lệnh hợp lệ đều trả 201. Tỷ lệ tạo giao dịch trên toàn bộ kịch bản là 74,69%, gồm cả các ca cố ý gửi trùng và vượt số dư trong mẫu số.
- **T6.** Đợt bùng có 19/20 lệnh thành công. Lúc 23:02, toàn tài khoản đạt đỉnh 9 Lambda đồng thời, không ghi nhận throttling. Lệnh còn lại trả 409 CONFLICT. Không có 5XX.

API Gateway ghi 380 yêu cầu gồm 320 POST và 60 GET. Số 4XX khớp 50 + 29 + 2 = 81 và [81 bản ghi hủy](../tests/load/logs-canceled-week4.txt). Cảnh báo giao dịch hủy chuyển sang ALARM lúc 22:56:37 và về OK lúc 23:08:37. Xem [phân tích tải](load-test-analysis.md) và [kế hoạch](load-test-plan.md).
