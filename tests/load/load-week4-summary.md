# Kết quả load test — stack `payment-gateway-ci`

- Bắt đầu: 28/12/2026 22:53:21 · kết thúc: 23:03:19 · thời gian chạy: 598.4 giây
- API: `https://raokbh67l7.execute-api.us-east-1.amazonaws.com/ci` · máy chạy: HP-LAPTOP
- Tham số: valid=200, duplicate=50, conflict_rounds=10 × 5, burst=20, duration=600 giây
- Tổng request chuyển tiền đã gửi: **320** (chưa tính 60 lệnh GET đọc số dư trước/sau)

## 1. Theo loại lệnh

| Loại | Số request | Mã HTTP | 201 | Đúng kỳ vọng | p50 (ms) | p95 (ms) |
|---|---:|---|---:|---:|---:|---:|
| valid | 200 | 201: 200 | 200 | 200/200 | 812 | 844 |
| duplicate | 50 | 409 DUPLICATE_REQUEST: 50 | 0 | 50/50 | 797 | 844 |
| conflict | 50 | 201: 20<br>409 CONFLICT: 1<br>422 INSUFFICIENT_FUNDS: 29 | 20 | 50/50 | 813 | 6.250 |
| burst | 20 | 201: 19<br>409 CONFLICT: 1 | 19 | ghi nhận | 1.797 | 2.250 |
| **tất cả** | **320** | | | | **812** | **1.813** |

## 2. Các đợt xung đột

Mỗi đợt 5 lệnh đồng thời, mỗi lệnh 400.000 từ ví có 1.000.000 → tối đa 2 lệnh được 201.

| Đợt | Ví nguồn | Số 201 | Số dư sau | Số dư đúng | Đạt |
|---:|---|---:|---:|---:|:---:|
| 1 | L021 | 2 | 200.000 | 200.000 | ✓ |
| 2 | L022 | 2 | 200.000 | 200.000 | ✓ |
| 3 | L023 | 2 | 200.000 | 200.000 | ✓ |
| 4 | L024 | 2 | 200.000 | 200.000 | ✓ |
| 5 | L025 | 2 | 200.000 | 200.000 | ✓ |
| 6 | L026 | 2 | 200.000 | 200.000 | ✓ |
| 7 | L027 | 2 | 200.000 | 200.000 | ✓ |
| 8 | L028 | 2 | 200.000 | 200.000 | ✓ |
| 9 | L029 | 2 | 200.000 | 200.000 | ✓ |
| 10 | L030 | 2 | 200.000 | 200.000 | ✓ |

## 3. Tiêu chí

| # | Tiêu chí | Kết quả |
|---|---|---|
| T1 | ≥ 300 request, ≤ 11 phút | 320 request, 10.0 phút |
| T2 | Tổng số dư 30 ví giữ nguyên, không ví âm | trước 30.000.000, sau 30.000.000, ví âm: không |
| T3 | Không trừ đúp ở 10 đợt xung đột | 10/10 đợt đạt |
| T4 | Lệnh trùng trả 409 DUPLICATE_REQUEST đúng txId gốc | 50/50 |
| T5 | Lệnh valid không 201 được giải thích | 0 lệnh không 201 (xem CSV, cột error) |
| T6 | Đợt bùng: phân bố mã HTTP | 201: 19, 409 CONFLICT: 1 |

Độ trễ đo phía client (từ lúc gửi tới lúc nhận phản hồi), gồm cả thời gian mạng từ máy chạy test.
Phân vị tính theo nearest-rank.
