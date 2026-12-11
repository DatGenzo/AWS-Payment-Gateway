# Kiểm tra rủi ro tuần 1

Người thực hiện: Đỗ Thành Đạt (24110192). Môi trường: Learner Lab của Đạt, account `771378210330`, Region `us-east-1`.

## 1. PyJWT dùng được trong Lambda qua layer — ĐẠT

| Bước                                                     | Kết quả                                                                                        | Minh chứng                                                |
| -------------------------------------------------------- | ---------------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| Build `pg-pyjwt.zip` bằng `layers/pyjwt/build_layer.ps1` | Cài PyJWT 2.15.0, tạo zip có thư mục `python/`                                                 | `minhchung/tuan1/dat/01-Layer-Build-Local.png`            |
| Tạo layer `pg-pyjwt` (Python 3.12, x86_64)               | Tạo thành công                                                                                 | `02-Layer-Created.png`                                    |
| Lambda thử `pg-layer-test` dùng `LabRole`, gắn layer     | Cấu hình đúng                                                                                  | `03-Lambda-Config-Layer.png`, `04-Lambda-Config-Role.png` |
| Chạy test                                                | `{"pyjwt_version": "2.15.0", "valid_token_sub": "W001", "expired_token_rejected": true}` — ĐẠT | `05-Lambda-Test-Result.png`                               |

## 2. CodeBuild với LabRole — KHÔNG ĐẠT

| Bước                                          | Kết quả                                                                          | Minh chứng                                                |
| --------------------------------------------- | -------------------------------------------------------------------------------- | --------------------------------------------------------- |
| Mở form tạo project CodeBuild trên Console    | Lỗi: tài khoản `voclabs` không có quyền `codebuild:ListCuratedEnvironmentImages` | `06-CodeBuild-Console-AccessDenied.png`                   |
| `aws codebuild list-projects` trên CloudShell | `AccessDeniedException`: không có quyền `codebuild:ListProjects`                 | `07-CloudShell-CodeBuild-Denied-CodePipeline-Allowed.png` |
| Trust policy của `LabRole`                    | Không có `codebuild.amazonaws.com`                                               | `08-CloudShell-LabRole-Trust-Connections.png`             |

## 3. CodePipeline với LabRole — KHÔNG ĐẠT

| Bước                              | Kết quả                                                                                                              | Minh chứng                                                |
| --------------------------------- | -------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| `aws codepipeline list-pipelines` | Chạy được, trả về danh sách rỗng (chỉ có quyền đọc)                                                                  | `07-CloudShell-CodeBuild-Denied-CodePipeline-Allowed.png` |
| Trust policy của `LabRole`        | Không có `codepipeline.amazonaws.com`. Learner Lab không cho tạo role mới nên pipeline không có service role để chạy | `08-CloudShell-LabRole-Trust-Connections.png`             |
| Kết nối GitHub làm source         | `codestar-connections` và `codeconnections` đều `AccessDeniedException`                                              | `08-CloudShell-LabRole-Trust-Connections.png`             |

## 4. Kết luận

- Layer PyJWT dùng được, tuần 2 làm Lambda Authorizer theo đúng thiết kế.
- Learner Lab không cho dùng CodeBuild và không cho CodePipeline chạy bằng `LabRole`. Yêu cầu nâng cao số 4 không làm được nguyên văn.
- `LabRole` vẫn tin cậy `cloudformation.amazonaws.com`, nên phần template SAM/CloudFormation có tham số vẫn làm được.
- Nhóm sẽ đề xuất phương án CI/CD thay thế và xin ý kiến thầy trước tuần 3.
