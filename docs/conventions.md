# Quy ước làm việc của nhóm

## 1. Commit message

Theo dạng `loại(phạm vi): mô tả ngắn` bằng tiếng Anh, viết thường, không dấu chấm cuối.

| Loại | Dùng khi | Ví dụ |
|---|---|---|
| `feat` | Thêm chức năng, mã Lambda, script mới | `feat(authorizer): validate exp iss aud with PyJWT` |
| `fix` | Sửa lỗi | `fix(transfer): return 422 when balance is insufficient` |
| `docs` | Tài liệu, worklog, báo cáo | `docs(api): add transfer api design` |
| `test` | Thêm hoặc sửa kiểm thử | `test(transfer): add duplicate idempotency key case` |
| `chore` | Cấu hình repo, `.gitignore`, sắp xếp thư mục | `chore: init repository structure` |
| `docs(evidence)` | Ảnh minh chứng | `docs(evidence): add week1 dynamodb tables screenshots` |

Quy tắc:
- Mỗi commit một việc. Không gom tài liệu, code và ảnh của nhiều việc vào một commit.
- Ai làm thì người đó commit bằng tài khoản GitHub của mình, để thầy thấy tác giả commit đúng người.
- Commit và push **trước** giờ nộp báo cáo.

## 2. Ảnh minh chứng

- Đường dẫn: `minhchung/tuanN/<dat|duy|integration>/NN-Ten-Mo-Ta.png`
- `NN` là số thứ tự hai chữ số, đánh lại từ `01` trong từng thư mục.
- Ảnh Console phải thấy rõ **Account ID**, **Region** và **thời gian** (đồng hồ hệ thống ở góc màn hình).
- Không chụp lộ secret, token đầy đủ, mật khẩu.

## 3. Tag tài nguyên AWS

| Key | Giá trị |
|---|---|
| `Project` | `payment-gateway` |
| `Owner` | MSSV người tạo (`24110192` hoặc `24110177`) |
| `Week` | Tuần tạo tài nguyên (`1`, `2`, `3`, `4`) |

## 4. Tên tài nguyên AWS

| Tài nguyên | Tên |
|---|---|
| DynamoDB | `Wallets`, `Transactions`, `Idempotency` |
| Lambda | `pg-authorizer`, `pg-transfer`, `pg-get-wallet` |
| Lambda layer | `pg-pyjwt` |
| Secret | `payment-gateway/jwt-secret` |
| API Gateway (REST) | `payment-gateway-api`, stage `dev` |
| SNS Topic | `payment-gateway-alerts` |

## 5. Báo cáo tuần

- Mỗi công việc có link tới **file cụ thể** (`blob/main/...`) hoặc **commit cụ thể** (`commit/<sha>`), không chỉ link repo.
- Ghi đúng phần chưa làm được.
- Khai báo AI cho từng người: công cụ, model, prompt, nội dung AI tạo, phần tự sửa, commit lưu sản phẩm.
- Trước khi nộp: bấm thử toàn bộ link trong báo cáo.
