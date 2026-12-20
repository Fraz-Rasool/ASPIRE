import argparse
import asyncio
from collections import OrderedDict
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import os
from threading import Thread
from uuid import uuid4

import jwt
import psycopg
import pytest
from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError

from app.config import Settings
from app.db.schema import users
from app.db.session import engine_for, selector_loop, sessions_for
from app.import_identities import run
from app.security.credentials import AccessTokens
from app.services.mail import MailUnavailable, SmtpMailer


def test_jwt_validates_claims_and_time(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://127.0.0.1/example")
    settings = Settings(_env_file=None, jwt_signing_key="j" * 48, aspire_bff_key="b" * 48)
    tokens = AccessTokens(settings)
    now = datetime.now(UTC)
    user, session = uuid4(), uuid4()
    token = tokens.issue(user, session, now)
    assert tokens.read(token, now) == (user, session)
    assert tokens.read(token, now + timedelta(minutes=5)) is None
    assert tokens.read(token, now - timedelta(seconds=2)) is None
    claims = jwt.decode(token, options={"verify_signature": False})
    bad = jwt.encode({**claims, "iss":"previous-provider"}, "j" * 48, algorithm="HS256", headers={"kid":"v1"})
    assert tokens.read(bad, now) is None
    bad = jwt.encode({**claims, "aud":"wrong"}, "j" * 48, algorithm="HS256", headers={"kid":"v1"})
    assert tokens.read(bad, now) is None
    bad = jwt.encode(claims, "x" * 48, algorithm="HS256", headers={"kid":"v1"})
    assert tokens.read(bad, now) is None


def test_smtp_callback_and_failure(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://127.0.0.1/example")
    settings = Settings(_env_file=None, jwt_signing_key="j" * 48, aspire_bff_key="b" * 48, smtp_host="127.0.0.1")
    recorded = []

    class TestSmtp:
        def __init__(self, host, port, timeout):
            assert host == "127.0.0.1" and timeout == 8

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def send_message(self, message):
            recorded.append(message)

    monkeypatch.setattr("app.services.mail.SMTP", TestSmtp)
    asyncio.run(SmtpMailer(settings).send("rehearsal@example.com", "recovery", "test-proof"))
    assert "?token=test-proof&type=recovery" in recorded[0].get_content()

    def disconnected(*args, **kwargs):
        raise OSError("test connection unavailable")

    monkeypatch.setattr("app.services.mail.SMTP", disconnected)
    with pytest.raises(MailUnavailable):
        asyncio.run(SmtpMailer(settings).send("rehearsal@example.com", "email", "test-proof"))


def test_local_inbox_limits_capture_to_test_addresses(monkeypatch):
    from app import dev_inbox

    monkeypatch.setattr(dev_inbox, "inbox", OrderedDict())
    smtp = dev_inbox.Inbox(("127.0.0.1", 0), None)
    message = EmailMessage()
    message.set_content(f"{dev_inbox.APP_ORIGIN}/auth/callback?token={'A' * 43}&type=email")
    try:
        assert smtp.process_message(None, "aspire@example.test", ["sample@gmail.com"], message.as_bytes()).startswith("550")
        assert smtp.process_message(None, "aspire@example.test", ["sample@example.com"], message.as_bytes()) is None
        assert list(dev_inbox.inbox) == ["sample@example.com"]
    finally:
        smtp.close()

    server = ThreadingHTTPServer(("127.0.0.1", 0), dev_inbox.Http)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
    host = {"Host": "127.0.0.1:55992"}
    try:
        connection.request("GET", "/", headers=host)
        response = connection.getresponse()
        assert response.status == 200 and b"@example.com" in response.read()
        connection.request("POST", "/", body="email=sample%40example.com", headers={
            **host, "Origin": "http://127.0.0.1:55992", "Content-Type": "application/x-www-form-urlencoded",
        })
        response = connection.getresponse()
        assert response.status == 200 and b"Open latest ASPIRE email link" in response.read()
    finally:
        connection.close()
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)


def test_import_and_transaction_rollback(tmp_path, capsys):
    if not os.environ.get("ASPIRE_TEST_USE_DATABASE"):
        pytest.skip("Requires a disposable migrated PostgreSQL test DB.")
    settings = Settings(_env_file=None)
    dsn = settings.sqlalchemy_database_url
    with psycopg.connect(dsn.replace("+psycopg", "")) as conn:
        assert conn.execute("SELECT current_database()").fetchone()[0].startswith("aspire_test")

    identity = uuid4()
    email = f"source-{identity.hex}@example.com"
    values = {"id":str(identity), "fullName":"Source Analyst", "email":email,
              "created_at":"2026-12-01T10:00:00Z", "verified_at":"2026-12-01T10:15:00Z", "is_active":True}
    source = tmp_path / "disposable.jsonl"
    source.write_text(json.dumps(values) + "\n", encoding="utf8")

    async def outcome():
        await run(argparse.Namespace(source=source, apply=False, verified_bcrypt_compatibility=False), settings)
        assert json.loads(capsys.readouterr().out)["reset_required"] == 1
        engine = engine_for(dsn)
        try:
            async with sessions_for(engine)() as db:
                async with db.begin():
                    assert await db.scalar(select(users.c.id).where(users.c.email == email)) is None
            await run(argparse.Namespace(source=source, apply=True, verified_bcrypt_compatibility=False), settings)
            assert json.loads(capsys.readouterr().out)["reset_required"] == 1
            await run(argparse.Namespace(source=source, apply=True, verified_bcrypt_compatibility=False), settings)
            assert json.loads(capsys.readouterr().out)["unchanged"] == 1
            async with sessions_for(engine)() as db:
                now = datetime.now(UTC)
                doomed_id = uuid4()
                with pytest.raises(IntegrityError):
                    async with db.begin():
                        await db.execute(insert(users).values(id=doomed_id, email=address(doomed_id),
                            full_name="Rollback Test", created_at=now, updated_at=now, is_active=True))
                        await db.execute(insert(users).values(id=uuid4(), email=email,
                            full_name="Conflict Test", created_at=now, updated_at=now, is_active=True))
                async with db.begin():
                    assert await db.scalar(select(users.c.id).where(users.c.id == doomed_id)) is None
                    row = (await db.execute(select(users).where(users.c.id == identity))).mappings().one()
                    assert row["password_hash"] is None and row["verified_at"] is not None
        finally:
            await engine.dispose()

    with asyncio.Runner(loop_factory=selector_loop) as runner:
        runner.run(outcome())


def address(identity):
    return f"rollback-{identity.hex}@example.com"
