# Khóa ký JWT trong AWS Secrets Manager

Khóa dùng để ký và kiểm tra JWT (HS256). **Không** lưu giá trị khóa trong repo, ảnh minh chứng hay tin nhắn công khai.

| Mục | Giá trị |
|---|---|
| Tên secret | `payment-gateway/jwt-secret` |
| Loại | Other type of secret → **Plaintext** (chỉ một chuỗi, không phải JSON) |
| Account / Region | Account chính `771378210330`, `us-east-1` |
| Mã hóa | `aws/secretsmanager` (khóa KMS mặc định) |
| Rotation | Không bật (khóa dùng cho môi trường thử nghiệm) |
| Tag | `Project=payment-gateway`, `Owner=24110192`, `Week=2` |

## Cách tạo giá trị khóa

Sinh chuỗi ngẫu nhiên 64 ký tự trên máy (không dùng chuỗi tự nghĩ ra):

```powershell
py -c "import secrets; print(secrets.token_urlsafe(48))"
```

Dán chuỗi này vào ô Plaintext khi tạo secret trên Console. Không dùng AWS CLI để tạo vì giá trị sẽ nằm trong lịch sử lệnh.

## Ai dùng khóa

| Thành phần | Cách lấy khóa |
|---|---|
| `pg-authorizer` (Lambda) | `secretsmanager:GetSecretValue` với `SecretId` từ biến môi trường `SECRET_ID`, quyền qua `LabRole`. Khóa được giữ trong bộ nhớ của môi trường Lambda, không đọc lại mỗi request |
| `scripts/make_token.py`, `scripts/api_test.py` (chạy trên máy) | Biến môi trường `JWT_SECRET`, Đạt gửi riêng cho thành viên cần chạy test. Không có giá trị mặc định trong code |

## Khi khóa bị lộ

Tạo giá trị mới (Secrets Manager → Retrieve secret value → Edit), sau đó Lambda Authorizer sẽ đọc khóa mới khi môi trường Lambda khởi tạo lại (deploy lại hàm hoặc đổi cấu hình để ép khởi tạo lại). Token cũ ký bằng khóa cũ sẽ bị từ chối.
