from datetime import datetime, timedelta
from hashlib import sha256
import hmac
import secrets
from uuid import UUID

import bcrypt
import jwt
from starlette.concurrency import run_in_threadpool

from app.config import Settings


def new_secret():
    return secrets.token_urlsafe(32)


def digest(secret: str):
    return sha256(secret.encode()).hexdigest()


def subject(key: str, scope: str, value: str):
    return scope + ":" + hmac.digest(key.encode(), value.encode(), "sha256").hex()


async def password_hash(password: str):
    return (await run_in_threadpool(bcrypt.hashpw, password.encode(), bcrypt.gensalt(rounds=12))).decode()


async def password_matches(password: str, stored: str, dummy: str):
    raw = password.encode()
    if len(raw) > 72:
        await run_in_threadpool(bcrypt.checkpw, b"invalid-length", dummy.encode())
        return False
    try:
        return await run_in_threadpool(bcrypt.checkpw, raw, stored.encode())
    except ValueError:
        await run_in_threadpool(bcrypt.checkpw, raw, dummy.encode())
        return False


class AccessTokens:
    def __init__(self, settings: Settings):
        self.key = settings.jwt_signing_key.get_secret_value()
        self.issuer = settings.jwt_issuer
        self.audience = settings.jwt_audience

    def issue(self, user_id: UUID, session_id: UUID, now: datetime):
        return jwt.encode(
            {"sub": str(user_id), "sid": str(session_id), "iss": self.issuer,
             "aud": self.audience, "iat": now, "exp": now + timedelta(minutes=5)},
            self.key, algorithm="HS256", headers={"kid": "v1"},
        )

    def read(self, token: str, now: datetime):
        try:
            if jwt.get_unverified_header(token).get("kid") != "v1":
                return None
            claims = jwt.decode(
                token, self.key, algorithms=["HS256"], audience=self.audience, issuer=self.issuer,
                options={
                    "require": ["sub", "sid", "iss", "aud", "iat", "exp"], "strict_aud": True,
                    "verify_exp": False, "verify_iat": False,
                },
            )
            issued, deadline = claims["iat"], claims["exp"]
            if type(issued) is not int or type(deadline) is not int or not issued <= now.timestamp() < deadline:
                return None
            return UUID(claims["sub"]), UUID(claims["sid"])
        except (jwt.InvalidTokenError, TypeError, ValueError):
            return None
