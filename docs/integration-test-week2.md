# Kiểm thử tích hợp tuần 2

Môi trường: account `771378210330`, `us-east-1`, API `x49qykfzz6` stage `dev`.

## 1. Tổng hợp kết quả

| Đợt                          | Người chạy | Thời điểm    | Kết quả                       | Chi tiết                                                   |
| ---------------------------- | ---------- | ------------ | ----------------------------- | ---------------------------------------------------------- |
| Smoke test sau deploy        | Đạt        | 15/12 ~19:30 | 7/7 PASS                      | ảnh `minhchung/tuan2/dat/20-API-Smoke-Test.png`            |
| Bộ kiểm thử 20 ca            | Duy        | 17/12 00:32  | 20/20 PASS                    | `tests/api/results-week2.md`                               |
| Smoke test sau đổi khóa      | Đạt        | 17/12 06:06  | 7/7 PASS                      | ảnh `minhchung/tuan2/dat/22-Secret-Rotated-Smoke-7of7.png` |
| Double-spend 5 vòng × 4 lệnh | Đạt        | 17/12 06:50  | 5/5 PASS, tổng số dư bảo toàn | `tests/api/double-spend-week2.md`                          |

## 2. Điều thầy cần thấy

- Gửi lặp cùng `Idempotency-Key` → 409 cùng `txId`, số dư không đổi (Duy T02, Đạt smoke).
- Nhiều lệnh đồng thời từ một ví → chỉ 1 lệnh thành công (Duy D01, Đạt A6.3).
- Tổng số dư 3 ví trước và sau mọi đợt test bằng nhau.

## 3. Sự cố đã gặp

| Sự cố                                                                     | Nguyên nhân                                                                                                                                                                                                                                                      | Xử lý                                                         |
| ------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| `GET /wallets/W001` trả 500 khoảng 23:49–00:05 ngày 17/12 khi Duy chạy B7 | Phiên Learner Lab của account chính chưa bật, API Gateway không gọi được Lambda authorizer. Log `pg-authorizer` và `pg-get-wallet` không có lần gọi nào từ 16:40 đến 17:12 UTC; lần gọi đầu 17:12:04 UTC là khởi động lạnh, sau đó chạy bình thường (ảnh 23, 24) | Bật Learner Lab trước mỗi đợt test và trước khi demo          |
| Số dư W001 990.000 / W002 510.000 trước khi Duy chạy B7                   | Smoke test của Đạt (15/12) chuyển 10.000 W001 → W002 nhưng chưa reset số dư                                                                                                                                                                                      | Chạy `seed_wallets.py --reset`; từ nay reset sau mỗi đợt test |
| Khóa test bị lộ khi nhập trong PowerShell                                 | Giá trị khóa hiển thị trên màn hình                                                                                                                                                                                                                              | Đổi khóa, ép authorizer đọc lại (A6.1); khóa cũ trả 401       |

**Tái hiện lỗi 500 (17/12):**

| Bước               | Thời điểm | Kết quả `smoke_api.py`                                                          | Ảnh |
| ------------------ | --------- | ------------------------------------------------------------------------------- | --- |
| End Lab, gọi API   | 06:15     | 1/7: 6 request có token trả `500 {"message":null}`; request không token trả 401 | 25  |
| Start Lab, gọi lại | 06:20     | 7/7 PASS                                                                        | 26  |

Request không token vẫn ra 401 vì API Gateway tự từ chối khi thiếu header `Authorization`, không cần gọi Lambda. Mọi request có token đều phải qua Lambda authorizer, nên khi phiên lab chưa bật, API Gateway trả 500.

## 4. Nhận xét

- **Độ trễ.** Request đầu tiên sau một thời gian không dùng chậm rõ rệt vì Lambda phải khởi động lạnh: 14,2 giây ở smoke test 15/12 (cả `pg-authorizer` và `pg-get-wallet` cùng khởi động), 8,3 giây ở ca T01 của Duy, log authorizer ghi riêng phần khởi động là khoảng 5,2 giây. Các request sau đó mất khoảng 0,8–1,7 giây. Con số này đo từ máy ở Việt Nam tới `us-east-1` nên gồm cả thời gian mạng; thời gian xử lý trong Lambda chỉ vài ms đến khoảng 100 ms (theo dòng `REPORT` trong CloudWatch).
- **Tính đúng.** Qua 3 đợt kiểm thử của hai người (34 request riêng lẻ và 6 lần bắn đồng thời), không lần nào bị trừ tiền hai lần hoặc lệch tổng số dư. Gửi lặp cùng `Idempotency-Key` luôn trả 409 kèm `txId` cũ; khi nhiều lệnh cùng rút từ một ví, DynamoDB chỉ cho đúng một lệnh thành công. Nhóm không phải tự viết khóa hay kiểm tra số dư trước khi trừ, vì điều kiện `balance >= :amt` được kiểm tra trong cùng giao dịch.
- **Giới hạn của Learner Lab.** Account chỉ cho tối đa 10 Lambda chạy đồng thời, và mỗi request dùng 2 Lambda (authorizer và Lambda nghiệp vụ). Vì vậy double-spend chỉ bắn 4 lệnh mỗi vòng. Load test tuần 4 (≥ 100 lệnh trong 10 phút) cần giữ số request đồng thời ở mức tương tự; vượt quá sẽ bị throttling (429) và kết quả bị nhiễu bởi giới hạn môi trường chứ không phản ánh hệ thống. Tuần 4 nhóm sẽ so sánh thêm cache authorizer 0 giây và 300 giây, vì cache giảm số lần gọi authorizer, tức giảm số Lambda chạy cùng lúc.
- **Vận hành.** Lỗi 500 ngày 17/12 cho thấy API chỉ hoạt động khi phiên Learner Lab của account chính đang bật. Trước mỗi đợt test và khi demo, phải bật lab, gọi thử một request để làm nóng Lambda, rồi mới chạy test chính.
