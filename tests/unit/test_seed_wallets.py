"""Kiểm thử nạp ví ngoại tuyến, không cần tài khoản AWS."""

import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import MagicMock, patch

from scripts.seed_wallets import build_wallets, seed_wallets


class TestSeedWallets(unittest.TestCase):
    def test_default(self):
        self.assertEqual(build_wallets(), [
            ("W001", 1_000_000, "Test User 1"),
            ("W002", 500_000, "Test User 2"),
            ("W003", 100_000, "Test User 3"),
        ])

    def test_load_wallets(self):
        rows = build_wallets(30)
        self.assertEqual(rows[:3], build_wallets())
        self.assertEqual([r[0] for r in rows[3:]], [f"L{i:03d}" for i in range(1, 31)])
        self.assertTrue(all(r[1] == 1_000_000 for r in rows[3:]))
        self.assertEqual(sum(r[1] for r in rows[3:]), 30_000_000)

    def test_bounds(self):
        self.assertEqual(build_wallets(999)[-1][0], "L999")
        for count in (-1, 1000):
            with self.assertRaises(ValueError):
                build_wallets(count)

    def writes(self, reset):
        aws = MagicMock()
        table = aws.resource.return_value.Table
        with patch.dict("sys.modules", {"boto3": aws}), redirect_stdout(StringIO()):
            seed_wallets(reset=reset, table_name="Wallets-ci", load_wallets=30)
        table.assert_called_once_with("Wallets-ci")
        calls = table.return_value.put_item.call_args_list
        self.assertEqual([(c.kwargs["Item"]["walletId"], c.kwargs["Item"]["balance"])
                          for c in calls], [(wid, bal) for wid, bal, _ in build_wallets(30)])
        return calls

    def test_reset_all_selected(self):
        for call in self.writes(True):
            self.assertNotIn("ConditionExpression", call.kwargs)

    def test_preserve_existing(self):
        for call in self.writes(False):
            self.assertEqual(call.kwargs["ConditionExpression"], "attribute_not_exists(walletId)")
