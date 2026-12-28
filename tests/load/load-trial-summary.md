# Kết quả load test — stack `payment-gateway-ci`

- Bắt đầu: 28/12/2026 18:21:08 · kết thúc: 18:22:04 · thời gian chạy: 56.4 giây
- API: `https://raokbh67l7.execute-api.us-east-1.amazonaws.com/ci` · máy chạy: DATGENZO
- Tham số: valid=12, duplicate=3, conflict_rounds=1 × 5, burst=0, duration=60.0 giây
- Tổng request chuyển tiền đã gửi: **20** (chưa tính 60 lệnh GET đọc số dư trước/sau)

## 1. Theo loại lệnh

| Loại | Số request | Mã HTTP | 201 | Đúng kỳ vọng | p50 (ms) | p95 (ms) |
|---|---:|---|---:|---:|---:|---:|
| valid | 12 | 201: 12 | 12 | 12/12 | 812 | 7.656 |
| duplicate | 3 | 409 DUPLICATE_REQUEST: 3 | 0 | 3/3 | 406 | 704 |
| conflict | 5 | 201: 2<br>422 INSUFFICIENT_FUNDS: 3 | 2 | 5/5 | 875 | 2.329 |
| **tất cả** | **20** | | | | **797** | **7.609** |

## 2. Các đợt xung đột

Mỗi đợt 5 lệnh đồng thời, mỗi lệnh 400.000 từ ví có 1.000.000 → tối đa 2 lệnh được 201.

| Đợt | Ví nguồn | Số 201 | Số dư sau | Số dư đúng | Đạt |
|---:|---|---:|---:|---:|:---:|
| 1 | L021 | 2 | 200.000 | 200.000 | ✓ |

## 3. Tiêu chí

| # | Tiêu chí | Kết quả |
|---|---|---|
| T1 | ≥ 300 request, ≤ 11 phút | 20 request, 0.9 phút |
| T2 | Tổng số dư 30 ví giữ nguyên, không ví âm | trước 30.000.000, sau 30.000.000, ví âm: không |
| T3 | Không trừ đúp ở 1 đợt xung đột | 1/1 đợt đạt |
| T4 | Lệnh trùng trả 409 DUPLICATE_REQUEST đúng txId gốc | 3/3 |
| T5 | Lệnh valid không 201 được giải thích | 0 lệnh không 201 (xem CSV, cột error) |

Độ trễ đo phía client (từ lúc gửi tới lúc nhận phản hồi), gồm cả thời gian mạng từ máy chạy test.
Phân vị tính theo nearest-rank.
