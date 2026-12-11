"""Smoke test for layer pg-pyjwt, deployed as a temporary Lambda (pg-layer-test).

Checks 3 things:
1. PyJWT can be imported from the layer.
2. A valid HS256 token with iss/aud/exp is accepted.
3. An expired token is rejected (ExpiredSignatureError).

The secret below is a dummy value for this smoke test only, not the project secret.
"""
import time

import jwt

TEST_SECRET = "smoke-test-only-not-a-real-secret"
ISSUER = "payment-gateway-test-issuer"
AUDIENCE = "payment-gateway-api"


def make_token(exp_offset_seconds):
    now = int(time.time())
    claims = {
        "sub": "W001",
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + exp_offset_seconds,
    }
    return jwt.encode(claims, TEST_SECRET, algorithm="HS256")


def lambda_handler(event, context):
    # Case 1: valid token (expires in 60 seconds)
    valid_token = make_token(60)
    decoded = jwt.decode(
        valid_token,
        TEST_SECRET,
        algorithms=["HS256"],
        audience=AUDIENCE,
        issuer=ISSUER,
    )

    # Case 2: expired token (expired 10 seconds ago) must be rejected
    expired_token = make_token(-10)
    try:
        jwt.decode(
            expired_token,
            TEST_SECRET,
            algorithms=["HS256"],
            audience=AUDIENCE,
            issuer=ISSUER,
        )
        expired_rejected = False
    except jwt.ExpiredSignatureError:
        expired_rejected = True

    return {
        "pyjwt_version": jwt.__version__,
        "valid_token_sub": decoded["sub"],
        "expired_token_rejected": expired_rejected,
    }
