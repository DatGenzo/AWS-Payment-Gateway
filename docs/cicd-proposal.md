# Đề xuất CI/CD thay thế cho yêu cầu nâng cao số 4

Người viết: Đỗ Thành Đạt (24110192) · Cập nhật: 17/12/2026 · Trạng thái: **chờ thầy cho ý kiến**

## 1. Vấn đề

Yêu cầu nâng cao số 4 của đề: gom toàn bộ hệ thống vào một template SAM/CloudFormation có tham số, và dùng **CodePipeline hoặc CodeBuild** để tự deploy và chạy test mỗi khi đổi code, trong quyền `LabRole`.

Tuần 1 nhóm đã thử trên Learner Lab và ghi lại trong [risk-check-week1.md](risk-check-week1.md):

| Kiểm tra | Kết quả | Minh chứng |
|---|---|---|
| Mở form tạo project CodeBuild | Bị chặn: tài khoản `voclabs` không có quyền `codebuild:*` | `minhchung/tuan1/dat/06`, `07` |
| `aws codepipeline list-pipelines` | Chạy được, nhưng chỉ là quyền đọc | `07` |
| Trust policy của `LabRole` | Không có `codebuild.amazonaws.com` và `codepipeline.amazonaws.com`; Learner Lab không cho tạo role mới, nên không có role nào để pipeline chạy | `08` |
| Kết nối GitHub (`codestar-connections`, `codeconnections`) | Bị chặn | `08` |
| CloudFormation dùng `LabRole` | **Được**: `LabRole` tin cậy `cloudformation.amazonaws.com` | `08` |

Kết luận: phần **template SAM có tham số làm được**. Phần **pipeline chạy trên CodePipeline/CodeBuild thì không**, nên nhóm cần một cách khác để vẫn có "tự deploy và tự chạy test mỗi khi đổi code".

## 2. Các phương án đã cân nhắc

| | Phương án | Cách chạy | Ưu | Nhược |
|---|---|---|---|---|
| **P1** | **GitHub Actions + SAM CLI** | Mỗi lần push lên `main`: chạy unit test → `sam build` → `sam deploy` (CloudFormation dùng `LabRole`) → chạy test API trên stage vừa deploy | Đúng tinh thần đề: tự động, chạy mỗi lần đổi code, có log công khai trên GitHub để kiểm tra | Không phải dịch vụ của AWS. Credentials của Learner Lab chỉ sống theo phiên (khoảng 4 giờ) nên phải cập nhật GitHub Secrets mỗi buổi |
| P2 | Script deploy chạy trên máy (`deploy.ps1`) | Chạy tay một lệnh: test → build → deploy → test API | Đơn giản, không cần lưu credentials ở đâu khác | Không tự chạy khi đổi code, không phải CI/CD đúng nghĩa |
| P3 | Tự dựng "pipeline" bằng S3 + Lambda | Upload code lên S3 → Lambda gọi CloudFormation và chạy test | Nằm hoàn toàn trong AWS | Tự chế, nhiều phần tự viết, khó kiểm thử và khó giải thích; Lambda không có sẵn SAM CLI để build |
| — | CodeDeploy | — | `LabRole` có tin cậy CodeDeploy | CodeDeploy chỉ triển khai, không build và không chạy test, nên không thay được CodeBuild |
| — | GitHub Actions dùng OIDC (không lưu key) | — | Cách làm chuẩn ngoài thực tế | Phải tạo IAM OIDC provider và IAM role, Learner Lab không cho |

## 3. Phương án nhóm đề xuất: P1

Nhóm chọn P1 vì đây là cách duy nhất vừa chạy tự động mỗi lần đổi code, vừa deploy thật lên AWS bằng `LabRole`, vừa chạy được bộ test mà nhóm đã viết ở tuần 2. Phần khác với đề chỉ là nơi chạy pipeline (GitHub Actions thay cho CodeBuild); template SAM, CloudFormation và quyền `LabRole` vẫn đúng như yêu cầu.

### 3.1. Luồng pipeline

```
push lên main  (hoặc bấm Run workflow)
  │
  ├─ 1. Unit test        pytest tests/unit          (không cần AWS)
  ├─ 2. Build            sam build
  ├─ 3. Deploy           sam deploy --role-arn <LabRole>  → stack CloudFormation
  ├─ 4. Test API         smoke_api.py + api_test.py trên Invoke URL vừa deploy
  └─ 5. Reset dữ liệu    seed_wallets.py --reset
```

Bước nào lỗi thì dừng, các bước sau không chạy. Ví dụ unit test fail thì không deploy.

### 3.2. Những gì lưu trong GitHub Secrets

| Secret | Lấy ở đâu | Ghi chú |
|---|---|---|
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN` | Learner Lab → **AWS Details** → AWS CLI | Hết hạn theo phiên lab. Mỗi buổi demo/test, Đạt cập nhật lại 3 giá trị này |
| `JWT_SECRET` | Secrets Manager `payment-gateway/jwt-secret` | Dùng cho bước test API |

Repo để public nhưng GitHub Secrets được mã hóa, không hiện trong log, và không được cấp cho pull request từ fork. Credentials của Learner Lab là tạm thời và chỉ có quyền của tài khoản lab, nên nếu lộ thì phạm vi ảnh hưởng nhỏ và tự hết hạn.

### 3.3. Template SAM (tuần 3)

Một file `infra/template.yaml` gồm: 3 bảng DynamoDB, secret, 3 Lambda, layer PyJWT, REST API có Lambda authorizer. Tham số dự kiến:

| Tham số | Ví dụ | Dùng để |
|---|---|---|
| `Stage` | `dev` | Tên stage và hậu tố tên tài nguyên |
| `LabRoleArn` | `arn:aws:iam::771378210330:role/LabRole` | Role cho mọi Lambda (không tạo role mới) |
| `JwtIssuer`, `JwtAudience` | `payment-gateway-test-issuer`, `payment-gateway-api` | Biến môi trường của authorizer |
| `AuthorizerCacheTtl` | `0` | Tuần 4 đổi thành 300 để so sánh khi load test |

Tài nguyên đang dựng tay trên Console (tuần 2) trùng tên với tài nguyên template sẽ tạo, ví dụ bảng `Wallets`. Vì vậy stack dùng tên có hậu tố stage (`Wallets-ci`…) và chạy song song với bản Console. Khi stack chạy đúng, nhóm xóa bản Console.

### 3.4. Giới hạn nhóm chấp nhận

- Pipeline chỉ chạy khi phiên Learner Lab đang bật **và** credentials trong GitHub Secrets còn hạn. Lỗi 500 ngày 17/12 ([integration-test-week2.md](integration-test-week2.md)) cho thấy khi lab tắt thì API cũng không gọi được Lambda.
- Vì vậy pipeline chạy tự động khi push trong buổi làm việc. Lúc chấm và demo, nhóm bật lab, cập nhật Secrets, rồi bấm **Run workflow** để thầy xem một lần chạy trọn vẹn.

## 4. Việc tuần 3 nếu thầy đồng ý

| Việc | Người làm |
|---|---|
| Viết `infra/template.yaml` có tham số, deploy thử bằng `sam deploy` trên máy | Đạt |
| Viết `.github/workflows/deploy.yml` theo luồng 3.1, chạy thành công ít nhất một lần, chụp log | Đạt |
| Cho `api_test.py` nhận `API_URL` từ output của stack để chạy được trong pipeline | Duy |
| Ghi lại kết quả và thời gian chạy từng bước của pipeline | Duy |

Nếu thầy không đồng ý P1, nhóm làm P2 (script deploy một lệnh) và giữ template SAM như mục 3.3.
