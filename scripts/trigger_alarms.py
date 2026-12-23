"""D5: kiểm tra thông báo giao dịch bị hủy trong AWS Academy CI.
Mặc định mô phỏng ngoại tuyến. --live yêu cầu token thử nghiệm W003 do
người quản lý Lab cấp. Không dùng JWT_SECRET. Không thay đổi CloudWatch.
"""
import argparse
from datetime import datetime
from getpass import getpass, GetPassWarning
import os
import sys
import time
from uuid import uuid4
import warnings

CI = "https://raokbh67l7.execute-api.us-east-1.amazonaws.com/ci"
AMOUNT = 10_000_000
COUNT = 12
LIMIT = 300

def mock(method, path, body=None, key=None):
    if method == "GET":
        return 200, {"walletId": "W003", "balance": 20_000}
    return 422, {"error": "INSUFFICIENT_FUNDS"}

def balance(call):
    status, data = call("GET", "/wallets/W003")
    value = data.get("balance")
    if (status != 200 or data.get("walletId") != "W003"
            or type(value) is not int or value < 0):
        raise RuntimeError(f"Không xác minh được W003 (HTTP {status}).")
    return value

def run(call, clock=time.monotonic, pause=time.sleep):
    before = balance(call)
    print(f"W003 trước: {before:,}")
    if before >= AMOUNT:
        raise RuntimeError("Số dư đủ để chuyển tiền. Đã dừng trước POST.")
    start = clock()
    passed = sent = 0
    issue = None
    try:
        for i in range(COUNT):
            if i:
                pause(1)
            if clock() - start >= LIMIT - 25:
                raise RuntimeError("Không đủ thời gian cho yêu cầu tiếp theo.")
            payload = {"from": "W003", "to": "W001", "amount": AMOUNT}
            sent += 1
            code, data = call("POST", "/transfers", payload, str(uuid4()))
            if code != 422 or data.get("error") != "INSUFFICIENT_FUNDS" or "txId" in data:
                raise RuntimeError(f"Phản hồi bất thường ở lượt {sent} (HTTP {code}).")
            passed += 1
            print(f"{sent:02}/{COUNT}   422 INSUFFICIENT_FUNDS", flush=True)
    except (RuntimeError, KeyboardInterrupt) as exc:
        issue = str(exc) or "Đã ngắt theo yêu cầu."
    elapsed = clock() - start
    print(f"Đã thử: {sent} | Đúng kỳ vọng: {passed}/{COUNT} | {elapsed:.2f} giây")
    if issue:
        print(issue)
    after = balance(call)
    print(f"W003 sau: {after:,}")
    if before != after:
        raise RuntimeError("Số dư thay đổi. Báo Đạt kiểm tra, không chạy lại.")
    if issue or elapsed >= LIMIT or passed != COUNT:
        raise RuntimeError("Chưa đạt điều kiện D5. Không tự động thử lại.")

def live():
    if os.getenv("API_URL", "").strip().rstrip("/") != CI:
        raise RuntimeError("API_URL không khớp Lab CI đã định.")
    if not sys.stdin.isatty():
        raise RuntimeError("Cần terminal tương tác.")
    import requests
    print("Chỉ chạy khi D6 đã kết thúc ít nhất 5 phút, Đạt xác nhận Alarm OK,")
    print("filter đã sẵn sàng và không có ai khác đang dùng ví thử nghiệm.")
    if input("Gõ D5 để xác nhận: ").strip() != "D5":
        raise RuntimeError("Đã hủy.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        token = getpass("Token thử nghiệm W003 (ẩn, không nhập khóa ký): ").strip()
    if len(token.split(".")) != 3 or not token.isascii() or any(c.isspace() for c in token):
        raise RuntimeError("Định dạng token không hợp lệ.")
    with requests.Session() as session:
        session.trust_env = False
        session.headers.update({"Authorization": "Bearer " + token})
        def call(method, path, body=None, key=None):
            headers = {"Idempotency-Key": key} if key else {}
            try:
                r = session.request(method, CI + path, json=body, headers=headers,
                                    timeout=(4, 15), allow_redirects=False)
                data = r.json()
            except (requests.RequestException, ValueError):
                raise RuntimeError("Lỗi mạng hoặc JSON. Không tự gửi lại.") from None
            if not isinstance(data, dict):
                raise RuntimeError("Dữ liệu trả về không hợp lệ.")
            return r.status_code, data
        run(call)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--live", action="store_true", help="Chạy trên Lab CI đã được xác nhận")
    group.add_argument("--dry-run", action="store_true", help="Mô phỏng cục bộ (mặc định)")
    args = parser.parse_args()
    print("D5 |", "LAB CI" if args.live else "MÔ PHỎNG • 0 lần gọi API • KHÔNG dùng làm ảnh 06")
    print(datetime.now().astimezone().isoformat(timespec="seconds"))
    try:
        if args.live:
            live()
            print("Đạt phần API. Cần đối chiếu metric, Alarm History và email SNS.")
        else:
            run(mock, pause=lambda _: None)
            print("MÔ PHỎNG hoàn tất. Chưa kiểm tra Alarm thật.")
    except (RuntimeError, EOFError, KeyboardInterrupt, GetPassWarning, ImportError) as exc:
        print("DỪNG:", exc)
        return 1
    finally:
        print(datetime.now().astimezone().isoformat(timespec="seconds"))
    return 0

if __name__ == "__main__":
    sys.exit(main())
