# NHẬT KÝ CÔNG VIỆC TUẦN 3 (WORKLOG)

Đồ án Điện toán đám mây — Simulated Payment Gateway · Nhóm Serverless · `us-east-1` · 19/12 – 25/12/2026

| MSSV     | Họ và tên    | Vai trò                                                                                   |
| -------- | ------------ | ----------------------------------------------------------------------------------------- |
| 24110192 | Đỗ Thành Đạt | Ngưỡng Alarm, template SAM, deploy stack `ci`, script deploy, GitHub Actions, trưởng nhóm |
| 24110177 | Bùi Đức Duy  | Script SNS/Alarm, kiểm thử theo stack, kích Alarm thật, sơ đồ kiến trúc                   |

Giờ ghi theo ngày, giờ Việt Nam (UTC+7). Cột "Kết thúc" của Đạt lấy theo giờ commit hoặc đồng hồ trên ảnh minh chứng.

## 1. ĐỖ THÀNH ĐẠT (24110192)

| Ngày  | Bắt đầu | Kết thúc |     Giờ | Công việc                                                                                    | Commit                                                                                                                                                                                                                            |
| ----- | ------- | -------- | ------: | -------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 21/12 | —       | —        |     1,5 | Đọc tài liệu CloudWatch Alarm, metric filter (0,5) và SAM/CloudFormation (1,0)               | —                                                                                                                                                                                                                                 |
| 21/12 | —       | 18:23    |     0,5 | C1 · Xem metric tuần 2, chốt 3 ngưỡng Alarm kèm lý do, viết `docs/monitoring.md`             | [2241558](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/2241558) · [5216d68](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/5216d68)                                                                             |
| 22/12 | —       | 18:42    |     3,0 | C3 · Cài AWS CLI/SAM CLI, template SAM có tham số, build layer, `sam validate --lint`        | [c0daa1a](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/c0daa1a) · [9380518](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/9380518)                                                                             |
| 22/12 | —       | 19:40    |     1,0 | C4 · `sam deploy` stack `payment-gateway-ci`, nạp ví, smoke 7/7, `api_test.py --stack` 20/20 | [0817aa0](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/0817aa0) · [1d2113c](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/1d2113c) · [98b6220](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/98b6220) |
| 22/12 | —       | 20:08    |     0,5 | C7 · Chạy `create_alarms.sh` của Duy trên account chính, xác nhận email, thử gửi thông báo   | [244eb65](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/244eb65)                                                                                                                                                         |
| 23/12 | —       | 05:49    |     0,5 | C5 · Script deploy một lệnh `scripts/deploy.ps1`, chứng minh test fail thì không deploy      | [7b8d73f](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/7b8d73f) · [5efc866](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/5efc866) · [7769a52](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/7769a52) |
| 23/12 | —       | 18:16    |     0,5 | C6 · Workflow GitHub Actions (unit test khi push, deploy thủ công), chạy deploy thành công   | [023f6f8](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/023f6f8) · [da93bd4](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/da93bd4)                                                                             |
| 24/12 | —       | 02:04    |     0,5 | Bật lab cho Duy chạy D6/D5, chụp Alarm chuyển ALARM                                          | [432b95b](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/432b95b)                                                                                                                                                         |
| 24/12 | —       | —        |     1,0 | C8 · Review bàn giao của Duy, worklog và báo cáo tuần 3                                      | (commit chứa file này)                                                                                                                                                                                                            |
|       |         |          | **9,0** |                                                                                              |                                                                                                                                                                                                                                   |

## 2. BÙI ĐỨC DUY (24110177)

| Ngày  | Bắt đầu | Kết thúc |     Giờ | Công việc                                                                                        | Commit                                                                                                                                                |
| ----- | ------- | -------- | ------: | ------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| 22/12 | —       | —        |     1,5 | D2 · `api_test.py --stack` + unit test · D3 · `create_alarms.sh`                                 | [b2427b4](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/b2427b4) · [a1b13d5](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/a1b13d5) |
| 22/12 | —       | —        |     0,2 | D1 · Cài và cấu hình AWS CLI                                                                     | [4e8c44b](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/4e8c44b)                                                                             |
| 23/12 | —       | —        |     1,5 | D4 · Chạy script trên Lab Duy, xác nhận email, thử chuyển trạng thái Alarm                       | [645432c](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/645432c)                                                                             |
| 23/12 | —       | —        |     0,5 | D5 · Viết `trigger_alarms.py`, kiểm thử ngoại tuyến                                              | [eea7424](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/eea7424)                                                                             |
| 23/12 | —       | —        |     1,0 | D6 · Chạy bộ 20 ca bằng `API_URL` trên stack `ci` (gọi chia sẻ màn hình với Đạt)                 | [c503168](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/c503168)                                                                             |
| 24/12 | —       | —        |     2,0 | D5 · Chuẩn bị, chạy thử và kích Alarm thật trên account chính (lượt chạy thật 01:58:46–01:59:42) | [755ae81](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/755ae81)                                                                             |
| 24/12 | —       | —        |     1,0 | D7 · Cập nhật sơ đồ kiến trúc                                                                    | [64cdc2a](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/64cdc2a)                                                                             |
| 24/12 | —       | —        |     1,0 | D8 · Tổng hợp bàn giao tuần 3                                                                    | —                                                                                                                                                     |
|       |         |          | **8,7** |                                                                                                  |                                                                                                                                                       |

Giờ do Duy ghi theo thời gian thực tế ngồi làm phần việc nhóm, gồm cả các lần làm chưa thành công không có commit.

## 3. TỔNG HỢP

| Thành viên              | Giờ tuần 3 | Ngày có commit             | Commit |
| ----------------------- | ---------: | -------------------------- | -----: |
| Đỗ Thành Đạt — 24110192 |        9,0 | 21/12, 22/12, 23/12, 24/12 |     14 |
| Bùi Đức Duy — 24110177  |        8,7 | 22/12, 23/12, 24/12        |      8 |

Số commit tính từ 19/12 đến hết 24/12, chưa gồm commit worklog này.
