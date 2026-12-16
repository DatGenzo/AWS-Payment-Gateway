# Kiểm thử double-spend lặp nhiều vòng (tuần 2)

Stage `dev`, 2026-12-17 06:27:02 +0700. Mỗi vòng: W003 = 100.000, bắn đồng thời 4 lệnh W003 → W002, mỗi lệnh 80.000.

Số dư ban đầu: W001 = 1.000.000, W002 = 500.000, W003 = 100.000 — tổng 1.600.000

| Vòng | W003 trước | Kết quả các lệnh | Số lệnh 201 | W003 sau | Kết quả |
|---:|---:|---|---:|---:|---|
| 1 | 100.000 | 422 INSUFFICIENT_FUNDS (7780 ms); 422 INSUFFICIENT_FUNDS (8394 ms); 422 INSUFFICIENT_FUNDS (8394 ms); 201 (7668 ms) | 1 | 20.000 | PASS |
| 2 | 100.000 | 201 (804 ms); 422 INSUFFICIENT_FUNDS (843 ms); 422 INSUFFICIENT_FUNDS (6346 ms); 409 CONFLICT (816 ms) | 1 | 20.000 | PASS |
| 3 | 100.000 | 422 INSUFFICIENT_FUNDS (858 ms); 422 INSUFFICIENT_FUNDS (817 ms); 201 (793 ms); 422 INSUFFICIENT_FUNDS (906 ms) | 1 | 20.000 | PASS |
| 4 | 100.000 | 422 INSUFFICIENT_FUNDS (6755 ms); 201 (812 ms); 409 CONFLICT (814 ms); 422 INSUFFICIENT_FUNDS (837 ms) | 1 | 20.000 | PASS |
| 5 | 100.000 | 422 INSUFFICIENT_FUNDS (863 ms); 201 (809 ms); 409 CONFLICT (901 ms); 422 INSUFFICIENT_FUNDS (874 ms) | 1 | 20.000 | PASS |

Số dư cuối: W001 = 680.000, W002 = 900.000, W003 = 20.000 — tổng 1.600.000

**Tổng số dư bảo toàn: CÓ.** **Kết quả chung: PASS.**
