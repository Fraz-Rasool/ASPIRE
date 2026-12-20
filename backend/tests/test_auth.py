import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import os
from uuid import uuid4

import bcrypt
from fastapi.testclient import TestClient
import psycopg
import pytest

from app.config import Settings
from app.main import create_app

PASSWORD = "ASPIRE-rehearsal-42"
NEW_PASSWORD = "Different-password-73"
BASE = "/api/auth/"


class Inbox:
    def __init__(self):
        self.mail = []

    async def send(self, email, purpose, proof):
        self.mail.append((email, purpose, proof))

    def last(self, email, purpose):
        return next(proof for address, kind, proof in reversed(self.mail)
                    if address == email and kind == purpose)


class Clock:
    def __init__(self):
        self.now = datetime.now(UTC)

    def __call__(self):
        return self.now

    def advance(self, **kwargs):
        self.now += timedelta(**kwargs)


@dataclass(repr=False)
class PrivateUrl:
    value: str


@pytest.fixture
def app_client(request):
    if not os.environ.get("ASPIRE_TEST_USE_DATABASE"):
        pytest.skip("Set ASPIRE_TEST_USE_DATABASE for a disposable migrated PostgreSQL database.")
    smtp = (
        {"smtp_host": "smtp.example.net", "smtp_security": "starttls", "smtp_sender": "mailer@example.net",
         "smtp_username": "mailer@example.net", "smtp_password": "test-only"}
        if getattr(request, "param", None) == "gmail" else {"smtp_host": "127.0.0.1"}
    )
    config = Settings(_env_file=None, aspire_environment="test", aspire_data_key="ab" * 32, aspire_dev_runner=True, **smtp)
    url = config.sqlalchemy_database_url.replace("+psycopg", "", 1)
    with psycopg.connect(url) as db:
        assert db.execute("SELECT current_database()").fetchone()[0].startswith("aspire_test")
    mail, clock = Inbox(), Clock()
    with TestClient(create_app(config, mail, clock), backend_options={"loop_factory": asyncio.SelectorEventLoop}) as client:
        client.headers["X-ASPIRE-BFF-Key"] = config.aspire_bff_key.get_secret_value()
        client.headers["X-ASPIRE-Client"] = f"2001:db8::{uuid4().hex[:4]}"
        yield client, mail, clock, PrivateUrl(url)


def post(client, path, body):
    return client.post(BASE + path, json=body)


def address():
    return f"aspire-{uuid4().hex}@example.com"


def register(client, email):
    return post(client, "register", {"email": email, "fullName": "Test Analyst", "password": PASSWORD})


def verified(client, mail):
    email = address()
    assert register(client, email).status_code == 201
    response = post(client, "confirm-link", {"token": mail.last(email, "email"), "purpose": "email"})
    assert response.status_code == 200
    return email, response.json()


def login(client, email, password=PASSWORD):
    return post(client, "login", {"email": email, "password": password})


def bearer(result):
    return {"Authorization": "Bearer " + result["accessToken"]}


def test_registration_persistence_and_restore(app_client):
    client, mail, _, url = app_client
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 200
    email = address()
    assert register(client, email.upper()).status_code == 201
    proof = mail.last(email, "email")
    assert register(client, email).status_code == 201
    assert len(mail.mail) == 1
    assert login(client, email).status_code == 401
    with psycopg.connect(url.value) as db:
        saved = db.execute("SELECT email, password_hash, verified_at FROM users WHERE email = %s", (email,)).fetchone()
        stored_proof = db.execute("SELECT digest FROM email_action_tokens WHERE user_id = (SELECT id FROM users WHERE email = %s)", (email,)).fetchone()[0]
        assert saved[0] == email and saved[2] is None
        assert saved[1] != PASSWORD and bcrypt.checkpw(PASSWORD.encode(), saved[1].encode())
        assert stored_proof != proof and len(stored_proof) == 64
    assert post(client, "confirm-link", {"token": proof, "purpose": "recovery"}).status_code == 410
    assert post(client, "confirm-link", {"token": proof, "purpose": "email"}).status_code == 200
    assert post(client, "confirm-link", {"token": proof, "purpose": "email"}).status_code == 410
    signed_in = login(client, email).json()
    exchanged = post(client, "exchange", {"credential": signed_in["credential"]}).json()
    assert exchanged["user"] == signed_in["user"]
    assert client.get(BASE + "me", headers=bearer(exchanged)).json()["user"] == signed_in["user"]
    changed = client.post(BASE + "profile", json={"fullName": "Updated Analyst"}, headers=bearer(exchanged))
    assert changed.json()["user"]["name"] == "Updated Analyst"
    assert post(client, "exchange", {"credential": signed_in["credential"]}).json()["user"]["name"] == "Updated Analyst"
    assert client.get(BASE + "me").status_code == 401
    assert client.get(BASE + "me", headers={"Authorization":"Bearer invalid"}).status_code == 401
    assert client.get(BASE + "me", headers={**bearer(exchanged), "Origin":"http://outside.example"}).status_code == 401
    assert client.get(BASE + "me", headers={**bearer(exchanged), "X-ASPIRE-BFF-Key":"wrong"}).status_code == 401
    assert post(client, "logout", {"credential": signed_in["credential"]}).status_code == 200
    assert client.get(BASE + "me", headers=bearer(exchanged)).status_code == 401
    assert post(client, "exchange", {"credential": signed_in["credential"]}).status_code == 401


def test_loopback_cannot_register_gmail_accounts(app_client):
    client, mail, _, _ = app_client
    reply = register(client, f"aspire{uuid4().hex}@gmail.com")
    assert reply.status_code == 503 and reply.json() == {"code": "mail_unconfigured"}
    assert not mail.mail


@pytest.mark.parametrize("app_client", ["gmail"], indirect=True)
def test_gmail_signup_requires_email_and_original_browser(app_client):
    client, mail, clock, _ = app_client
    assert register(client, address()).json() == {"code": "email_domain"}
    assert register(client, f"aspire{uuid4().hex}@gmail.com.example.net").status_code == 400

    one = f"aspire{uuid4().hex}@gmail.com"
    two = f"aspire{uuid4().hex}@gmail.com"
    first = register(client, one.upper())
    second = register(client, two)
    assert first.status_code == second.status_code == 201
    binding = first.json()["binding"]
    old_link = {"token": mail.last(one, "email"), "purpose": "email"}
    assert login(client, one).status_code == 401
    assert post(client, "confirm-link", old_link).json() == {"code": "verification_browser"}
    assert post(client, "confirm-link", {**old_link, "binding": second.json()["binding"]}).status_code == 409

    clock.advance(minutes=1)
    pending = post(client, "register", {"email": one, "fullName": "Mailbox Owner", "password": NEW_PASSWORD})
    current_binding = pending.json()["binding"]
    assert current_binding != binding
    assert post(client, "confirm-link", {**old_link, "binding": binding}).status_code == 410

    current = {"token": mail.last(one, "email"), "purpose": "email", "binding": current_binding}
    assert post(client, "confirm-link", current).status_code == 200
    assert post(client, "confirm-link", current).status_code == 410
    assert login(client, one, PASSWORD).status_code == 401
    assert login(client, one, NEW_PASSWORD).status_code == 200
    assert post(client, "confirm-link", {"token": mail.last(two, "email"), "purpose": "email",
                                        "binding": second.json()["binding"]}).status_code == 200
    assert login(client, two).status_code == 200


def test_idle_and_activity(app_client):
    client, mail, clock, _ = app_client
    _, result = verified(client, mail)
    clock.advance(minutes=59)
    exchanged = post(client, "exchange", {"credential": result["credential"]})
    assert exchanged.json()["expiresAt"] == result["expiresAt"]
    clock.advance(minutes=1)
    assert post(client, "exchange", {"credential": result["credential"]}).status_code == 401

    _, second = verified(client, mail)
    clock.advance(minutes=55)
    assert client.get(BASE + "me", headers=bearer(second)).status_code == 401
    refreshed = post(client, "exchange", {"credential": second["credential"]}).json()
    touched = client.post(BASE + "activity", json={}, headers=bearer(refreshed))
    assert touched.status_code == 200
    assert touched.json()["expiresAt"] == second["expiresAt"] + 55 * 60 * 1000
    clock.advance(minutes=59)
    assert post(client, "exchange", {"credential": second["credential"]}).status_code == 200
    clock.advance(minutes=1)
    assert post(client, "exchange", {"credential": second["credential"]}).status_code == 401


def test_exact_lockout(app_client):
    client, mail, clock, _ = app_client
    email, _ = verified(client, mail)
    for _ in range(4):
        assert login(client, email, "bad").status_code == 401
    clock.advance(minutes=9)
    last = login(client, email, "bad")
    assert last.status_code == 429 and last.headers["retry-after"] == "300"
    clock.advance(minutes=4, seconds=59)
    still_locked = login(client, email)
    assert still_locked.status_code == 429 and still_locked.headers["retry-after"] == "1"
    clock.advance(seconds=1)
    assert login(client, email).status_code == 200
    for _ in range(4):
        assert login(client, email, "bad").status_code == 401
    clock.advance(minutes=10)
    assert login(client, email, "bad").status_code == 401


def test_reset_grant_and_policy(app_client):
    client, mail, clock, _ = app_client
    email, original = verified(client, mail)
    assert post(client, "forgot-password", {"email": email}).status_code == 200
    proof = mail.last(email, "recovery")
    reply = post(client, "confirm-link", {"token": proof, "purpose":"recovery"})
    grant = reply.json()["credential"]
    assert post(client, "exchange", {"credential": grant}).status_code == 401
    assert post(client, "confirm-link", {"token": proof, "purpose":"recovery"}).status_code == 410
    assert post(client, "reset-password", {"credential":grant, "password":"A1" + "é" * 36}).status_code == 400
    assert post(client, "reset-password", {"credential":grant, "password": NEW_PASSWORD}).status_code == 200
    assert post(client, "reset-password", {"credential":grant, "password": NEW_PASSWORD}).status_code == 410
    assert client.get(BASE + "me", headers=bearer(original)).status_code == 401
    assert login(client, email, PASSWORD).status_code == 401
    assert login(client, email, NEW_PASSWORD).status_code == 200
    clock.advance(minutes=1)
    assert post(client, "forgot-password", {"email": email}).status_code == 200
    clock.advance(minutes=30)
    assert post(client, "confirm-link", {"token":mail.last(email, "recovery"), "purpose":"recovery"}).status_code == 410

    assert register(client, "not-an-email").status_code == 400
    assert post(client, "register", {"email":address(), "fullName":"Test Analyst", "password":"no-digit"}).status_code == 400
    unknown = address()
    assert post(client, "forgot-password", {"email":unknown}).status_code == 200
    assert all(item[0] != unknown for item in mail.mail)


def test_concurrent_attempts_and_one_time_confirmation(app_client):
    client, mail, _, _ = app_client
    email = address()
    assert register(client, email).status_code == 201
    proof = {"token": mail.last(email, "email"), "purpose": "email"}
    with ThreadPoolExecutor(max_workers=5) as workers:
        confirm = list(workers.map(lambda _: post(client, "confirm-link", proof).status_code, range(2)))
        assert sorted(confirm) == [200, 410]

        def invalid_attempt(i):
            return client.post(BASE + "login", json={"email": email, "password": "bad"},
                               headers={"X-ASPIRE-Client": f"192.0.2.{i + 1}"}).status_code

        statuses = list(workers.map(invalid_attempt, range(5)))
        assert sorted(statuses) == [401, 401, 401, 401, 429]
    assert login(client, email).status_code == 429
