# Kiểm thử API ví điện tử giả lập — Tuần 2

Bộ 20 ca kiểm thử dựa trên [thiết kế API](../../docs/api-design.md) và [thiết kế DynamoDB](../../docs/database-design.md). Bảng dưới ghi kết quả mong đợi. Khi chạy trên stage `dev` của Learner Lab chính, ghi kết quả thực tế vào `tests/api/results-week2.md`.

## Chuẩn bị cho một lượt chạy

- Thống nhất với Đạt thời điểm thử để tránh có giao dịch khác làm thay đổi số dư. Kiểm tra W001 có 1.000.000 đồng, W002 có 500.000 đồng, W003 có 100.000 đồng và W999 chưa tồn tại.
- Dùng `Authorization: Bearer <JWT>` trừ ca A01. Cụm “token W001” nghĩa là JWT có `sub=W001`. Mỗi lần đọc số dư để đối chiếu, dùng token của chính ví đó.
- Chạy theo thứ tự trong bảng. Với A01–A05, gọi `GET /wallets/W001`. Chỉ thay đổi điều kiện xác thực được nêu trong từng dòng.
- Với T01–T11 và D01, gọi `POST /transfers` với `Content-Type: application/json`. Dùng một `Idempotency-Key` mới cho mỗi lệnh, kể cả khi chạy lại cả bộ. Riêng T02 dùng lại khóa của T01 và T10 bỏ hẳn header này.

Mẫu T dùng token W001 và nội dung sau. Mỗi dòng ghi rõ phần cần thay đổi so với mẫu.

```json
{"from":"W001","to":"W002","amount":50000}
```

## Danh sách 20 ca kiểm thử

| ID | Mô tả | Request | Kết quả mong đợi |
|---|---|---|---|
| W01 | Xem ví của mình | `GET /wallets/W001`, token W001 | 200, `walletId` là `W001`, `balance` là số nguyên `1000000` |
| W02 | Xem ví người khác | `GET /wallets/W001`, token W002 | 403 `FORBIDDEN_WALLET`, không trả số dư |
| W03 | Xem ví chưa tồn tại | `GET /wallets/W999`, token W999 | 404 `WALLET_NOT_FOUND` |
| A01 | Thiếu thông tin xác thực | Bỏ header `Authorization` | 401 hoặc 403 từ API Gateway |
| A02 | Token hết hạn | Token W001 tạo với `--expired` | 401 hoặc 403 từ API Gateway |
| A03 | Sai đối tượng nhận | Token W001 tạo với `--wrong-aud` | 401 hoặc 403 từ API Gateway |
| A04 | Sai nơi cấp | Token W001 tạo với `--wrong-iss` | 401 hoặc 403 từ API Gateway |
| A05 | Sai chữ ký | Token W001 ký bằng khóa thử khác khóa của môi trường | 401 hoặc 403 từ API Gateway |
| T01 | Chuyển hợp lệ | Mẫu T, lưu khóa vừa tạo dưới tên K1 | 201, có `txId`, `createdAt` và đúng `from`, `to`, `amount`. W001 còn 950.000 đồng, W002 có 550.000 đồng |
| T02 | Gửi lặp giao dịch đã thành công | Gửi lại ngay T01 với cùng nội dung và cùng K1 trong 24 giờ | 409 `DUPLICATE_REQUEST`, `txId` trùng T01. Số dư giữ nguyên như sau T01 |
| T03 | Số dư không đủ | Token W003, W003 → W002, 200.000 đồng | 422 `INSUFFICIENT_FUNDS`, W003 vẫn có 100.000 đồng |
| T04 | Người gọi không sở hữu ví gửi | Token W001, W002 → W001, 50.000 đồng | 403 `FORBIDDEN_WALLET` |
| T05 | Ví nhận chưa tồn tại | Mẫu T, đổi `to` thành `W999` | 404 `WALLET_NOT_FOUND` |
| T06 | Số tiền âm | Mẫu T, đặt `amount` bằng `-1` | 400 `BAD_REQUEST` |
| T07 | Số tiền bằng 0 | Mẫu T, đặt `amount` bằng `0` | 400 `BAD_REQUEST` |
| T08 | Số tiền không nguyên | Mẫu T, đặt `amount` bằng `50000.5` | 400 `BAD_REQUEST` |
| T09 | Chuyển cho chính mình | Mẫu T, đổi `to` thành `W001` | 400 `BAD_REQUEST` |
| T10 | Thiếu khóa chống trùng | Mẫu T, bỏ header `Idempotency-Key` | 400 `BAD_REQUEST` |
| T11 | Thiếu số tiền | Mẫu T, bỏ trường `amount` | 400 `BAD_REQUEST` |
| D01 | Hai lệnh đồng thời cùng trừ tiền từ W003 | Token W003, gửi đồng thời W003 → W001 và W003 → W002, mỗi lệnh 80.000 đồng với hai khóa khác nhau | Đúng một lệnh trả 201. Lệnh kia trả 422 `INSUFFICIENT_FUNDS` hoặc 409 `CONFLICT`. W003 còn 20.000 đồng |

## Cách đối chiếu

- **W02 và W03.** Với W03, mã ví trong token phải trùng mã ví trên đường dẫn. Nếu dùng token W001 để xem W999, Lambda sẽ từ chối quyền truy cập trước khi tra cứu ví.
- **A01–A05.** API Gateway phải từ chối yêu cầu trước khi gọi Lambda nghiệp vụ. Nếu nhận 403 kèm `FORBIDDEN_WALLET`, cần kiểm tra lại vì đây là lỗi quyền sở hữu ví.
- **T01–T11.** Lưu `txId` của T01 để so sánh với T02. Nếu T01 chưa tạo được giao dịch, ghi rõ T02 chưa đủ điều kiện kiểm thử. Sau mỗi lệnh bị từ chối, đối chiếu số dư các ví để phát hiện thay đổi ngoài dự kiến.
- **D01.** Kiểm tra W003 có 100.000 đồng trước khi gửi hai lệnh. Ghi cả hai phản hồi và đọc lại ba ví. Tổng số dư phải là **1.600.000 đồng** và chỉ ví nhận của lệnh 201 được cộng 80.000 đồng.

Nếu các bước trước D01 cho kết quả như dự kiến, số dư cuối lượt chạy sẽ thuộc một trong hai trường hợp sau.

| Ví nhận của lệnh 201 trong D01 | W001 (đồng) | W002 (đồng) | W003 (đồng) |
|---|---:|---:|---:|
| W001 | 1.030.000 | 550.000 | 20.000 |
| W002 | 950.000 | 630.000 | 20.000 |

Khi chạy thật, ghi ID, kết quả mong đợi, mã HTTP, mã lỗi nếu có, thời gian phản hồi (ms) và kết luận từng ca. Ghi riêng các ca chưa chạy hoặc gặp lỗi kết nối. Không lưu khóa ký hay JWT đầy đủ trong kết quả và ảnh minh chứng.
