"""Nạp ba ví mẫu và các ví tải tùy chọn vào bảng Wallets (mặc định) hoặc bảng của stack SAM, ví dụ Wallets-ci."""

import argparse
from datetime import datetime, timezone


WALLETS = [
    ("W001", 1_000_000, "Test User 1"),
    ("W002", 500_000, "Test User 2"),
    ("W003", 100_000, "Test User 3"),
]


def build_wallets(load_wallets=0):
    """Giữ nguyên ba ví mẫu và sinh thêm mã ví tải có ba chữ số."""
    if not 0 <= load_wallets <= 999:
        raise ValueError("--load-wallets phải từ 0 đến 999")
    return WALLETS + [
        (f"L{i:03d}", 1_000_000, f"Load User {i}")
        for i in range(1, load_wallets + 1)
    ]


def seed_wallets(reset=False, table_name="Wallets", load_wallets=0):
    wallets = build_wallets(load_wallets)
    import boto3

    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.Table(table_name)
    print(f"Bảng: {table_name}")

    for wallet_id, balance, owner_name in wallets:
        item = {
            "walletId": wallet_id,
            "balance": balance,
            "ownerName": owner_name,
            "updatedAt": datetime.now(timezone.utc).isoformat(),
        }

        if reset:
            # Ghi đè các ví đã chọn khi có --reset.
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
        help="Ghi lại W001–W003 và các ví tải đã chọn với thông tin và số dư ban đầu.",
    )
    parser.add_argument(
        "--table",
        default="Wallets",
        help="Tên bảng ví, ví dụ Wallets-ci cho stack payment-gateway-ci (mặc định Wallets).",
    )
    parser.add_argument(
        "--load-wallets",
        type=int,
        default=0,
        metavar="N",
        help="Thêm N ví tải từ L001, mỗi ví 1.000.000 đồng (mặc định 0).",
    )
    args = parser.parse_args()
    if not 0 <= args.load_wallets <= 999:
        parser.error("--load-wallets phải từ 0 đến 999")
    seed_wallets(reset=args.reset, table_name=args.table, load_wallets=args.load_wallets)
