# NHẬT KÝ CÔNG VIỆC TUẦN 4 (WORKLOG)

Đồ án Điện toán đám mây — Simulated Payment Gateway · Nhóm Serverless · `us-east-1` · 26/12/2026 – 01/01/2027

| MSSV | Họ và tên | Vai trò |
|---|---|---|
| 24110192 | Đỗ Thành Đạt | Kịch bản và script load test, metric CloudWatch, phân tích, video demo, dọn tài nguyên, báo cáo cuối, trưởng nhóm |
| 24110177 | Bùi Đức Duy | Dữ liệu ví tải, chạy load test và smoke test, chi phí, tổng hợp kiểm thử, rà minh chứng |

Giờ theo ngày, giờ Việt Nam (UTC+7). Cột "Kết thúc" lấy theo giờ commit hoặc giờ Đạt báo xong việc.

## 1. ĐỖ THÀNH ĐẠT (24110192)

| Ngày | Kết thúc | Giờ | Công việc | Commit |
|---|---|---:|---|---|
| 27/12 | 11:06 | 0,9 | E1 · Kế hoạch load test: 320 request (200 hợp lệ, 50 trùng, 10 đợt xung đột × 5, 20 bùng), 6 tiêu chí T1–T6 | [8ff6442](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/8ff6442) |
| 27/12 | 13:54 | 2,0 | E2 · `scripts/load_test.py` + 16 unit test, chạy 80 test và dry-run trên máy | [41df0ab](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/41df0ab) · [e2f9191](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/e2f9191) |
| 28/12 | 18:26 | 0,5 | E3 · Nạp 30 ví tải, chạy thử 20 lệnh trên `ci`, reset ví | [30d8193](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/30d8193) |
| 28/12 | 23:25 | 1,5 | E4 · Phiên load test chung: `scripts/export_metrics.py`, theo dõi Alarm, chụp metric, xuất metric dạng chữ, đối chiếu với Duy | [11ba558](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/11ba558) · [b7b2ac2](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/b7b2ac2) · [9cdb1b5](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/9cdb1b5) |
| 29/12 | 21:54 | 1,3 | E5 · Lấy log giao dịch bị hủy, viết phân tích consistency và throughput | [095e343](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/095e343) · [c1648cf](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/c1648cf) |
| 30/12 | 17:30 | 2,0 | E6 · Tập kịch bản, xử lý lỗi 401 do lệch giờ máy và ổ C đầy, quay, cắt và tải video lên Drive | [video](https://drive.google.com/file/d/1XFgxFSqVrtzUHkcVmr58TdLeAzWaHRQZ/view?usp=sharing) |
| 31/12 | 22:44 | 0,5 | E7 · Kiểm kê, xóa tài nguyên dựng tay stage `dev`, kiểm kê lại, smoke test `ci` | [31c3116](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/31c3116) |
| 31/12 | 23:49 | 1,0 | E8 · Báo cáo cuối, bổ sung D-19/D-20, cập nhật README | [7aad9e0](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/7aad9e0) |
| 01/01 | — | 0,5 | E9 · Review bàn giao của Duy, worklog và báo cáo tuần 4 | (commit chứa file này) |
| | | **10,2** | | |

## 2. BÙI ĐỨC DUY (24110177)

Theo nhật ký phiên Duy dựng lại từ Git, Zalo, Google Meet và lịch sử ChatGPT/Codex; mỗi phiên tính một lần, đã loại việc của môn khác.

| Ngày | Phiên | Giờ | Công việc | Commit |
|---|---|---:|---|---|
| 26/12 | 23:52–23:54, 23:59–24:00 | 0,05 | Đọc yêu cầu tuần 4 và nhận xét tuần 3 | — |
| 27/12 | 00:00–00:39 | 0,65 | F7, F8 · Kiểm kê ảnh tuần 1–3, đối chiếu khai báo AI trên UTEx | — |
| 28/12 | 00:53–01:05, 01:12–01:13 | 0,22 | F1 · `--load-wallets` cho `seed_wallets.py` + test | [fb19fef](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/fb19fef) |
| 28/12 | 17:49 (26 giây), 18:00–18:11 | 0,19 | F2 · Dry-run và pytest `load_test.py` | [89a5ab6](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/89a5ab6) |
| 28/12 | 21:58 (62 giây), 22:05–23:25:53 | 1,37 | F4, F3 · Phiên chung: smoke test, load test chính thức, chạy lại smoke lưu đủ output | [3c2efcd](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/3c2efcd) · [244a95e](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/244a95e) · [8e6ffc1](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/8e6ffc1) |
| 29/12 | 23:56–24:00 | 0,07 | Chuẩn bị dữ liệu F5, F6 | — |
| 30/12 | 00:00–00:39 | 0,65 | F6, F5 · Tổng hợp kiểm thử, báo cáo chi phí | [2ae5063](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/2ae5063) · [1d12613](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/1d12613) |
| 30/12 | 14:34–14:43, 15:18–15:19, 15:31–15:34 | 0,22 | F9, F5 · Rà thời gian, sửa giờ chụp Budget | [b6408cb](https://github.com/DatGenzo/AWS-Payment-Gateway/commit/b6408cb) |
| 30/12 | 15:45–16:05 | 0,33 | Họp nhóm qua Google Meet | — |
| 30/12 | 17:41–18:37 | 0,93 | F9 · Đối chiếu các phiên với Git và lịch sử chat, chốt bàn giao | — |
| | | **4,67** | Tổng cộng theo giây (280 phút 21 giây), nên có thể lệch 0,01 so với cộng các dòng đã làm tròn | |

**Ghi chú:** Duy ghi **4 giờ 40 phút 21 giây**, dưới mức 8 giờ/tuần. Nhóm giữ đúng số giờ có bằng chứng, không cộng thêm. Phần việc F1–F9 của Duy đều hoàn thành và có commit hoặc bàn giao.

## 3. TỔNG HỢP

| Thành viên | Giờ tuần 4 | Ngày có commit | Commit |
|---|---:|---|---:|
| Đỗ Thành Đạt — 24110192 | 10,2 | 27/12, 28/12, 29/12, 31/12 | 12 |
| Bùi Đức Duy — 24110177 | 4,67 | 28/12, 30/12 | 7 |

Số commit tính từ 26/12 đến hết 31/12, chưa gồm commit worklog này.
