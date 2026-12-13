"""Nạp ba ví mẫu vào bảng Wallets của AWS Academy Learner Lab."""

import argparse
from datetime import datetime, timezone


WALLETS = [
    ("W001", 1_000_000, "Test User 1"),
    ("W002", 500_000, "Test User 2"),
    ("W003", 100_000, "Test User 3"),
]


def seed_wallets(reset=False):
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.Table("Wallets")

    for wallet_id, balance, owner_name in WALLETS:
        item = {
            "walletId": wallet_id,
            "balance": balance,
            "ownerName": owner_name,
            "updatedAt": datetime.now(timezone.utc).isoformat(),
        }

        if reset:
            # Chỉ ghi đè ba ví mẫu khi có --reset.
            table.put_item(Item=item)
        else:
            # Kiểm tra ngay trong lệnh ghi để giữ nguyên ví đã tồn tại.
            try:
                table.put_item(
                    Item=item,
                    ConditionExpression="attribute_not_exists(walletId)",
                )
            except dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
                print(f"{wallet_id} | Đã tồn tại, giữ nguyên số dư")
                continue

        print(f"{wallet_id} | {owner_name} | Đã ghi {balance} đồng")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Nạp các ví mẫu còn thiếu vào Wallets.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Ghi lại W001, W002, W003 với thông tin và số dư ban đầu.",
    )
    args = parser.parse_args()
    seed_wallets(reset=args.reset)
