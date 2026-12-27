"""Unit test cho scripts/load_test.py: hàm tính phân vị, lịch gửi, phân loại kết quả,
và một lượt chạy rút gọn với API giả (không gọi mạng)."""

import threading

import pytest

from scripts import load_test as lt


# ---------------------------------------------------------------- percentile
def test_percentile_nearest_rank():
    values = list(range(1, 101))  # 1..100
    assert lt.percentile(values, 50) == 50
    assert lt.percentile(values, 95) == 95
    assert lt.percentile(values, 100) == 100


def test_percentile_small_and_unsorted():
    assert lt.percentile([30, 10, 20], 50) == 20
    assert lt.percentile([30, 10, 20], 95) == 30
    assert lt.percentile([7], 95) == 7


def test_percentile_empty_returns_none():
    assert lt.percentile([], 50) is None


# ------------------------------------------------------------ build_schedule
def test_schedule_counts_match_plan():
    events = lt.build_schedule(200, 50, 10, 20, 600)
    kinds = [e[1] for e in events]
    assert kinds.count("valid") == 200
    assert kinds.count("duplicate") == 50
    assert kinds.count("conflict") == 10
    assert kinds.count("burst") == 1


def test_schedule_is_sorted_and_within_duration():
    events = lt.build_schedule(200, 50, 10, 20, 600)
    offsets = [e[0] for e in events]
    assert offsets == sorted(offsets)
    assert offsets[0] == 0
    assert max(offsets) < 600


def test_schedule_warmup_has_no_duplicate():
    events = lt.build_schedule(200, 50, 10, 20, 600)
    steady = [e for e in events if e[1] in ("valid", "duplicate")]
    first_fifth = steady[: len(steady) // 5]
    assert all(e[1] == "valid" for e in first_fifth)


def test_schedule_conflict_rounds_one_per_minute():
    events = lt.build_schedule(200, 50, 10, 20, 600)
    conflicts = [e for e in events if e[1] == "conflict"]
    assert [e[0] for e in conflicts] == [30 + 60 * k for k in range(10)]
    assert [e[2] for e in conflicts] == list(range(10))


def test_schedule_is_reproducible():
    assert lt.build_schedule(200, 50, 10, 20, 600) == lt.build_schedule(200, 50, 10, 20, 600)


# ----------------------------------------------------------------- is_expected
def row(kind, status, error="", tx="", orig=""):
    return {"type": kind, "status": status, "error": error, "tx_id": tx, "original_tx_id": orig}


def test_expected_valid():
    assert lt.is_expected(row("valid", 201, tx="a")) is True
    assert lt.is_expected(row("valid", 409, "CONFLICT")) is False


def test_expected_duplicate_needs_same_txid():
    assert lt.is_expected(row("duplicate", 409, "DUPLICATE_REQUEST", "tx1", "tx1")) is True
    assert lt.is_expected(row("duplicate", 409, "DUPLICATE_REQUEST", "tx2", "tx1")) is False
    assert lt.is_expected(row("duplicate", 201, tx="tx3", orig="tx1")) is False


def test_expected_conflict_codes():
    assert lt.is_expected(row("conflict", 201)) is True
    assert lt.is_expected(row("conflict", 422, "INSUFFICIENT_FUNDS")) is True
    assert lt.is_expected(row("conflict", 409, "CONFLICT")) is True
    assert lt.is_expected(row("conflict", 500, "INTERNAL_ERROR")) is False


def test_expected_burst_is_measurement_only():
    assert lt.is_expected(row("burst", 201)) is None


# ------------------------------------------------------ check_conflict_round
def test_conflict_round_two_winners_ok():
    results = [row("conflict", 201)] * 2 + [row("conflict", 422, "INSUFFICIENT_FUNDS")] * 3
    info = lt.check_conflict_round(results, balance_after=200_000)
    assert info == {"winners": 2, "expected_balance": 200_000, "ok": True}


def test_conflict_round_three_winners_is_double_spend():
    results = [row("conflict", 201)] * 3 + [row("conflict", 422, "INSUFFICIENT_FUNDS")] * 2
    assert lt.check_conflict_round(results)["ok"] is False


def test_conflict_round_balance_mismatch_fails():
    results = [row("conflict", 201)] + [row("conflict", 409, "CONFLICT")] * 4
    assert lt.check_conflict_round(results, balance_after=200_000)["ok"] is False


# ------------------------------------------------- lượt chạy với API giả
class FakeResponse:
    def __init__(self, status, data):
        self.status_code = status
        self._data = data

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeApi:
    """Mô phỏng đúng các luật của pg-transfer: idempotency theo key, trừ có điều kiện."""

    def __init__(self):
        self.balances = {w: lt.START_BALANCE for w in lt.ALL_LOAD_WALLETS}
        self.keys = {}
        self.lock = threading.Lock()
        self.counter = 0

    def get(self, url, headers, timeout):
        wallet = url.rsplit("/", 1)[1]
        return FakeResponse(200, {"walletId": wallet, "balance": self.balances[wallet]})

    def post(self, url, json, headers, timeout):
        key = headers["Idempotency-Key"]
        with self.lock:
            if key in self.keys:
                return FakeResponse(409, {"error": "DUPLICATE_REQUEST", "txId": self.keys[key]})
            if self.balances[json["from"]] < json["amount"]:
                return FakeResponse(422, {"error": "INSUFFICIENT_FUNDS"})
            self.balances[json["from"]] -= json["amount"]
            self.balances[json["to"]] += json["amount"]
            self.counter += 1
            tx = f"tx{self.counter}"
            self.keys[key] = tx
            return FakeResponse(201, {"txId": tx})


def test_short_run_against_fake_api():
    tokens = {w: "t" for w in lt.ALL_LOAD_WALLETS}
    test = lt.LoadTest("https://example.test/ci", tokens)
    test.session = FakeApi()
    before = test.balances()
    schedule = lt.build_schedule(20, 5, 2, 6, 1.0)
    test.run(schedule, 6)
    after = test.balances()

    summary = lt.summarize(test.results)
    assert summary["all"]["count"] == 20 + 5 + 2 * 5 + 6
    assert sum(before.values()) == sum(after.values()) == lt.EXPECTED_TOTAL
    assert summary["valid"]["created"] == 20
    assert summary["duplicate"]["expected"] == 5
    for k in range(2):
        rows = [r for r in test.results if r["type"] == "conflict" and r["round"] == k]
        info = lt.check_conflict_round(rows, after[lt.CONFLICT_WALLETS[k]])
        assert info["ok"] and info["winners"] == 2
