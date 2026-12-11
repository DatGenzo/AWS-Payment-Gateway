# NHẬT KÝ CÔNG VIỆC TUẦN 1 (WORKLOG)

Đồ án Điện toán đám mây — Simulated Payment Gateway · Nhóm Serverless · `us-east-1` · 04/12 – 11/12/2026

| MSSV | Họ và tên | Vai trò |
|---|---|---|
| 24110192 | Đỗ Thành Đạt | Xác thực, chuyển tiền, IaC/CI-CD, trưởng nhóm |
| 24110177 | Bùi Đức Duy | DynamoDB, kiểm thử, sơ đồ |

## 1. ĐỖ THÀNH ĐẠT (24110192)

| STT | Công việc | Thời lượng | Nội dung đã thực hiện | Kết quả / sản phẩm | Trạng thái |
|:---:|---|---:|---|---|:---:|
| 1 | Đọc đề, kickoff, chốt phạm vi | 1 giờ | Tách yêu cầu bắt buộc/nâng cao, chốt API, 3 bảng, cách chuyển tiền | Thiết kế ban đầu | Xong |
| 2 | Chốt quyết định, dựng repo, tài liệu thiết kế | 1 giờ | REST API, JWT, kiểm tra chủ ví, mã lỗi, TTL; tạo repo, quy ước | [README](../README.md), [conventions](../docs/conventions.md), [api-design](../docs/api-design.md), [aws-services](../docs/aws-services.md), [design-decisions](../docs/design-decisions.md) | Xong |
| 3 | Build layer PyJWT | 0,2 giờ | Script build layer, sửa lỗi máy không có `python` | [build_layer.ps1](../layers/pyjwt/build_layer.ps1) | Xong |
| 4 | Layer + Lambda kiểm thử PyJWT | 0,6 giờ | Tạo layer `pg-pyjwt`, Lambda `pg-layer-test` (LabRole), chạy test | [pyjwt_layer_test.py](../tests/smoke/pyjwt_layer_test.py), ảnh 01–05 | Xong |
| 5 | Kiểm tra CodeBuild/CodePipeline với LabRole | 0,3 giờ | Console + CloudShell, kiểm tra trust policy LabRole | Ảnh 06–08 — CodeBuild/CodePipeline không dùng được | Xong |
| 6 | Tổng hợp kết quả rủi ro | 0,1 giờ | Ghi kết quả từng bước, commit ảnh | [risk-check-week1.md](../docs/risk-check-week1.md) | Xong |
| | **Tổng** | **3,2 giờ** | | **6/6 nhiệm vụ** | |

## 2. BÙI ĐỨC DUY (24110177)

| STT | Công việc | Thời lượng | Nội dung đã thực hiện | Kết quả / sản phẩm | Trạng thái |
|:---:|---|---:|---|---|:---:|
| 1 | Đọc tài liệu thiết kế | 0,5 giờ | Đọc README và các file `docs/`, trao đổi với Đạt về kiến trúc và phân công | — | Xong |
| 2 | Thiết kế CSDL | 1 giờ | 3 bảng, khóa, TTL, dữ liệu mẫu | [database-design.md](../docs/database-design.md) | Xong |
| 3 | Sơ đồ kiến trúc | 1 giờ | Vẽ draw.io, sửa nhãn chồng, xuất PNG | [architecture.png](../docs/architecture.png), [architecture.drawio](../docs/architecture.drawio) | Xong |
| 4 | Tạo 3 bảng DynamoDB có tag, TTL, seed | 0,5 giờ | On-demand, tag Project/Owner/Week, TTL `expiresAt`, 3 ví mẫu, chụp lại ảnh có đồng hồ | Ảnh `minhchung/tuan1/duy/01–07` | Xong |
| | **Tổng** | **3 giờ** | | **4/4 nhiệm vụ** | |

## 3. KHÓ KHĂN VÀ XỬ LÝ

| Khó khăn | Cách xử lý |
|---|---|
| Push bộ ảnh của Duy bị `rejected (fetch first)` | `git pull --rebase` rồi push lại |
| Console báo `Invalid value` ở tag `Project` | Nhập lại `payment-gateway`, kiểm tra 3 bảng |
| Push của Duy bị từ chối do repo khởi tạo bằng `git init` | Dời file trùng, `git rebase origin/main`, push; từ tuần 2 dùng `git clone` |
| Máy Đạt không có lệnh `python` | Script build dùng `py` nếu có |
| Learner Lab của Đạt khởi động lâu | Làm phần build trên máy trong lúc chờ |
| CodeBuild/CodePipeline không dùng được với LabRole | Ghi minh chứng, đề xuất phương án thay thế với thầy |

## 4. TỔNG HỢP

| Sinh viên | Nhiệm vụ | Giờ công tuần 1 |
|---|---:|---:|
| Đỗ Thành Đạt — 24110192 | 6 | 3,2 giờ |
| Bùi Đức Duy — 24110177 | 4 | 3 giờ |
| **Tổng nhóm** | **10** | **6,2 giờ** |
