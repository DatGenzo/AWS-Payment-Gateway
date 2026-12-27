"""Load test cho stack payment-gateway-ci theo docs/load-test-plan.md.

Mặc định chạy đúng kịch bản trong kế hoạch: 200 lệnh hợp lệ + 50 lệnh trùng gửi đều trong
600 giây, 10 đợt xung đột (mỗi đợt 5 lệnh đồng thời), 1 đợt bùng 20 lệnh đồng thời ở phút 9.

Cách dùng (PowerShell, từ thư mục gốc repo):
    $env:API_URL = "https://<api-id>.execute-api.us-east-1.amazonaws.com/ci"
    $env:JWT_SECRET = "<khóa gửi riêng>"
    py scripts/load_test.py --dry-run          # chỉ in lịch gửi, không gọi API
    py scripts/load_test.py                    # lượt chính thức (~10 phút)
    py scripts/load_test.py --valid 12 --duplicate 3 --conflict-rounds 1 --burst 0 --duration 60 --tag trial
                                               # chạy thử 20 request (E3)

Kết quả ghi vào tests/load/load-<tag>-requests.csv và tests/load/load-<tag>-summary.md.
File kết quả không chứa token và chỉ giữ 8 ký tự đầu của Idempotency-Key.
"""

import argparse
import csv
import os
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from uuid import uuid4

# ---------------------------------------------------------------------------
# Thông số kịch bản (khớp mục 2-3 của docs/load-test-plan.md)
# ---------------------------------------------------------------------------
VALID_WALLETS = [f"L{i:03d}" for i in range(1, 21)]      # L001..L020
CONFLICT_WALLETS = [f"L{i:03d}" for i in range(21, 31)]  # L021..L030, mỗi đợt dùng 1 ví
ALL_LOAD_WALLETS = VALID_WALLETS + CONFLICT_WALLETS
START_BALANCE = 1_000_000
EXPECTED_TOTAL = START_BALANCE * len(ALL_LOAD_WALLETS)  # 30.000.000

VALID_AMOUNT = 1_000
CONFLICT_AMOUNT = 400_000
CONFLICT_SIZE = 5
CONFLICT_TARGET = "L001"
MAX_CONFLICT_WINNERS = START_BALANCE // CONFLICT_AMOUNT  # = 2

STEADY_WORKERS = 4      # số luồng gửi lệnh nền
TOKEN_MINUTES = 30      # token sống đủ cho cả lượt chạy
HTTP_TIMEOUT = 30

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Hàm thuần (không gọi mạng) — có unit test trong tests/unit/test_load_test.py
# ---------------------------------------------------------------------------
def percentile(values, p):
    """Phân vị theo phương pháp nearest-rank: phần tử thứ ceil(p/100 * n) trong dãy đã sắp xếp."""
    if not values:
        return None
    ordered = sorted(values)
    rank = -(-p * len(ordered) // 100)  # làm tròn lên
    rank = min(max(int(rank), 1), len(ordered))
    return ordered[rank - 1]


def build_schedule(valid, duplicate, conflict_rounds, burst, duration):
    """Sinh lịch gửi: danh sách sự kiện (thời điểm tính bằng giây, loại, số thứ tự đợt).

    - Lệnh valid và duplicate chia đều thời gian. 20% thời gian đầu chỉ có valid, để khi
      tới lượt duplicate đã có lệnh valid thành công mà gửi lại.
    - Đợt xung đột thứ k ở giữa phút thứ k (0,5; 1,5; ...) nếu duration = 600.
    - Đợt bùng ở 90% thời gian.
    """
    steady_total = valid + duplicate
    events = []
    if steady_total:
        interval = duration / steady_total
        warmup = min(valid, int(steady_total * 0.2))
        rest = ["valid"] * (valid - warmup) + ["duplicate"] * duplicate
        random.Random(42).shuffle(rest)  # cố định seed để lịch giống nhau giữa các lần chạy
        kinds = ["valid"] * warmup + rest
        for i, kind in enumerate(kinds):
            events.append((round(i * interval, 3), kind, None))
    for k in range(conflict_rounds):
        events.append((round((k + 0.5) * duration / conflict_rounds, 3), "conflict", k))
    if burst:
        events.append((round(duration * 0.9, 3), "burst", None))
    events.sort(key=lambda e: e[0])
    return events


def is_expected(result):
    """Kết quả của một request có đúng như kế hoạch không (mục 3 của kế hoạch)."""
    kind, status, error = result["type"], result["status"], result["error"]
    if kind == "valid":
        return status == 201
    if kind == "duplicate":
        return (status == 409 and error == "DUPLICATE_REQUEST"
                and bool(result.get("tx_id")) and result.get("tx_id") == result.get("original_tx_id"))
    if kind == "conflict":
        return status == 201 or (status, error) in {(422, "INSUFFICIENT_FUNDS"), (409, "CONFLICT")}
    return None  # burst: phép đo, không có đáp án định trước


def check_conflict_round(results, balance_after=None):
    """Một đợt xung đột đạt khi số 201 không vượt số lệnh ví đủ tiền và số dư khớp."""
    winners = sum(1 for r in results if r["status"] == 201)
    ok = winners <= MAX_CONFLICT_WINNERS and all(is_expected(r) for r in results)
    expected_balance = START_BALANCE - CONFLICT_AMOUNT * winners
    if balance_after is not None:
        ok = ok and balance_after == expected_balance
    return {"winners": winners, "expected_balance": expected_balance, "ok": ok}


def summarize(results):
    """Gom kết quả theo loại: số lượng theo mã, tỷ lệ 201, tỷ lệ đúng kỳ vọng, p50/p95."""
    summary = {}
    for kind in ["valid", "duplicate", "conflict", "burst"]:
        rows = [r for r in results if r["type"] == kind]
        if not rows:
            continue
        codes = {}
        for r in rows:
            label = f'{r["status"]} {r["error"]}'.strip()
            codes[label] = codes.get(label, 0) + 1
        expected = [is_expected(r) for r in rows]
        latencies = [r["latency_ms"] for r in rows if r["latency_ms"] is not None]
        summary[kind] = {
            "count": len(rows),
            "codes": dict(sorted(codes.items())),
            "created": sum(1 for r in rows if r["status"] == 201),
            "expected": None if expected[0] is None else sum(1 for e in expected if e),
            "p50": percentile(latencies, 50),
            "p95": percentile(latencies, 95),
        }
    all_latencies = [r["latency_ms"] for r in results if r["latency_ms"] is not None]
    summary["all"] = {"count": len(results),
                      "p50": percentile(all_latencies, 50),
                      "p95": percentile(all_latencies, 95)}
    return summary


# ---------------------------------------------------------------------------
# Phần gọi API
# ---------------------------------------------------------------------------
class LoadTest:
    def __init__(self, api_url, tokens):
        import requests  # chỉ cần khi chạy thật, unit test không cần

        self.api_url = api_url.rstrip("/")
        self.tokens = tokens
        self.session = requests.Session()
        self.lock = threading.Lock()
        self.results = []
        self.succeeded_valid = []  # lệnh valid đã 201: dùng để gửi lại làm lệnh trùng
        self.rng = random.Random(2026)
        self.start = None

    # -- HTTP --------------------------------------------------------------
    def get_balance(self, wallet):
        r = self.session.get(f"{self.api_url}/wallets/{wallet}",
                             headers={"Authorization": f"Bearer {self.tokens[wallet]}"},
                             timeout=HTTP_TIMEOUT)
        r.raise_for_status()
        return r.json()["balance"]

    def balances(self):
        return {w: self.get_balance(w) for w in ALL_LOAD_WALLETS}

    def send(self, kind, sender, receiver, amount, key, round_no=None, original_tx_id=None):
        body = {"from": sender, "to": receiver, "amount": amount}
        headers = {"Authorization": f"Bearer {self.tokens[sender]}",
                   "Content-Type": "application/json",
                   "Idempotency-Key": key}
        sent_at = time.monotonic()
        status, error, tx_id = None, "", ""
        try:
            r = self.session.post(f"{self.api_url}/transfers", json=body, headers=headers,
                                  timeout=HTTP_TIMEOUT)
            status = r.status_code
            try:
                data = r.json()
            except ValueError:
                data = {}
            error = data.get("error") or ""
            if not error and status >= 400:
                error = str(data.get("message") or "")[:40]
            tx_id = data.get("txId") or ""
        except Exception as exc:  # mất mạng, timeout: vẫn ghi lại, không dừng cả lượt
            status, error = 0, type(exc).__name__
        latency = round((time.monotonic() - sent_at) * 1000)
        result = {
            "t": round(sent_at - self.start, 3), "type": kind, "round": "" if round_no is None else round_no,
            "from": sender, "to": receiver, "amount": amount, "key8": key[:8],
            "status": status, "error": error, "tx_id": tx_id, "original_tx_id": original_tx_id or "",
            "latency_ms": latency if status else None,
        }
        with self.lock:
            self.results.append(result)
            if kind == "valid" and status == 201:
                self.succeeded_valid.append((sender, receiver, amount, key, tx_id))
        return result

    # -- Các loại lệnh -------------------------------------------------------
    def send_valid(self):
        sender, receiver = self.rng.sample(VALID_WALLETS, 2)
        self.send("valid", sender, receiver, VALID_AMOUNT, str(uuid4()))

    def send_duplicate(self):
        with self.lock:
            if not self.succeeded_valid:
                original = None
            else:
                original = self.succeeded_valid.pop(self.rng.randrange(len(self.succeeded_valid)))
        if original is None:  # chưa có lệnh gốc thành công: ghi lại là bỏ qua
            with self.lock:
                self.results.append({"t": round(time.monotonic() - self.start, 3), "type": "duplicate",
                                     "round": "", "from": "", "to": "", "amount": "", "key8": "",
                                     "status": 0, "error": "SKIPPED_NO_ORIGINAL", "tx_id": "",
                                     "original_tx_id": "", "latency_ms": None})
            return
        sender, receiver, amount, key, tx_id = original
        self.send("duplicate", sender, receiver, amount, key, original_tx_id=tx_id)

    def fire_together(self, jobs):
        """Gửi nhiều lệnh cùng lúc: mọi luồng chờ ở Barrier rồi cùng bắn."""
        barrier = threading.Barrier(len(jobs))

        def run(job):
            barrier.wait()
            return self.send(*job)

        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            return list(pool.map(run, jobs))

    def send_conflict_round(self, k):
        sender = CONFLICT_WALLETS[k]
        jobs = [("conflict", sender, CONFLICT_TARGET, CONFLICT_AMOUNT, str(uuid4()), k)
                for _ in range(CONFLICT_SIZE)]
        self.fire_together(jobs)

    def send_burst(self, size):
        jobs = []
        for _ in range(size):
            sender, receiver = self.rng.sample(VALID_WALLETS, 2)
            jobs.append(("burst", sender, receiver, VALID_AMOUNT, str(uuid4())))
        self.fire_together(jobs)

    # -- Chạy theo lịch ------------------------------------------------------
    def run(self, schedule, burst_size):
        self.start = time.monotonic()
        steady = ThreadPoolExecutor(max_workers=STEADY_WORKERS)
        waves = ThreadPoolExecutor(max_workers=2)
        futures = []
        for offset, kind, round_no in schedule:
            delay = self.start + offset - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            if kind == "valid":
                futures.append(steady.submit(self.send_valid))
            elif kind == "duplicate":
                futures.append(steady.submit(self.send_duplicate))
            elif kind == "conflict":
                futures.append(waves.submit(self.send_conflict_round, round_no))
                print(f"  [{offset:6.1f}s] đợt xung đột {round_no + 1} từ {CONFLICT_WALLETS[round_no]}")
            elif kind == "burst":
                futures.append(waves.submit(self.send_burst, burst_size))
                print(f"  [{offset:6.1f}s] đợt bùng {burst_size} request")
        for f in futures:
            f.result()  # lỗi lập trình (không phải lỗi HTTP) sẽ hiện ra ở đây
        steady.shutdown()
        waves.shutdown()
        return time.monotonic() - self.start


# ---------------------------------------------------------------------------
# Ghi kết quả
# ---------------------------------------------------------------------------
CSV_FIELDS = ["t", "type", "round", "from", "to", "amount", "key8", "status", "error",
              "tx_id", "original_tx_id", "latency_ms"]


def write_csv(path, results):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for r in sorted(results, key=lambda r: r["t"]):
            writer.writerow({k: r.get(k, "") for k in CSV_FIELDS})


def fmt_ms(value):
    return "—" if value is None else f"{value:,}".replace(",", ".")


def write_summary(path, meta, summary, rounds, before, after):
    total_before, total_after = sum(before.values()), sum(after.values())
    negative = [w for w, b in after.items() if b < 0]
    dup = summary.get("duplicate")
    lines = [
        "# Kết quả load test — stack `payment-gateway-ci`",
        "",
        f"- Bắt đầu: {meta['started']} · kết thúc: {meta['finished']} · thời gian chạy: {meta['elapsed']:.1f} giây",
        f"- API: `{meta['api_url']}` · máy chạy: {meta['host']}",
        f"- Tham số: valid={meta['valid']}, duplicate={meta['duplicate']}, conflict_rounds={meta['conflict_rounds']}"
        f" × {CONFLICT_SIZE}, burst={meta['burst']}, duration={meta['duration']} giây",
        f"- Tổng request chuyển tiền đã gửi: **{summary['all']['count']}** (chưa tính {2 * len(ALL_LOAD_WALLETS)} "
        "lệnh GET đọc số dư trước/sau)",
        "",
        "## 1. Theo loại lệnh",
        "",
        "| Loại | Số request | Mã HTTP | 201 | Đúng kỳ vọng | p50 (ms) | p95 (ms) |",
        "|---|---:|---|---:|---:|---:|---:|",
    ]
    for kind in ["valid", "duplicate", "conflict", "burst"]:
        s = summary.get(kind)
        if not s:
            continue
        codes = "<br>".join(f"{k}: {v}" for k, v in s["codes"].items())
        expected = "ghi nhận" if s["expected"] is None else f"{s['expected']}/{s['count']}"
        lines.append(f"| {kind} | {s['count']} | {codes} | {s['created']} | {expected} "
                     f"| {fmt_ms(s['p50'])} | {fmt_ms(s['p95'])} |")
    lines.append(f"| **tất cả** | **{summary['all']['count']}** | | | "
                 f"| **{fmt_ms(summary['all']['p50'])}** | **{fmt_ms(summary['all']['p95'])}** |")
    lines += ["", "## 2. Các đợt xung đột", "",
              f"Mỗi đợt {CONFLICT_SIZE} lệnh đồng thời, mỗi lệnh {fmt_ms(CONFLICT_AMOUNT)} từ ví có "
              f"{fmt_ms(START_BALANCE)} → tối đa {MAX_CONFLICT_WINNERS} lệnh được 201.",
              "", "| Đợt | Ví nguồn | Số 201 | Số dư sau | Số dư đúng | Đạt |", "|---:|---|---:|---:|---:|:---:|"]
    for k, info in rounds:
        lines.append(f"| {k + 1} | {CONFLICT_WALLETS[k]} | {info['winners']} | {fmt_ms(after[CONFLICT_WALLETS[k]])} "
                     f"| {fmt_ms(info['expected_balance'])} | {'✓' if info['ok'] else '✗'} |")
    lines += ["", "## 3. Tiêu chí", "", "| # | Tiêu chí | Kết quả |", "|---|---|---|"]
    lines.append(f"| T1 | ≥ 300 request, ≤ 11 phút | {summary['all']['count']} request, "
                 f"{meta['elapsed'] / 60:.1f} phút |")
    lines.append(f"| T2 | Tổng số dư 30 ví giữ nguyên, không ví âm | trước {fmt_ms(total_before)}, "
                 f"sau {fmt_ms(total_after)}, ví âm: {', '.join(negative) or 'không'} |")
    lines.append(f"| T3 | Không trừ đúp ở {len(rounds)} đợt xung đột | "
                 f"{sum(1 for _, i in rounds if i['ok'])}/{len(rounds)} đợt đạt |")
    if dup:
        lines.append(f"| T4 | Lệnh trùng trả 409 DUPLICATE_REQUEST đúng txId gốc | {dup['expected']}/{dup['count']} |")
    valid = summary.get("valid")
    if valid:
        lines.append(f"| T5 | Lệnh valid không 201 được giải thích | {valid['count'] - valid['created']} lệnh "
                     "không 201 (xem CSV, cột error) |")
    burst = summary.get("burst")
    if burst:
        lines.append(f"| T6 | Đợt bùng: phân bố mã HTTP | {', '.join(f'{k}: {v}' for k, v in burst['codes'].items())} |")
    lines += ["", "Độ trễ đo phía client (từ lúc gửi tới lúc nhận phản hồi), gồm cả thời gian mạng từ máy chạy test.",
              "Phân vị tính theo nearest-rank.", ""]
    Path(path).write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Load test theo docs/load-test-plan.md")
    parser.add_argument("--valid", type=int, default=200)
    parser.add_argument("--duplicate", type=int, default=50)
    parser.add_argument("--conflict-rounds", type=int, default=10)
    parser.add_argument("--burst", type=int, default=20)
    parser.add_argument("--duration", type=float, default=600, help="Số giây chia đều lệnh nền")
    parser.add_argument("--tag", default="week4", help="Hậu tố tên file kết quả, ví dụ week4 hoặc trial")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ in lịch gửi, không gọi API")
    parser.add_argument("--skip-balance-check", action="store_true",
                        help="Không dừng khi tổng số dư ban đầu khác 30.000.000 (chỉ dùng khi chạy thử)")
    args = parser.parse_args()

    if args.conflict_rounds > len(CONFLICT_WALLETS):
        sys.exit(f"--conflict-rounds tối đa {len(CONFLICT_WALLETS)} (mỗi đợt dùng một ví L021..L030).")

    schedule = build_schedule(args.valid, args.duplicate, args.conflict_rounds, args.burst, args.duration)
    total = args.valid + args.duplicate + args.conflict_rounds * CONFLICT_SIZE + args.burst
    print(f"Lịch gửi: valid={args.valid}, duplicate={args.duplicate}, "
          f"conflict={args.conflict_rounds}×{CONFLICT_SIZE}, burst={args.burst} → {total} request "
          f"trong ~{args.duration:.0f} giây")
    for offset, kind, round_no in schedule:
        if kind in ("conflict", "burst"):
            label = f"đợt xung đột {round_no + 1} ({CONFLICT_WALLETS[round_no]})" if kind == "conflict" else "đợt bùng"
            print(f"  {offset:7.1f}s  {label}")
    if args.dry_run:
        print("Dry-run: không gọi API.")
        return

    api_url = os.environ.get("API_URL")
    if not api_url or not os.environ.get("JWT_SECRET"):
        sys.exit("Cần đặt biến môi trường API_URL và JWT_SECRET.")

    if __package__:
        from .make_token import make_token
    else:
        from make_token import make_token
    tokens = {w: make_token(w, minutes=TOKEN_MINUTES) for w in ALL_LOAD_WALLETS}

    test = LoadTest(api_url, tokens)
    print("Đọc số dư 30 ví trước khi chạy...")
    before = test.balances()
    if sum(before.values()) != EXPECTED_TOTAL and not args.skip_balance_check:
        sys.exit(f"Tổng số dư ban đầu {sum(before.values()):,} khác {EXPECTED_TOTAL:,}. "
                 "Chạy seed_wallets.py --reset --load-wallets 30 trước.")

    started = datetime.now()
    print(f"Bắt đầu lúc {started:%H:%M:%S} — báo Đạt mốc giờ này.")
    elapsed = test.run(schedule, args.burst)
    finished = datetime.now()
    print(f"Kết thúc lúc {finished:%H:%M:%S} ({elapsed:.1f} giây). Chờ 5 giây rồi đọc số dư...")
    time.sleep(5)
    after = test.balances()

    summary = summarize(test.results)
    rounds = []
    for k in range(args.conflict_rounds):
        rows = [r for r in test.results if r["type"] == "conflict" and r["round"] == k]
        rounds.append((k, check_conflict_round(rows, after[CONFLICT_WALLETS[k]])))

    out_dir = REPO_ROOT / "tests" / "load"
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f"load-{args.tag}-requests.csv"
    md_path = out_dir / f"load-{args.tag}-summary.md"
    write_csv(csv_path, test.results)
    meta = {"started": f"{started:%d/%m/%Y %H:%M:%S}", "finished": f"{finished:%H:%M:%S}", "elapsed": elapsed,
            "api_url": api_url, "host": os.environ.get("COMPUTERNAME", "không rõ"),
            "valid": args.valid, "duplicate": args.duplicate, "conflict_rounds": args.conflict_rounds,
            "burst": args.burst, "duration": args.duration}
    write_summary(md_path, meta, summary, rounds, before, after)
    print(Path(md_path).read_text(encoding="utf-8"))
    print(f"Đã ghi {csv_path} và {md_path}")


if __name__ == "__main__":
    main()
