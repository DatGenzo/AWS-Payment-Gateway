# BÁO CÁO CUỐI KỲ

## Simulated Payment Gateway with API Gateway, a Lambda Authorizer and DynamoDB Transactions

Đồ án môn Điện toán đám mây (Cloud Computing), đợt 2, HK1 2026–2027 · Nhóm Serverless · GVHD: Huỳnh Xuân Phụng

| MSSV | Họ và tên | Phụ trách chính |
|---|---|---|
| 24110192 | Đỗ Thành Đạt | Authorizer, JWT, Secrets Manager, Lambda chuyển tiền, SAM, CI/CD, ngưỡng Alarm, kịch bản và phân tích load test, video, dọn tài nguyên |
| 24110177 | Bùi Đức Duy | DynamoDB và dữ liệu mẫu, API xem số dư, script cấp JWT, bộ test API, SNS/Alarm, sơ đồ, chạy load test, chi phí, tổng hợp kiểm thử |

| Mục | Giá trị |
|---|---|
| Repository | [DatGenzo/AWS-Payment-Gateway](https://github.com/DatGenzo/AWS-Payment-Gateway) |
| Video demo | [Google Drive](https://drive.google.com/file/d/1XFgxFSqVrtzUHkcVmr58TdLeAzWaHRQZ/view?usp=sharing) |
| Môi trường | AWS Academy Learner Lab, account `771378210330`, `us-east-1`, chỉ dùng `LabRole` |
| Stack đang chạy | `payment-gateway-ci`, ApiUrl `https://raokbh67l7.execute-api.us-east-1.amazonaws.com/ci` |

## 1. Bài toán và phạm vi

Nhóm xây dựng một API chuyển tiền giữa các ví giả lập với ba bảo đảm:

1. **Nhất quán:** trừ ví gửi, cộng ví nhận và ghi lịch sử cùng thành công hoặc cùng không xảy ra (DynamoDB `TransactWriteItems`).
2. **Không xử lý trùng:** cùng một `Idempotency-Key` chỉ tạo một giao dịch.
3. **Xác thực:** mọi request phải có JWT hợp lệ, kiểm tra bằng Lambda Authorizer dùng PyJWT; khóa ký lưu trong Secrets Manager; không dùng Cognito.

Ngoài phần cơ bản, nhóm làm đủ 4 yêu cầu nâng cao (mục 4).

## 2. Kiến trúc

![Sơ đồ kiến trúc](architecture.png)

File gốc: [architecture.drawio](architecture.drawio).

| Dịch vụ | Vai trò |
|---|---|
| API Gateway (REST) | Cửa vào duy nhất; gắn Lambda Authorizer loại TOKEN cho mọi route |
| Lambda `pg-authorizer-ci` | Kiểm tra JWT (HS256, `exp`, `iss`, `aud`), trả policy kèm `walletId` từ `sub` |
| Lambda `pg-transfer-ci` | `POST /transfers`: kiểm tra đầu vào và chủ ví, gọi `TransactWriteItems` 4 thao tác, đổi lý do hủy thành mã HTTP |
| Lambda `pg-get-wallet-ci` | `GET /wallets/{id}`: chỉ chủ ví được xem |
| Lambda layer `pg-pyjwt-ci` | PyJWT 2.15.0 (runtime Lambda không có sẵn) |
| DynamoDB (On-demand) | `Wallets-ci`, `Transactions-ci`, `Idempotency-ci` (TTL `expiresAt`) |
| Secrets Manager | Khóa ký JWT, do CloudFormation tự sinh 48 ký tự |
| CloudWatch + SNS | Log, metric filter, 3 Alarm, email tới 2 thành viên qua topic `payment-gateway-alerts` |

Lý do chọn từng dịch vụ: [aws-services.md](aws-services.md). Các quyết định thiết kế D-01 đến D-20: [design-decisions.md](design-decisions.md).

## 3. Thiết kế chính

### 3.1. API

| Endpoint | Đầu vào | Kết quả |
|---|---|---|
| `POST /transfers` | `Authorization: Bearer <JWT>`, `Idempotency-Key`, body `{"from","to","amount"}` | `201` + `txId`; `400` sai đầu vào; `403` ví nguồn không phải của người gọi; `404` ví nhận không tồn tại; `409 DUPLICATE_REQUEST` kèm `txId` cũ; `409 CONFLICT` khi xung đột đồng thời; `422` không đủ số dư |
| `GET /wallets/{id}` | `Authorization: Bearer <JWT>` | `200 {"walletId","balance"}`; `403` xem ví người khác; `404` |

Chi tiết: [api-design.md](api-design.md). Cấu trúc bảng: [database-design.md](database-design.md).

### 3.2. Một giao dịch, bốn thao tác

Hàm `build_transact_items` trong [backend/transfer/lambda_function.py](../backend/transfer/lambda_function.py) gửi một `TransactWriteItems` gồm:

| # | Thao tác | Điều kiện |
|---|---|---|
| 0 | Trừ `balance` ví nguồn | `balance >= :amount` |
| 1 | Cộng `balance` ví đích | ví đích tồn tại |
| 2 | Ghi bản ghi vào `Transactions` | — |
| 3 | Ghi `Idempotency-Key` (hạn 24 giờ) | key chưa tồn tại, hoặc đã quá hạn nhưng TTL chưa kịp xóa |

Nếu một điều kiện sai, DynamoDB hủy cả bốn thao tác. Hàm `map_cancellation` đọc `CancellationReasons` theo vị trí: thao tác 3 sai → `409 DUPLICATE_REQUEST`; thao tác 0 sai → `422`; thao tác 1 sai → `404`; có `TransactionConflict` → `409 CONFLICT`. Nhờ vậy double-spend và request trùng đều do DynamoDB chặn bằng điều kiện, nhóm không tự viết cơ chế khóa.

## 4. Bốn yêu cầu nâng cao

### 4.1. Giám sát và cảnh báo

Ba Alarm gửi email qua SNS. Lý do từng ngưỡng dựa trên cách code ghi lỗi: [monitoring.md](monitoring.md).

| Alarm | Metric | Ngưỡng | Lý do ngắn |
|---|---|---|---|
| `pg-lambda-errors-ci` | `Errors` của transfer + get-wallet (metric math) | ≥ 1 trong 60 giây | Lỗi nghiệp vụ đã trả thành mã HTTP, nên lúc bình thường `Errors` luôn bằng 0; một lần lỗi đã là hàm chết |
| `pg-api-5xx-ci` | API Gateway `5XXError` | ≥ 3 trong 5 phút | Bỏ qua lỗi thoáng qua; sự cố thật làm mọi request đều 5xx |
| `pg-transaction-canceled-ci` | Metric filter `Transaction canceled` | ≥ 10 trong 5 phút | Chuyển quá số dư hay bấm gửi lại là bình thường, chỉ báo khi tăng bất thường |

Kiểm chứng: email khi đặt trạng thái ALARM thủ công (23/12), 12 lệnh 422 thật kích alarm (24/12), và trong load test alarm chuyển ALARM lúc 22:56:37, về OK lúc 23:08:37 ngày 28/12 ([metrics-week4.md](../tests/load/metrics-week4.md) mục 6).

### 4.2. Bảo mật và tính đúng

| Yêu cầu | Cách làm | Bằng chứng |
|---|---|---|
| Kiểm tra `exp`, `iss`, `aud` | `jwt.decode` cố định `algorithms=["HS256"]` (chặn `alg: none`), bắt buộc đủ `exp`, `iat`, `sub`, `iss`, `aud` | Smoke test: token hết hạn, sai audience, thiếu token đều 401 ([smoke-week4.txt](../tests/smoke/smoke-week4.txt)) |
| Chỉ chủ ví thao tác | Lambda so `from` (hoặc `{id}`) với `walletId` từ token | Xem ví người khác → 403 `FORBIDDEN_WALLET` |
| Idempotency có TTL | Bảng `Idempotency`, `expiresAt` = 24 giờ, code tự kiểm tra hạn vì TTL xóa trễ | Gửi lại cùng key → 409 kèm đúng `txId` cũ; load test 50/50 lệnh trùng khớp |
| Chặn double-spend | Điều kiện `balance >= :amount` trong cùng transaction | Double-spend 5/5 vòng, mỗi vòng đúng 1/4 lệnh thành công ([double-spend-week2.md](../tests/api/double-spend-week2.md)); load test 10/10 đợt xung đột không trừ đúp |
| Không lộ khóa | Khóa chỉ nằm trong Secrets Manager; script đọc khi chạy; `.gitignore` chặn file khóa và token | [secrets.md](secrets.md) |

### 4.3. Load test

Kịch bản: [load-test-plan.md](load-test-plan.md). Script: [scripts/load_test.py](../scripts/load_test.py) (16 unit test). Chạy ngày 28/12 từ 22:53:21 đến 23:03:19 trên stack `ci`, client ở máy Duy.

| Loại | Số lệnh | Kết quả | p50 / p95 phía client (ms) |
|---|---:|---|---|
| Hợp lệ | 200 | 200 × 201 | 812 / 844 |
| Gửi trùng | 50 | 50 × 409 đúng `txId` gốc | 797 / 844 |
| Xung đột (10 đợt × 5 lệnh đồng thời) | 50 | 20 × 201, 29 × 422, 1 × 409 CONFLICT | 813 / 6.250 |
| Bùng (20 lệnh cùng lúc) | 20 | 19 × 201, 1 × 409 CONFLICT | 1.797 / 2.250 |
| **Tổng** | **320** | **239 thành công, 81 bị từ chối đúng quy tắc** | **812 / 1.813** |

Kết luận chính ([load-test-analysis.md](load-test-analysis.md)):

- **Nhất quán:** tổng số dư 30 ví giữ nguyên 30.000.000, không ví âm. 81 lệnh bị từ chối khớp ở 4 nguồn: client, API Gateway `4XXError`, metric filter và log Lambda ([logs-canceled-week4.txt](../tests/load/logs-canceled-week4.txt)).
- **Throughput:** đỉnh 9 Lambda chạy đồng thời lúc đợt bùng, 0 throttle, 0 lỗi 5xx. Mỗi request dùng 2 lần gọi Lambda nối tiếp, nên giới hạn 10 của Learner Lab không bị chạm ở tải này.
- **Độ trễ:** API Gateway đo p50 82 ms, client đo 812 ms, nên phần lớn là mạng từ Việt Nam sang `us-east-1`. 8 request trên 5 giây đều rơi vào lúc Lambda phải khởi động lạnh.
- **Khởi động lạnh:** request đầu sau một thời gian không có tải mất 13.694 ms (28/12) và 14.046 ms (31/12) ([ci-smoke-after-cleanup.txt](../tests/cleanup/ci-smoke-after-cleanup.txt)).

### 4.4. Hạ tầng dạng mã và CI/CD

**Template SAM:** [infra/template.yaml](../infra/template.yaml) tạo đủ 14 tài nguyên của một stage, gồm 3 bảng, secret, layer, 3 Lambda, API và quyền liên quan. Tham số: `Stage`, `LabRoleArn`, `JwtIssuer`, `JwtAudience`, `AuthorizerCacheTtl`. Mọi Lambda dùng `LabRole`, không tạo IAM role mới.

**CI/CD thay thế (D-19):** CodeBuild và CodePipeline không dùng được với `LabRole` ([risk-check-week1.md](risk-check-week1.md)). Nhóm dùng:

| Thành phần | Hoạt động |
|---|---|
| [scripts/deploy.ps1](../scripts/deploy.ps1) | Deploy một lệnh, 8 bước: kiểm tra công cụ và account → unit test → build layer → `sam validate` → `sam deploy` → đọc output stack → reset ví + smoke test → reset ví. Bước nào lỗi thì dừng, test không qua thì không deploy |
| [.github/workflows/deploy.yml](../.github/workflows/deploy.yml) | Mỗi lần push: chạy unit test. Job deploy chạy thủ công (`workflow_dispatch`) vì credentials Learner Lab chỉ sống khoảng 4 giờ, phải cập nhật GitHub Secrets mỗi buổi |

Lý do và giới hạn: [cicd-proposal.md](cicd-proposal.md).

## 5. Kiểm thử

Tổng hợp đầy đủ các lượt kiểm thử, kèm commit: [test-summary.md](test-summary.md) (Duy).

| Nhóm kiểm thử | Kết quả |
|---|---|
| Unit test (`tests/unit`) | 91 test đạt sau tuần 4 |
| Bộ 20 ca API ([test-cases.md](../tests/api/test-cases.md)) | 20/20 trên `dev` (17/12) và 2 lượt 20/20 trên `ci` (22/12, 23/12) |
| Smoke 7 ca | Đạt ở mọi lượt; lượt sau khi dọn `dev` vẫn 7/7 |
| Double-spend | 5/5 vòng |
| Load test | 320 lệnh, T1–T5 đạt, T6 có số liệu (mục 4.3) |

## 6. Chi phí

Chi tiết theo dịch vụ: [cost-report.md](cost-report.md) (Duy).

| Mục | Giá trị |
|---|---|
| Ngân sách Learner Lab đã dùng (account chính, 29/12 14:57) | 0,40 / 50 USD |
| Ba khoản đo được của phiên load test (API Gateway, lượt gọi Lambda, ghi DynamoDB) | 0,003082 USD theo giá công khai |
| Dự toán 1 triệu lệnh chuyển/tháng | khoảng 11,01 USD, lớn nhất là DynamoDB |

Một phát hiện liên quan chi phí: transaction bị hủy vẫn tiêu capacity như transaction thành công. Mỗi lệnh chuyển tốn 8 WCU, nên 81 lệnh bị từ chối chiếm khoảng 25% số WCU của phiên tải ([load-test-analysis.md](load-test-analysis.md) mục 7).

## 7. Dọn tài nguyên

Ngày 31/12 nhóm xóa toàn bộ bản dựng tay stage `dev`: API `x49qykfzz6`, 4 Lambda (gồm `pg-layer-test` của tuần 1), 3 bảng, secret `payment-gateway/jwt-secret` (chờ xóa hẳn sau 7 ngày), layer `pg-pyjwt` và 4 log group. Kiểm kê trước và sau: [dev-before.txt](../tests/cleanup/dev-before.txt), [dev-after.txt](../tests/cleanup/dev-after.txt). Smoke test trên `ci` sau khi dọn vẫn 7/7.

Stack `payment-gateway-ci` được giữ đến sau buổi hội đồng 12/01/2027 để demo lại nếu cần. Khi không có request, stack gần như không tốn tiền nhờ DynamoDB On-demand và Lambda tính theo lượt gọi; secret tốn khoảng 0,40 USD/tháng. Sau 12/01 nhóm xóa bằng `sam delete`.

## 8. Hạn chế, điểm yếu và đề xuất

Các điểm dưới đây chưa sửa trong đồ án, để giữ hệ thống đúng như lúc đo.

| # | Điểm yếu | Bằng chứng | Đề xuất |
|---|---|---|---|
| 1 | Authorizer không cho lệch giờ: PyJWT 2.15 từ chối token có `iat` ở tương lai, `leeway` mặc định bằng 0 | Ngày 30/12, khi tập video, máy Đạt có đồng hồ chạy nhanh làm `double_spend_test.py` bị 401 dù khóa đúng; đồng bộ lại đồng hồ Windows thì hết lỗi | Thêm `leeway` khoảng 30 giây vào `jwt.decode` |
| 2 | `pg-get-wallet` chậm hơn `pg-transfer` | Duration p50 293 ms so với 36 ms; `get_item()` tạo `boto3.resource` ở mỗi lần gọi | Tạo client một lần ở cấp module |
| 3 | Lệnh 409 CONFLICT bắt client tự gửi lại | 2 lệnh trong load test | Tự thử lại 1–2 lần trong Lambda khi chỉ có `TransactionConflict` |
| 4 | Khởi động lạnh hơn 13 giây | Mục 4.3 | Provisioned concurrency hoặc giảm thư viện nạp lúc khởi động |
| 5 | Alarm `TransactionCanceled` kêu cả với lỗi nghiệp vụ bình thường | Kêu trong load test | Tách metric filter riêng cho `TransactionConflict` |
| 6 | CI/CD chưa deploy tự động hoàn toàn | Credentials Learner Lab hết hạn sau khoảng 4 giờ | Ở account thường: GitHub OIDC + IAM role, bật deploy tự động khi push |

Hạn chế của phép đo: chỉ một lượt load test 10 phút, một máy client ở Việt Nam, tải nền khoảng 0,4 request/giây; chưa đo so sánh cache authorizer 0 và 300 giây như dự định ở tuần 2 (lý do giữ cache 0 giây: D-20).

## 9. Đính chính

- **Báo cáo tuần 3, mục 8.10** ghi model của Duy cho D8 là GPT-6.2. Đúng là **GPT-6**, khớp với khai báo trên UTEx (Duy đối chiếu ngày 27/12).
- [load-test-plan.md](load-test-plan.md) và [integration-test-week2.md](integration-test-week2.md) ghi "mỗi request chiếm 2 Lambda cùng lúc". Chính xác hơn là 2 lần gọi **nối tiếp**, mỗi request chỉ giữ 1 Lambda tại một thời điểm ([load-test-analysis.md](load-test-analysis.md) mục 4).
- Template và kế hoạch load test có nhắc quyết định D-20 nhưng [design-decisions.md](design-decisions.md) trước đây chỉ có đến D-18. Nhóm đã bổ sung D-19 (CI/CD thay thế) và D-20 (tắt cache authorizer), đều là quyết định đã áp dụng từ tuần 3.

## 10. Phân công và nhật ký

Nhật ký từng tuần, có giờ theo ngày và link minh chứng: [week1](../worklogs/week1.md) · [week2](../worklogs/week2.md) · [week3](../worklogs/week3.md) · [week4](../worklogs/week4.md).

## 11. Sử dụng AI

| Thành viên | Công cụ | Model | Dùng cho |
|---|---|---|---|
| Đỗ Thành Đạt | Claude (claude.ai) | Claude Opus 5.5 | Lập kế hoạch tuần, gợi ý và review code, viết script kiểm thử, soạn tài liệu và báo cáo |
| Bùi Đức Duy | ChatGPT (Codex) | GPT-6 | Script seed và test, tra giá và tính chi phí, tổng hợp kiểm thử, rà minh chứng |

Mọi nội dung AI tạo đều được thành viên đọc lại, đối chiếu với code và số liệu thật, chạy kiểm thử rồi mới commit. Khai báo chi tiết từng việc nằm trong báo cáo tuần trên UTEx.
