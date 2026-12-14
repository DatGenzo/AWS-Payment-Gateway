"""Kiểm thử pg-authorizer bằng khóa giả, không cần tài khoản AWS."""

import time

import jwt
import pytest

from backend.authorizer import lambda_function as auth

SECRET = "unit-test-secret-only-0123456789abcdef"  # >= 32 byte như khóa thật
ARN = "arn:aws:execute-api:us-east-1:111122223333:abc123/dev/GET/wallets/W001"


def make_token(sub="W001", exp_offset=900, iss=None, aud=None, secret=SECRET, alg="HS256"):
    now = int(time.time())
    claims = {
        "sub": sub,
        "iss": iss or auth.JWT_ISSUER,
        "aud": aud or auth.JWT_AUDIENCE,
        "iat": now,
        "exp": now + exp_offset,
    }
    return jwt.encode(claims, secret, algorithm=alg)


@pytest.fixture(autouse=True)
def fake_secret(monkeypatch):
    monkeypatch.setattr(auth, "get_secret", lambda: SECRET)


def event_with(header):
    return {"type": "TOKEN", "authorizationToken": header, "methodArn": ARN}


def test_extract_token():
    assert auth.extract_token("Bearer abc") == "abc"
    assert auth.extract_token("bearer abc") == "abc"
    assert auth.extract_token(None) is None
    assert auth.extract_token("abc") is None
    assert auth.extract_token("Basic abc") is None


def test_valid_token_allows_and_passes_wallet_id():
    result = auth.lambda_handler(event_with("Bearer " + make_token()), None)
    statement = result["policyDocument"]["Statement"][0]
    assert statement["Effect"] == "Allow"
    assert statement["Resource"] == ARN
    assert result["principalId"] == "W001"
    assert result["context"] == {"walletId": "W001"}


@pytest.mark.parametrize(
    "token",
    [
        make_token(exp_offset=-60),               # hết hạn
        make_token(aud="other-api"),              # sai aud
        make_token(iss="someone-else"),           # sai iss
        make_token(secret="wrong-secret-0123456789abcdef-xyz"),  # sai chữ ký
        make_token(alg="HS512"),                  # sai thuật toán
        "not-a-jwt",                              # không phải JWT
    ],
)
def test_invalid_tokens_are_rejected(token):
    with pytest.raises(Exception, match="Unauthorized"):
        auth.lambda_handler(event_with("Bearer " + token), None)


def test_missing_header_rejected():
    with pytest.raises(Exception, match="Unauthorized"):
        auth.lambda_handler({"methodArn": ARN}, None)


def test_token_without_exp_rejected():
    claims = {"sub": "W001", "iss": auth.JWT_ISSUER, "aud": auth.JWT_AUDIENCE, "iat": int(time.time())}
    token = jwt.encode(claims, SECRET, algorithm="HS256")
    with pytest.raises(Exception, match="Unauthorized"):
        auth.lambda_handler(event_with("Bearer " + token), None)


def test_alg_none_rejected():
    claims = {"sub": "W001", "iss": auth.JWT_ISSUER, "aud": auth.JWT_AUDIENCE,
              "iat": int(time.time()), "exp": int(time.time()) + 900}
    token = jwt.encode(claims, None, algorithm="none")
    with pytest.raises(Exception, match="Unauthorized"):
        auth.lambda_handler(event_with("Bearer " + token), None)
