"""Lambda Authorizer pg-authorizer (loại TOKEN).

Kiểm tra JWT trong header Authorization bằng PyJWT:
- chữ ký HS256 với khóa lấy từ Secrets Manager
- exp (hết hạn), iss (nơi cấp), aud (đối tượng nhận)
Hợp lệ -> trả policy Allow, kèm walletId (lấy từ sub) để Lambda phía sau dùng.
Không hợp lệ -> raise Exception("Unauthorized") để API Gateway trả 401.
"""

import os

import jwt

SECRET_ID = os.environ.get("SECRET_ID", "payment-gateway/jwt-secret")
JWT_ISSUER = os.environ.get("JWT_ISSUER", "payment-gateway-test-issuer")
JWT_AUDIENCE = os.environ.get("JWT_AUDIENCE", "payment-gateway-api")

# Giữ khóa trong bộ nhớ của môi trường Lambda đang chạy,
# để các lần gọi sau không phải đọc lại Secrets Manager.
_secret_cache = None


def get_secret():
    global _secret_cache
    if _secret_cache is None:
        import boto3  # chỉ cần khi chạy trên AWS, unit test không gọi tới

        client = boto3.client("secretsmanager", region_name="us-east-1")
        _secret_cache = client.get_secret_value(SecretId=SECRET_ID)["SecretString"]
    return _secret_cache


def extract_token(authorization_header):
    """Lấy token từ chuỗi 'Bearer <token>'. Sai dạng thì trả None."""
    if not authorization_header:
        return None
    parts = authorization_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1]


def verify_token(token, secret):
    """Giải mã và kiểm tra token. Sai bất kỳ điều kiện nào thì PyJWT raise lỗi."""
    return jwt.decode(
        token,
        secret,
        algorithms=["HS256"],  # cố định thuật toán, chặn token "alg": "none"
        issuer=JWT_ISSUER,
        audience=JWT_AUDIENCE,
        options={"require": ["exp", "iat", "sub", "iss", "aud"]},
    )


def build_policy(principal_id, resource, wallet_id):
    """Policy cho phép gọi đúng method đang được xác thực."""
    return {
        "principalId": principal_id,
        "policyDocument": {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Action": "execute-api:Invoke",
                    "Effect": "Allow",
                    "Resource": resource,
                }
            ],
        },
        # context chỉ nhận chuỗi/số/bool; Lambda phía sau đọc ở
        # event["requestContext"]["authorizer"]["walletId"]
        "context": {"walletId": wallet_id},
    }


def lambda_handler(event, context):
    token = extract_token(event.get("authorizationToken"))
    if token is None:
        print("Deny: missing or malformed Authorization header")
        raise Exception("Unauthorized")

    try:
        claims = verify_token(token, get_secret())
    except jwt.ExpiredSignatureError:
        print("Deny: token expired")
        raise Exception("Unauthorized")
    except jwt.InvalidTokenError as error:
        # Chỉ ghi tên loại lỗi, không ghi token ra log
        print(f"Deny: {type(error).__name__}")
        raise Exception("Unauthorized")

    wallet_id = claims["sub"]
    print(f"Allow: sub={wallet_id}")
    return build_policy(wallet_id, event["methodArn"], wallet_id)
