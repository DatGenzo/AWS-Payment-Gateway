# Thiết kế API

API Gateway loại **REST API**, tên `payment-gateway-api`, stage `dev`, Region `us-east-1`.
Mọi endpoint đều đi qua Lambda Authorizer `pg-authorizer`.

## 1. Xác thực

Header bắt buộc: `Authorization: Bearer <JWT>`

| Claim          | Giá trị                            | Kiểm tra trong authorizer        |
| -------------- | ---------------------------------- | -------------------------------- |
| `alg` (header) | `HS256`                            | Chỉ chấp nhận HS256              |
| `iss`          | `payment-gateway-test-issuer`      | Phải khớp                        |
| `aud`          | `payment-gateway-api`              | Phải khớp                        |
| `sub`          | Mã ví của người dùng, ví dụ `W001` | Truyền sang Lambda qua `context` |
| `iat`          | Thời điểm cấp (epoch giây)         |                                  |
| `exp`          | `iat + 900` (15 phút)              | Hết hạn thì từ chối              |

Khóa ký HS256 lưu trong Secrets Manager, secret `payment-gateway/jwt-secret`. Token test do script Python trên máy cấp, đọc khóa từ cùng secret đó.

Token sai chữ ký, hết hạn, sai `iss` hoặc `aud` → authorizer trả `Deny` → API Gateway trả **401/403**, request không tới Lambda nghiệp vụ.

## 2. `POST /transfers` — chuyển tiền

Lambda: `pg-transfer`

**Header**

| Header            | Bắt buộc | Ghi chú                                    |
| ----------------- | -------- | ------------------------------------------ |
| `Authorization`   | Có       | `Bearer <JWT>`                             |
| `Idempotency-Key` | Có       | Chuỗi duy nhất cho mỗi lệnh, ví dụ UUID v4 |
| `Content-Type`    | Có       | `application/json`                         |

**Body**

```json
{ "from": "W001", "to": "W002", "amount": 50000 }
```

| Trường   | Kiểu    | Ràng buộc                    |
| -------- | ------- | ---------------------------- |
| `from`   | string  | Phải trùng `sub` trong token |
| `to`     | string  | Khác `from`, ví phải tồn tại |
| `amount` | integer | Số nguyên dương, đơn vị đồng |

**Phản hồi**

| Mã          | Khi nào                                                                                 | Body                                             |
| ----------- | --------------------------------------------------------------------------------------- | ------------------------------------------------ |
| `201`       | Chuyển thành công                                                                       | `{"txId","from","to","amount","createdAt"}`      |
| `400`       | Thiếu field, `amount` không phải số nguyên dương, `from == to`, thiếu `Idempotency-Key` | `{"error":"BAD_REQUEST","message":...}`          |
| `401`/`403` | Authorizer từ chối token                                                                | Do API Gateway trả                               |
| `403`       | `from` khác `sub` của token                                                             | `{"error":"FORBIDDEN_WALLET"}`                   |
| `404`       | Ví nhận không tồn tại                                                                   | `{"error":"WALLET_NOT_FOUND"}`                   |
| `409`       | `Idempotency-Key` đã dùng                                                               | `{"error":"DUPLICATE_REQUEST","txId":<txId cũ>}` |
| `422`       | Không đủ số dư                                                                          | `{"error":"INSUFFICIENT_FUNDS"}`                 |
| `500`       | Lỗi không lường trước                                                                   | `{"error":"INTERNAL_ERROR"}`                     |

## 3. `GET /wallets/{id}` — xem số dư

Lambda: `pg-get-wallet`

| Mã    | Khi nào                   | Body                           |
| ----- | ------------------------- | ------------------------------ |
| `200` | Có ví, `{id}` trùng `sub` | `{"walletId","balance"}`       |
| `403` | `{id}` khác `sub`         | `{"error":"FORBIDDEN_WALLET"}` |
| `404` | Không có ví               | `{"error":"WALLET_NOT_FOUND"}` |

## 4. Luồng xử lý `POST /transfers`

1. API Gateway gọi `pg-authorizer`. Authorizer đọc khóa từ Secrets Manager, giải mã JWT bằng PyJWT, kiểm tra chữ ký, `exp`, `iss`, `aud`. Hợp lệ thì trả `Allow` kèm `context.walletId = sub`.
2. `pg-transfer` kiểm tra input và so `from` với `context.walletId`.
3. `pg-transfer` gọi một `TransactWriteItems` gồm 4 thao tác:

| Vị trí | Thao tác                                                 | Điều kiện                         |
| ------ | -------------------------------------------------------- | --------------------------------- |
| 0      | `Update` `Wallets[from]`: `balance = balance - :amount`  | `balance >= :amount`              |
| 1      | `Update` `Wallets[to]`: `balance = balance + :amount`    | `attribute_exists(walletId)`      |
| 2      | `Put` `Transactions[txId]`                               | `attribute_not_exists(txId)`      |
| 3      | `Put` `Idempotency[requestId]` (kèm `txId`, `expiresAt`) | `attribute_not_exists(requestId)` |

4. Thành công → `201`. Nếu bị hủy (`TransactionCanceledException`), đọc `CancellationReasons` theo vị trí:
   - vị trí 3 lỗi điều kiện → đọc `txId` cũ trong bảng `Idempotency` → `409`
   - vị trí 0 lỗi điều kiện → `422`
   - vị trí 1 lỗi điều kiện → `404`
   - lý do `TransactionConflict` (hai lệnh đụng cùng ví đúng lúc) → `409 CONFLICT`, client thử lại sau

## 5. Ghi chú

- Lệnh bị hủy thì **không** ghi idempotency key, vì key nằm trong cùng transaction. Gửi lại cùng key sau khi nạp thêm tiền sẽ được xử lý như lệnh mới. Nhóm chủ đích chọn cách này: chỉ "khóa" key khi tiền đã thật sự chuyển.
- Key hết hạn sau 24 giờ (`expiresAt`). DynamoDB TTL xóa trễ nên code vẫn tự so `expiresAt`.

## 6. Môi trường dev (tuần 2)

| Mục              | Giá trị                                                                                  |
| ---------------- | ---------------------------------------------------------------------------------------- |
| Invoke URL       | `https://x49qykfzz6.execute-api.us-east-1.amazonaws.com/dev`                             |
| Account / Region | `771378210330` / `us-east-1`                                                             |
| API              | `payment-gateway-api` (REST, Regional), stage `dev`                                      |
| Authorizer       | `jwt-authorizer`, loại TOKEN, nguồn `Authorization`, cache tắt (TTL 0)                   |
| Route            | `POST /transfers` → `pg-transfer` · `GET /wallets/{id}` → `pg-get-wallet` (Lambda proxy) |
| Kiểm tra nhanh   | `scripts/smoke_api.py` (cần `API_URL`, `JWT_SECRET`)                                     |

Secret ký token **không** ghi ở đây; thành viên cần chạy test nhận riêng từ Đạt.
