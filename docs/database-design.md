# Thiết kế cơ sở dữ liệu (DynamoDB)

Ba bảng, chế độ **On-demand**, Region `us-east-1`, tag `Project=payment-gateway`, `Owner=<MSSV>`, `Week=<tuần>`.

## 1. Bảng `Wallets`

| Thuộc tính | Kiểu | Vai trò | Ghi chú |
|---|---|---|---|
| `walletId` | String | Partition key | Ví dụ `W001` |
| `balance` | Number | | Số nguyên, đơn vị đồng, không âm |
| `ownerName` | String | | Tên chủ ví (dữ liệu giả lập) |
| `updatedAt` | String | | ISO 8601 |

Dữ liệu mẫu (seed):

| walletId | balance | ownerName |
|---|---:|---|
| W001 | 1000000 | Test User 1 |
| W002 | 500000 | Test User 2 |
| W003 | 100000 | Test User 3 |

## 2. Bảng `Transactions`

| Thuộc tính | Kiểu | Vai trò | Ghi chú |
|---|---|---|---|
| `txId` | String | Partition key | `TX-` + UUID |
| `fromWallet` | String | | |
| `toWallet` | String | | |
| `amount` | Number | | Số nguyên dương |
| `requestId` | String | | Giá trị header `Idempotency-Key` |
| `createdAt` | String | | ISO 8601 |

## 3. Bảng `Idempotency`

| Thuộc tính | Kiểu | Vai trò | Ghi chú |
|---|---|---|---|
| `requestId` | String | Partition key | Giá trị header `Idempotency-Key` |
| `txId` | String | | Giao dịch đã tạo bởi key này |
| `createdAt` | String | | ISO 8601 |
| `expiresAt` | Number | **TTL attribute** | Epoch giây, `createdAt + 86400` (24 giờ) |

Bật **Time to Live** trên thuộc tính `expiresAt`. TTL của DynamoDB xóa item trễ (không đúng giây hết hạn), nên Lambda vẫn tự so `expiresAt` với thời gian hiện tại.

## 4. Vì sao tách 3 bảng

- Mỗi bảng một trách nhiệm, đọc tên là hiểu, dễ giải thích và dễ chụp minh chứng.
- `TransactWriteItems` cho phép ghi nhiều bảng trong một giao dịch, nên tách bảng không làm mất tính nguyên tử.
- Thiết kế một bảng (single-table) tối ưu số lần đọc hơn, nhưng ở quy mô đề tài không cần và khó trình bày.

## 5. Các thao tác truy cập

| Thao tác | Bảng | API DynamoDB |
|---|---|---|
| Xem số dư | `Wallets` | `GetItem` |
| Chuyển tiền | `Wallets`, `Transactions`, `Idempotency` | `TransactWriteItems` (4 thao tác, xem [api-design.md](api-design.md)) |
| Lấy `txId` cũ khi trùng key | `Idempotency` | `GetItem` |
