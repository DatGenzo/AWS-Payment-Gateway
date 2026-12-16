"""Kiểm thử double-spend lặp nhiều vòng qua API Gateway thật (A6).

Mỗi vòng:
  1. Nạp lại W003 về đúng 100.000 bằng một lệnh chuyển từ W001 (qua API, có token W001).
  2. Bắn đồng thời N lệnh, mỗi lệnh chuyển 80.000 từ W003 sang W002.
     Số dư chỉ đủ cho 1 lệnh -> đúng 1 lệnh 201, các lệnh còn lại 422 hoặc 409 CONFLICT.
Cuối cùng kiểm tra tổng số dư 3 ví không đổi (tiền không tự sinh ra hay mất đi).

Giới hạn Learner Lab: tối đa 10 Lambda chạy đồng thời. Mỗi request dùng 1 authorizer + 1 Lambda
nghiệp vụ, nên N mặc định = 4 (tối đa 8 môi trường cùng lúc).

Cách chạy (PowerShell, từ thư mục gốc repo):
    $env:API_URL = "https://x49qykfzz6.execute-api.us-east-1.amazonaws.com/dev"
    $env:JWT_SECRET = "<secret test>"
    py scripts\\double_spend_test.py --rounds 5 --concurrency 4
"""

import argparse
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor

from make_token import make_token

WALLETS = ["W001", "W002", "W003"]
TARGET_W003 = 100_000
AMOUNT = 80_000


def call(method, url, token, body=None, key=None):
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    if key:
        headers["Idempotency-Key"] = key
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=35) as resp:
            status, text = resp.status, resp.read().decode()
    except urllib.error.HTTPError as err:
        status, text = err.code, err.read().decode()
    ms = (time.perf_counter() - started) * 1000
    try:
        payload = json.loads(text)
    except ValueError:
        payload = {"raw": text}
    return status, payload, ms


def vnd(number):
    """1600000 -> 1.600.000"""
    return f"{number:,}".replace(",", ".")


def show(bal):
    return ", ".join(f"{w} = {vnd(bal[w])}" for w in WALLETS)


def balances(base, tokens):
    result = {}
    for wallet in WALLETS:
        status, payload, _ = call("GET", f"{base}/wallets/{wallet}", tokens[wallet])
        if status != 200:
            sys.exit(f"Không đọc được số dư {wallet}: {status} {payload}")
        result[wallet] = payload["balance"]
    return result


def top_up_w003(base, tokens):
    current = balances(base, tokens)["W003"]
    missing = TARGET_W003 - current
    if missing > 0:
        body = {"from": "W001", "to": "W003", "amount": missing}
        status, payload, _ = call("POST", f"{base}/transfers", tokens["W001"], body, "topup-" + uuid.uuid4().hex[:12])
        if status != 201:
            sys.exit(f"Nạp lại W003 thất bại: {status} {payload}")
    return balances(base, tokens)


def fire_concurrently(base, token, n):
    barrier = threading.Barrier(n)  # cho n luồng cùng xuất phát

    def one(_):
        body = {"from": "W003", "to": "W002", "amount": AMOUNT}
        barrier.wait()
        return call("POST", f"{base}/transfers", token, body, "ds-" + uuid.uuid4().hex[:12])

    with ThreadPoolExecutor(max_workers=n) as pool:
        return list(pool.map(one, range(n)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--output", default="tests/api/double-spend-week2.md")
    args = parser.parse_args()
    if not 2 <= args.concurrency <= 5:
        sys.exit("--concurrency phải từ 2 đến 5 (giới hạn 10 Lambda đồng thời của Learner Lab).")

    base = os.environ.get("API_URL", "").rstrip("/")
    if not base:
        sys.exit("Thiếu biến môi trường API_URL.")
    tokens = {w: make_token(w) for w in WALLETS}

    start = balances(base, tokens)
    total_start = sum(start.values())
    lines = [
        "# Kiểm thử double-spend lặp nhiều vòng (tuần 2)",
        "",
        f"Stage `dev`, {time.strftime('%Y-%m-%d %H:%M:%S %z')}. Mỗi vòng: W003 = {vnd(TARGET_W003)}, "
        f"bắn đồng thời {args.concurrency} lệnh W003 → W002, mỗi lệnh {vnd(AMOUNT)}.",
        "",
        f"Số dư ban đầu: {show(start)} — tổng {vnd(total_start)}",
        "",
        "| Vòng | W003 trước | Kết quả các lệnh | Số lệnh 201 | W003 sau | Kết quả |",
        "|---:|---:|---|---:|---:|---|",
    ]
    all_ok = True
    print(f"Số dư ban đầu: {start}")
    for r in range(1, args.rounds + 1):
        before = top_up_w003(base, tokens)
        replies = fire_concurrently(base, tokens["W003"], args.concurrency)
        after = balances(base, tokens)
        codes = []
        for status, payload, ms in replies:
            label = f"{status}" + (f" {payload.get('error')}" if status != 201 else "")
            codes.append(f"{label} ({ms:.0f} ms)")
        successes = sum(1 for s, _, _ in replies if s == 201)
        others_ok = all(s == 201 or (s, p.get("error")) in {(422, "INSUFFICIENT_FUNDS"), (409, "CONFLICT")}
                        for s, p, _ in replies)
        ok = successes == 1 and others_ok and after["W003"] == TARGET_W003 - AMOUNT
        all_ok &= ok
        print(f"Vòng {r}: {codes} -> {'PASS' if ok else 'FAIL'}")
        lines.append(f"| {r} | {vnd(before['W003'])} | {'; '.join(codes)} | {successes} | {vnd(after['W003'])} | {'PASS' if ok else 'FAIL'} |")

    end = balances(base, tokens)
    total_end = sum(end.values())
    conserved = total_end == total_start
    all_ok &= conserved
    lines += [
        "",
        f"Số dư cuối: {show(end)} — tổng {vnd(total_end)}",
        "",
        f"**Tổng số dư bảo toàn: {'CÓ' if conserved else 'KHÔNG'}.** "
        f"**Kết quả chung: {'PASS' if all_ok else 'FAIL'}.**",
    ]
    print(f"Số dư cuối: {end} | tổng trước {total_start} / sau {total_end} | {'PASS' if all_ok else 'FAIL'}")
    with open(args.output, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Đã ghi {args.output}")


if __name__ == "__main__":
    main()
