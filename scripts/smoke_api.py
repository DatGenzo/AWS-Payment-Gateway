"""Kiểm tra nhanh REST API stage dev sau khi deploy (A5).

Gọi 7 request qua API Gateway thật để xác nhận authorizer và 2 Lambda đã nối đúng.
Bộ test đầy đủ là scripts/api_test.py (Duy). Script này chỉ dùng thư viện chuẩn + make_token.py.

Cách chạy (PowerShell, từ thư mục gốc repo):
    $env:API_URL = "https://<api-id>.execute-api.us-east-1.amazonaws.com/dev"
    $env:JWT_SECRET = "<secret test>"
    py scripts\\smoke_api.py
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

from make_token import make_token  # cùng thư mục scripts/


def call(method, url, token=None, body=None, key=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if key:
        headers["Idempotency-Key"] = key
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=30) as resp:
            status, text = resp.status, resp.read().decode()
    except urllib.error.HTTPError as err:  # 4xx/5xx vẫn đọc được status và body
        status, text = err.code, err.read().decode()
    elapsed_ms = (time.perf_counter() - started) * 1000
    return status, text, elapsed_ms


def main():
    base = os.environ.get("API_URL", "").rstrip("/")
    if not base:
        sys.exit("Thiếu biến môi trường API_URL (Invoke URL của stage dev).")

    w001 = make_token("W001")
    expired = make_token("W001", expired=True)
    wrong_aud = make_token("W001", wrong_aud=True)
    key = "smoke-" + uuid.uuid4().hex[:12]
    transfer = {"from": "W001", "to": "W002", "amount": 10000}

    cases = [
        ("GET ví của mình", 200, lambda: call("GET", f"{base}/wallets/W001", w001)),
        ("GET ví người khác", 403, lambda: call("GET", f"{base}/wallets/W002", w001)),
        ("POST chuyển 10.000", 201, lambda: call("POST", f"{base}/transfers", w001, transfer, key)),
        ("POST gửi lại cùng key", 409, lambda: call("POST", f"{base}/transfers", w001, transfer, key)),
        ("Không có token", 401, lambda: call("GET", f"{base}/wallets/W001")),
        ("Token hết hạn", 401, lambda: call("GET", f"{base}/wallets/W001", expired)),
        ("Token sai aud", 401, lambda: call("GET", f"{base}/wallets/W001", wrong_aud)),
    ]

    passed = 0
    print(f"API_URL = {base}\n")
    print(f"{'Case':<24}{'Mong đợi':>9}{'Thực tế':>9}{'ms':>8}  Kết quả  Body")
    for name, expected, run in cases:
        status, text, ms = run()
        ok = status == expected
        passed += ok
        print(f"{name:<24}{expected:>9}{status:>9}{ms:>8.0f}  {'PASS' if ok else 'FAIL':<7}  {text[:90]}")
    print(f"\n{passed}/{len(cases)} PASS")


if __name__ == "__main__":
    main()
