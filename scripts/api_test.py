"""Kiểm thử ví. Dùng --stack payment-gateway-ci hoặc API_URL. --dry-run chỉ chạy cục bộ."""

import argparse
import os
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Barrier
from time import perf_counter
from unittest.mock import patch
from uuid import uuid4

import requests

if __package__:
    from .make_token import make_token
else:
    from make_token import make_token


REPORT = Path(__file__).resolve().parents[1] / "tests" / "api" / "results-week3.md"
SEED = {"W001": 1_000_000, "W002": 500_000, "W003": 100_000}
AFTER_T01 = {"W001": 950_000, "W002": 550_000, "W003": 100_000}
BAD_INPUT = "400 BAD_REQUEST"
DENIED = "401/403"


def api_url_from_outputs(outputs):
    """Chỉ đọc đúng output ApiUrl, không phụ thuộc thứ tự."""
    for item in outputs or []:
        if item.get("OutputKey") == "ApiUrl":
            url = item.get("OutputValue")
            if isinstance(url, str) and url.strip():
                return url.strip().rstrip("/")
    raise ValueError("Stack thiếu output ApiUrl hoặc giá trị trống.")


def stack_url(name):
    # Khi dùng API_URL trên máy Duy, không cần quyền đọc stack của Đạt.
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError:
        raise ValueError("Cần cài boto3 để dùng --stack.") from None

    try:
        client = boto3.client("cloudformation", region_name="us-east-1")
        stacks = client.describe_stacks(StackName=name).get("Stacks", [])
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code == "ValidationError":
            raise ValueError("Không tìm thấy stack hoặc sai tên stack ở us-east-1.") from None
        raise ValueError(f"Không đọc được stack ({code}). Kiểm tra phiên Lab và quyền.") from None
    except BotoCoreError as exc:
        raise ValueError(f"Lỗi AWS ({type(exc).__name__}). Kiểm tra phiên Lab và mạng.") from None
    if not stacks:
        raise ValueError("Không tìm thấy stack ở us-east-1.")
    return api_url_from_outputs(stacks[0].get("Outputs"))


def resolve_api_url(stack=None):
    if stack is not None:
        if not stack.strip():
            raise ValueError("Tên stack không được để trống.")
        url = stack_url(stack.strip())
    else:
        url = os.environ.get("API_URL", "").strip().rstrip("/")
        if not url:
            raise ValueError("Cần --stack hoặc biến môi trường API_URL.")
    if not re.fullmatch(r"https://[a-z0-9]+[.]execute-api[.]us-east-1[.]amazonaws[.]com/(ci|dev)", url):
        raise ValueError("Cần Invoke URL của API Gateway us-east-1 với stage /ci hoặc /dev.")
    if stack and stack.strip() == "payment-gateway-ci" and not url.endswith("/ci"):
        raise ValueError("ApiUrl của payment-gateway-ci phải trỏ tới /ci.")
    return url


def wallet(wallet_id, token):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return "GET", f"/wallets/{wallet_id}", headers, None


def transfer(token, sender="W001", receiver="W002", amount=50_000, key=None):
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    if key != "":  # Riêng T10 bỏ hẳn header.
        headers["Idempotency-Key"] = key or str(uuid4())
    body = {"from": sender, "to": receiver}
    if amount is not None:  # T11 bỏ trường amount. T07 vẫn gửi số 0.
        body["amount"] = amount
    return "POST", "/transfers", headers, body


class Cases:
    """Tạo request theo đúng ID trong tests/api/test-cases.md."""

    def __init__(self):
        self.owner = make_token("W001")
        self.key = str(uuid4())

    def W01(self):
        return wallet("W001", self.owner)

    def W02(self):
        return wallet("W001", make_token("W002"))

    def W03(self):
        return wallet("W999", make_token("W999"))

    def A01(self):
        return wallet("W001", None)

    def A02(self):
        return wallet("W001", make_token("W001", expired=True))

    def A03(self):
        return wallet("W001", make_token("W001", wrong_aud=True))

    def A04(self):
        return wallet("W001", make_token("W001", wrong_iss=True))

    def A05(self):
        # Chỉ đổi khóa khi tạo token này, sau đó tự phục hồi môi trường.
        with patch.dict(os.environ, JWT_SECRET=secrets.token_hex(32)):
            return wallet("W001", make_token("W001"))

    def T01(self):
        return transfer(self.owner, key=self.key)

    def T02(self):
        return self.T01()  # Cùng token, body và khóa của T01.

    def T03(self):
        return transfer(make_token("W003"), sender="W003", amount=200_000)

    def T04(self):
        return transfer(self.owner, sender="W002", receiver="W001")

    def T05(self):
        return transfer(self.owner, receiver="W999")

    def T06(self):
        return transfer(self.owner, amount=-1)

    def T07(self):
        return transfer(self.owner, amount=0)

    def T08(self):
        return transfer(self.owner, amount=50000.5)

    def T09(self):
        return transfer(self.owner, receiver="W001")

    def T10(self):
        return transfer(self.owner, key="")

    def T11(self):
        return transfer(self.owner, amount=None)

    def D01(self):
        token = make_token("W003")
        return [transfer(token, "W003", to, 80_000) for to in ("W001", "W002")]

    def plan(self):
        return [
            (self.W01, "200"), (self.W02, "403 FORBIDDEN_WALLET"),
            (self.W03, "404 WALLET_NOT_FOUND"),
            (self.A01, DENIED), (self.A02, DENIED), (self.A03, DENIED),
            (self.A04, DENIED), (self.A05, DENIED),
            (self.T01, "201"), (self.T02, "409 DUPLICATE_REQUEST"),
            (self.T03, "422 INSUFFICIENT_FUNDS"), (self.T04, "403 FORBIDDEN_WALLET"),
            (self.T05, "404 WALLET_NOT_FOUND"), (self.T06, BAD_INPUT),
            (self.T07, BAD_INPUT), (self.T08, BAD_INPUT), (self.T09, BAD_INPUT),
            (self.T10, BAD_INPUT), (self.T11, BAD_INPUT), (self.D01, "201 + 422/409"),
        ]


def preview():
    # Chỉ chuẩn bị request trong bộ nhớ, kể cả khi máy đã có biến môi trường AWS.
    with patch.dict(os.environ, JWT_SECRET=secrets.token_hex(32)):
        plan = Cases().plan()
        print("ID  | Mong đợi              | Trạng thái")
        for build, expected in plan:
            case = build.__name__
            items = build() if case == "D01" else [build()]
            for method, path, headers, body in items:
                url = "https://example.invalid/dev" + path
                requests.Request(method, url, headers=headers, json=body).prepare()
            print(f"{case} | {expected:23} | CHƯA CHẠY")
        print(f"DRY RUN: {len(plan)} ca, 0 lần gọi API, không ghi báo cáo.")


def send(url, item, barrier=None):
    method, path, headers, body = item
    if barrier is not None:
        barrier.wait()  # Hai luồng D01 cùng sẵn sàng rồi mới gửi.
    try:
        response = requests.request(method, url + path, headers=headers, json=body,
                                    timeout=(5, 35), allow_redirects=False)
    except requests.RequestException as exc:
        return 0, {"error": type(exc).__name__}
    try:
        data = response.json()
    except ValueError:
        data = {}
    return response.status_code, data if isinstance(data, dict) else {}


def describe(reply):
    code, data = reply
    error = data.get("error", "")
    # Chỉ lấy mã lỗi, tránh ghi nguyên phản hồi có thông tin nhạy cảm.
    if not isinstance(error, str) or not re.fullmatch(r"[a-zA-Z0-9_]{0,48}", error):
        error = "UNKNOWN_ERROR"
    return f"{code or 'NETWORK'} {error}".strip()


def balances(url):
    amounts = {}
    for wid in SEED:
        reply = send(url, wallet(wid, make_token(wid)))
        code, data = reply
        if code != 200 or data.get("walletId") != wid or type(data.get("balance")) is not int:
            raise RuntimeError(f"Không đọc được số dư {wid} ({describe(reply)})")
        amounts[wid] = data["balance"]
    return amounts


def send_pair(url, items):
    # Chỉ D01 cần chạy song song. Mỗi kết quả gắn với đúng ví nhận.
    barrier = Barrier(2)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(send, url, items[0], barrier)
        second = pool.submit(send, url, items[1], barrier)
        return {"W001": first.result(), "W002": second.result()}


def check_double(replies, before, after):
    winners = [wid for wid, reply in replies.items() if reply[0] == 201]
    if len(winners) != 1 or before["W003"] != 100_000:
        return False
    winner = winners[0]
    other = "W002" if winner == "W001" else "W001"
    if describe(replies[other]) not in ("422 INSUFFICIENT_FUNDS", "409 CONFLICT"):
        return False
    expected = before.copy()
    expected["W003"] -= 80_000
    expected[winner] += 80_000
    return after == expected and sum(after.values()) == 1_600_000


def check_one(case, expected, reply, old_tx):
    code, data = reply
    if case.startswith("A"):
        return (code in (401, 403) and data.get("error") != "FORBIDDEN_WALLET"
                and "balance" not in data)
    if describe(reply) != expected:
        return False
    if case == "W01":
        return (data.get("walletId") == "W001" and type(data.get("balance")) is int
                and data["balance"] == SEED["W001"])
    if case == "T01":
        return (bool(data.get("txId")) and bool(data.get("createdAt"))
                and data.get("from") == "W001" and data.get("to") == "W002"
                and type(data.get("amount")) is int and data["amount"] == 50_000)
    if case == "T02":
        return bool(old_tx) and data.get("txId") == old_tx
    return "balance" not in data


def show(values):
    return ", ".join(f"{wid}={amount}" for wid, amount in values.items())


def run(url, source="API_URL"):
    plan = Cases().plan()
    start = balances(url)
    print("Trước khi chạy:", show(start))
    if start != SEED:
        raise RuntimeError("Số dư khác dữ liệu mẫu. Thống nhất với Đạt trước khi đặt lại ví.")

    rows = []
    notes = []
    passed = 0
    current = start
    old_tx = None
    stop = ""
    print("ID | Mong đợi | Thực tế | Kết quả | ms")
    for build, expected in plan:
        case = build.__name__
        skip = stop
        if not stop and case == "T02" and not old_tx:
            skip = "T01 chưa có txId"
        if skip:
            row = f"| {case} | {expected} | {skip} | SKIP | - |"
            print(row)
            rows.append(row)
            continue

        # Đo thời gian gọi API, không cộng các GET dùng đối chiếu số dư.
        item = build()
        begin = perf_counter()
        if case == "D01":
            replies = send_pair(url, item)
            actual = ", ".join(f"{wid} {describe(r)}" for wid, r in replies.items())
        else:
            reply = send(url, item)
            actual = describe(reply)
        ms = round((perf_counter() - begin) * 1000)

        if case != "D01":
            ok = check_one(case, expected, reply, old_tx)
            if case == "W03" and not ok:
                stop = "Chưa xác nhận W999 không tồn tại"
            if case in ("T01", "T02"):
                tx = reply[1].get("txId")
                if isinstance(tx, str) and re.fullmatch(r"TX-[0-9a-fA-F-]{1,40}", tx):
                    notes.append(f"{case} có txId `{tx}`.")
                if case == "T01" and reply[0] == 201:
                    old_tx = tx
                if case == "T02" and tx != old_tx:
                    actual += ", sai txId"

        # Sau T01, các lệnh bị từ chối không được thay đổi bất kỳ ví nào.
        if case.startswith(("T", "D")):
            try:
                after = balances(url)
                if case == "D01":
                    ok = check_double(replies, current, after)
                elif after != (AFTER_T01 if case == "T01" and reply[0] == 201 else current):
                    stop = "Số dư thay đổi ngoài dự kiến"
                    actual += ", sai số dư"
                    ok = False
                current = after
                notes.append(f"Sau {case} có {show(current)}.")
            except RuntimeError as exc:
                stop = str(exc)
                actual += ", " + stop
                ok = False
        if ok:
            passed += 1
        row = f"| {case} | {expected} | {actual} | {'PASS' if ok else 'FAIL'} | {ms} |"
        print(row)
        rows.append(row)

    return finish(url, start, current, rows, notes, passed, source)


def finish(url, start, current, rows, notes, passed, source="API_URL"):
    try:
        final = balances(url)
        final_text = show(final)
        same = final == current and sum(final.values()) == sum(SEED.values())
    except RuntimeError as exc:
        final_text = str(exc)
        same = False
    print("Sau khi chạy:", final_text)
    if not same:
        notes.append("Cần kiểm tra lại số dư cuối lượt.")
        print(notes[-1])
    summary = f"{passed}/{len(rows)} ca đạt."
    print(summary)
    stage = url.rsplit("/", 1)[-1]
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    lines = [
        f"## Stage `{stage}` · {source} · {now}", "", summary, "",
        f"- Trước khi chạy có {show(start)}.",
        f"- Sau khi chạy có {final_text}.", "",
        "| ID | Mong đợi | Thực tế | Kết quả | Thời gian (ms) |",
        "|---|---|---|---|---:|", *rows, "",
        "### Đối chiếu giao dịch và số dư", "",
        *["- " + note for note in notes], "",
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    # Nối lượt của Duy vào báo cáo Đạt đã đẩy lên, giữ nguyên minh chứng tuần 2.
    with REPORT.open("a", encoding="utf-8") as report:
        if report.tell() == 0:
            report.write("# Kết quả kiểm thử API tuần 3\n")
        report.write("\n" + "\n".join(lines))
    print("Đã ghi", REPORT)
    return 0 if passed == len(rows) and same else 1


def main():
    parser = argparse.ArgumentParser(description="Kiểm thử API ví trên Learner Lab.")
    parser.add_argument("--stack", help="Tên stack CloudFormation, ưu tiên hơn API_URL")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ chuẩn bị request trên máy")
    args = parser.parse_args()
    if args.dry_run:
        preview()
        return 0
    try:
        url = resolve_api_url(args.stack)
    except ValueError as exc:
        parser.error(str(exc))
    if not os.environ.get("JWT_SECRET", "").strip():
        parser.error("Thiếu JWT_SECRET. B6 dùng --dry-run.")
    try:
        source = "--stack" if args.stack else "API_URL"
        print(f"Nguồn URL: {source} | Stage: {url.rsplit('/', 1)[-1]}")
        return run(url, source)
    except RuntimeError as exc:
        print("Dừng trước khi chuyển tiền.", exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
