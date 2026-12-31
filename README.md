# AWS Payment Gateway (mô phỏng)

Đồ án nhóm môn Điện toán đám mây (Cloud Computing), đợt 2, HK1 2026–2027.
Giảng viên hướng dẫn: Huỳnh Xuân Phụng. Nhóm đề tài: Serverless.

**Đề tài:** Simulated Payment Gateway with API Gateway, a Lambda Authorizer and DynamoDB Transactions.

API chuyển tiền giữa các ví điện tử giả lập. Request phải có JWT hợp lệ (Lambda Authorizer kiểm tra bằng PyJWT, khóa bí mật lưu trong Secrets Manager). Lệnh chuyển tiền dùng DynamoDB `TransactWriteItems` để trừ ví gửi, cộng ví nhận, ghi giao dịch và ghi idempotency key trong cùng một giao dịch, nên không có trường hợp trừ tiền mà không cộng, không xử lý trùng một request và không để hai lệnh đồng thời tiêu quá số dư.

## Thành viên

| MSSV     | Họ và tên    | Phụ trách chính                                                                     |
| -------- | ------------ | ----------------------------------------------------------------------------------- |
| 24110192 | Đỗ Thành Đạt | Lambda Authorizer, JWT, Secrets Manager, Lambda chuyển tiền, SAM, CI/CD             |
| 24110177 | Bùi Đức Duy  | DynamoDB, API xem số dư, script cấp JWT test, kiểm thử, load test, SNS/Alarm, sơ đồ |

## Môi trường

- AWS Academy Learner Lab, Region `us-east-1`, chỉ dùng `LabRole`.
- Tag mọi tài nguyên: `Project=payment-gateway`, `Owner=<MSSV người tạo>`, `Week=<tuần tạo>`.
- Python 3.12, PyJWT (Lambda layer), boto3.

## Cấu trúc thư mục

```
AWS-Payment-Gateway/
├── README.md
├── backend/          # mã nguồn Lambda (authorizer, transfer, get_wallet)
├── layers/           # hướng dẫn build layer PyJWT
├── scripts/          # script cấp JWT test, seed dữ liệu, load test
├── tests/            # kiểm thử tự động
├── infra/            # template SAM (từ tuần 3)
├── docs/             # tài liệu thiết kế, kiểm thử
├── worklogs/         # nhật ký công việc từng tuần
└── minhchung/        # ảnh minh chứng theo tuần
    └── tuanN/
        ├── dat/          # phần việc của Đạt
        ├── duy/          # phần việc của Duy
        └── integration/  # kiểm thử tích hợp
```

## Tài liệu

- [Kiến trúc AWS và dịch vụ sử dụng](docs/aws-services.md)
- [Thiết kế API](docs/api-design.md)
- [Thiết kế cơ sở dữ liệu](docs/database-design.md)
- [Quyết định thiết kế](docs/design-decisions.md)
- [Quy ước làm việc của nhóm](docs/conventions.md)

## Tiến độ

| Tuần | Nội dung                                                                          | Trạng thái |
| ---- | --------------------------------------------------------------------------------- | ---------- |
| 1    | Tìm hiểu dịch vụ, thiết kế kiến trúc, API, CSDL, kiểm tra rủi ro LabRole và PyJWT | Xong       |
| 2    | Authorizer, API chuyển tiền, API xem số dư, kiểm thử từng phần                    | Xong       |
| 3    | CloudWatch Alarm + SNS, SAM template, CI/CD thay thế                              | Xong       |
| 4    | Load test, chi phí, dọn tài nguyên, báo cáo, video demo                           | Xong       |

Báo cáo cuối: [docs/final-report.md](docs/final-report.md).
