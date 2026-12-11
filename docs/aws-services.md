# Kiến trúc AWS và dịch vụ sử dụng

Sơ đồ kiến trúc: [architecture.png](architecture.png) (file gốc draw.io: [architecture.drawio](architecture.drawio)).

## 1. Luồng tổng quát

```
Client (script Python / curl)
   │  HTTPS + JWT + Idempotency-Key
   ▼
API Gateway (REST API) ──► Lambda Authorizer (pg-authorizer) ──► Secrets Manager (jwt-secret)
   │ Allow + context.walletId
   ▼
Lambda pg-transfer / pg-get-wallet ──► DynamoDB (Wallets, Transactions, Idempotency)
   │
   ▼
CloudWatch Logs/Metrics ──► CloudWatch Alarm ──► SNS ──► Email nhóm
```

## 2. Dịch vụ và vai trò

| Dịch vụ | Vai trò trong hệ thống | Lý do chọn |
|---|---|---|
| Amazon API Gateway (REST) | Cửa vào duy nhất, gắn Lambda Authorizer cho mọi route | REST API hỗ trợ Lambda Authorizer có cache và truyền `context` sang Lambda nghiệp vụ; đề yêu cầu Lambda Authorizer nên không dùng JWT authorizer dựng sẵn của HTTP API |
| AWS Lambda (Python 3.12) | `pg-authorizer`, `pg-transfer`, `pg-get-wallet` | Serverless, trả tiền theo lần gọi; đề bắt dùng PyJWT nên chọn Python |
| Lambda Layer | `pg-pyjwt` chứa thư viện PyJWT | Runtime Lambda không có sẵn PyJWT |
| Amazon DynamoDB | Lưu ví, lịch sử giao dịch, idempotency key | `TransactWriteItems` cho tính nguyên tử trên nhiều item; TTL tự dọn key cũ |
| AWS Secrets Manager | Lưu khóa ký JWT | Không đưa khóa vào code hay biến môi trường |
| Amazon CloudWatch | Logs, metrics, alarm | Theo dõi lỗi Lambda, `TransactionCanceledException`, 5xx của API Gateway |
| Amazon SNS | Gửi email khi alarm chuyển trạng thái | Yêu cầu nâng cao số 1 |
| AWS SAM / CloudFormation | Template có tham số cho toàn bộ stack (tuần 3) | Yêu cầu nâng cao số 4 |
| AWS CodeBuild / CodePipeline | Tự deploy và chạy test khi đổi code (tuần 3) | Yêu cầu nâng cao số 4 |
| Amazon S3 | Chứa artifact SAM và file zip của layer | Bắt buộc khi deploy SAM |

**Không dùng:** Amazon Cognito (đề cấm), VPC/EC2. Lambda không cần đặt trong VPC vì không truy cập tài nguyên private; DynamoDB, Secrets Manager gọi qua endpoint của AWS bằng quyền `LabRole`. Đặt Lambda trong VPC sẽ phải thêm NAT Gateway hoặc VPC endpoint, tốn phí mà không có lợi cho đề tài này.

## 3. Ràng buộc Learner Lab

| Ràng buộc | Cách nhóm xử lý |
|---|---|
| Chỉ `us-east-1` / `us-west-2` | Dùng `us-east-1` |
| Không tạo IAM user/role | Mọi Lambda, CodeBuild dùng `LabRole` có sẵn |
| Tag tài nguyên | `Project=payment-gateway`, `Owner=<MSSV>`, `Week=<tuần>` |
| Ngân sách giới hạn | Bảng DynamoDB chế độ On-demand; xóa tài nguyên thử nghiệm sau mỗi buổi; tổng hợp chi phí cuối đợt |
| Hai thành viên hai account | Account Learner Lab của Đạt là môi trường chính để demo và chụp minh chứng tích hợp; account của Duy dùng thử phần việc riêng. Từ tuần 3 cả hai deploy cùng template SAM |

## 4. Rủi ro cần kiểm tra trong tuần 1

| Rủi ro | Cách kiểm tra | Kết quả |
|---|---|---|
| CodeBuild/CodePipeline chạy được với `LabRole` | Tạo project CodeBuild thử, chọn service role `LabRole`, chạy buildspec in phiên bản Python | Chưa kiểm tra |
| PyJWT dùng được trong Lambda qua layer | Build layer trên Windows, tạo Lambda thử `import jwt` và in `jwt.__version__` | Chưa kiểm tra |
