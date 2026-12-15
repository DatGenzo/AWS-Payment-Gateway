"""Tạo JWT kiểm thử cho dự án Payment Gateway của nhóm."""

import argparse
import os
import time

import jwt


ISSUER = "payment-gateway-test-issuer"
AUDIENCE = "payment-gateway-api"


def make_token(sub, minutes=15, *, expired=False, wrong_aud=False, wrong_iss=False):
    """Trả về token để dùng lại trong scripts/api_test.py."""
    secret = os.environ.get("JWT_SECRET")
    if not secret or not secret.strip():
        raise ValueError("Thiếu biến môi trường JWT_SECRET.")
    if not sub or not sub.strip():
        raise ValueError("Mã ví không được để trống.")
    if minutes <= 0:
        raise ValueError("--minutes phải là số nguyên dương.")

    now = int(time.time())
    lifetime = minutes * 60
    issued_at = now
    if expired:
        # Lùi thời điểm cấp để token hết hạn đúng 60 giây trước.
        issued_at = now - lifetime - 60

    claims = {
        "sub": sub.strip(),
        "iss": "wrong-issuer" if wrong_iss else ISSUER,
        "aud": "wrong-audience" if wrong_aud else AUDIENCE,
        "iat": issued_at,
        "exp": issued_at + lifetime,
    }
    return jwt.encode(claims, secret, algorithm="HS256")


def main():
    parser = argparse.ArgumentParser(description="Tạo JWT kiểm thử cho một ví.")
    parser.add_argument("--sub", required=True, help="Mã ví, ví dụ W001")
    parser.add_argument("--minutes", type=int, default=15, help="Số phút có hiệu lực")
    parser.add_argument("--expired", action="store_true", help="Token đã hết hạn")
    parser.add_argument("--wrong-aud", action="store_true", help="Dùng sai audience")
    parser.add_argument("--wrong-iss", action="store_true", help="Dùng sai issuer")
    args = parser.parse_args()

    try:
        token = make_token(
            args.sub,
            args.minutes,
            expired=args.expired,
            wrong_aud=args.wrong_aud,
            wrong_iss=args.wrong_iss,
        )
    except ValueError as error:
        parser.error(str(error))

    # stdout chỉ chứa token để script khác có thể đọc trực tiếp.
    print(token)


if __name__ == "__main__":
    main()
