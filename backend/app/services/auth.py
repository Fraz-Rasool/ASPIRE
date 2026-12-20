from datetime import UTC, datetime, timedelta
from hmac import compare_digest
import logging
from math import ceil
from secrets import token_hex
from uuid import uuid4

from sqlalchemy import and_, delete, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db.schema import attempts, auth_sessions, email_tokens, users
from app.security.credentials import AccessTokens, digest, new_secret, password_hash, password_matches, subject
from app.services.mail import MailUnavailable

IDLE = timedelta(hours=1)
WINDOW = timedelta(minutes=10)
PAUSE = timedelta(minutes=5)
logger = logging.getLogger(__name__)


def utc_now():
    return datetime.now(UTC)


class AuthProblem(Exception):
    def __init__(self, status: int, code: str, retry_after: int | None = None):
        self.status = status
        self.code = code
        self.retry_after = retry_after


def unauthorized():
    return AuthProblem(401, "unauthorized")


def expired():
    return AuthProblem(410, "expired")


class AuthService:
    def __init__(self, db, settings, mailer, clock, dummy_hash):
        self.db = db
        self.settings = settings
        self.mailer = mailer
        self.clock = clock
        self.dummy_hash = dummy_hash
        self.tokens = AccessTokens(settings)

    async def row(self, query):
        return (await self.db.execute(query)).mappings().one_or_none()

    async def user_by_email(self, email: str):
        return await self.row(select(users).where(users.c.email == email).with_for_update())

    async def attempt(self, scope: str, value: str):
        key = subject(self.settings.aspire_bff_key.get_secret_value(), scope, value)
        await self.db.execute(pg_insert(attempts).values(
            subject=key, failures=[], updated_at=self.clock(),
        ).on_conflict_do_nothing())
        return await self.row(select(attempts).where(attempts.c.subject == key).with_for_update())

    async def record_attempt(self, row, now, maximum, window, pause):
        until = row["locked_until"]
        if until and until > now:
            return max(1, ceil((until - now).total_seconds()))
        failures = [] if until else [stamp for stamp in row["failures"] if stamp > (now - window).timestamp()]
        failures.append(now.timestamp())
        locked = len(failures) >= maximum
        await self.db.execute(update(attempts).where(attempts.c.subject == row["subject"]).values(
            failures=failures, locked_until=now + pause if locked else None, updated_at=now,
        ))
        return max(1, ceil(pause.total_seconds())) if locked else None

    async def login(self, email, password, client):
        result = None
        problem = None
        async with self.db.begin():
            source = await self.attempt("ip", client)
            now = self.clock()
            if source["locked_until"] and source["locked_until"] > now:
                problem = AuthProblem(429, "throttled", ceil((source["locked_until"] - now).total_seconds()))
            else:
                account = await self.attempt("account", email)
                user = await self.user_by_email(email)
                now = self.clock()
                until = account["locked_until"]
                if until and until > now:
                    problem = AuthProblem(429, "throttled", ceil((until - now).total_seconds()))
                else:
                    stored = user["password_hash"] if user and user["password_hash"] else self.dummy_hash
                    correct = await password_matches(password, stored, self.dummy_hash)
                    now = self.clock()
                    if correct and user and user["password_hash"] and user["verified_at"] and user["is_active"]:
                        await self.db.execute(delete(attempts).where(attempts.c.subject == account["subject"]))
                        result = await self.open_session(user, now)
                    else:
                        limit = await self.record_attempt(account, now, 5, WINDOW, PAUSE)
                        source_limit = await self.record_attempt(source, now, 40, WINDOW, PAUSE)
                        wait = max(filter(None, (limit, source_limit)), default=0)
                        problem = AuthProblem(429, "throttled", wait) if wait else AuthProblem(401, "credentials")
        if problem:
            raise problem
        return result

    async def issue_proof(self, user_id, purpose, now, minutes):
        proof = new_secret()
        await self.db.execute(insert(email_tokens).values(
            digest=digest(proof), user_id=user_id, purpose=purpose,
            created_at=now, expires_at=now + timedelta(minutes=minutes),
        ))
        return proof

    def signup_binding(self, user):
        key = self.settings.aspire_bff_key.get_secret_value()
        return subject(key, "signup", f"{user['id']}:{user['password_hash']}").removeprefix("signup:")

    def valid_signup_binding(self, user, binding):
        return bool(binding and user["password_hash"] and compare_digest(binding, self.signup_binding(user)))

    async def send_link(self, email, purpose, client, registration=None, binding=None):
        domain = email.rsplit("@", 1)[-1]
        if registration:
            if domain == "gmail.com" and not self.settings.gmail_delivery:
                raise AuthProblem(503, "mail_unconfigured")
            expected_domain = "gmail.com" if self.settings.gmail_delivery else "example.com"
            if domain != expected_domain:
                raise AuthProblem(400, "email_domain")
        if not self.settings.smtp_host:
            raise AuthProblem(503, "unavailable")
        if self.settings.smtp_security == "local" and domain != "example.com":
            return {}
        requires_binding = purpose == "email" and domain == "gmail.com"
        receipt = (
            {"binding": binding or token_hex(32), "maxAge": self.settings.verification_minutes * 60}
            if registration and requires_binding else {}
        )
        proof = None
        async with self.db.begin():
            source = await self.attempt("mailip", client)
            account = await self.attempt("mail-" + purpose, email)
            now = self.clock()
            if source["locked_until"] and source["locked_until"] > now:
                return receipt
            await self.record_attempt(source, now, 30, WINDOW, PAUSE)
            if account["locked_until"] and account["locked_until"] > now:
                return receipt
            await self.record_attempt(account, now, 1, timedelta(minutes=1), timedelta(minutes=1))
            user = await self.user_by_email(email)
            if registration and user is None:
                user = await self.row(pg_insert(users).values(
                    id=uuid4(), email=email, full_name=registration.fullName,
                    password_hash=await password_hash(registration.password), is_active=True,
                    created_at=now, updated_at=now,
                ).on_conflict_do_nothing(index_elements=[users.c.email]).returning(users))
            elif registration and requires_binding and user["is_active"] and not user["verified_at"]:
                user = await self.row(update(users).where(users.c.id == user["id"]).values(
                    full_name=registration.fullName, password_hash=await password_hash(registration.password),
                    updated_at=now,
                ).returning(users))
                await self.db.execute(update(email_tokens).where(
                    email_tokens.c.user_id == user["id"], email_tokens.c.purpose == "email",
                    email_tokens.c.consumed_at.is_(None),
                ).values(consumed_at=now))
            eligible = user and user["is_active"] and (
                (purpose == "email" and not user["verified_at"])
                or (purpose == "recovery" and user["verified_at"])
            )
            if requires_binding and eligible:
                if registration:
                    receipt = {"binding": self.signup_binding(user), "maxAge": self.settings.verification_minutes * 60}
                else:
                    eligible = self.valid_signup_binding(user, binding)
            if eligible:
                minutes = self.settings.verification_minutes if purpose == "email" else self.settings.recovery_minutes
                proof = await self.issue_proof(user["id"], purpose, now, minutes)
        if proof:
            try:
                await self.mailer.send(email, purpose, proof)
            except MailUnavailable:
                # Keep public responses uniform across existent and unknown addresses.
                logger.warning("auth_mail_delivery_failed purpose=%s", purpose)
        return receipt

    async def proof_user(self, proof, purpose):
        criterion = and_(email_tokens.c.digest == digest(proof), email_tokens.c.purpose == purpose)
        token = await self.row(select(email_tokens).where(criterion))
        if not token:
            raise expired()
        user = await self.row(select(users).where(users.c.id == token["user_id"]).with_for_update())
        token = await self.row(select(email_tokens).where(criterion).with_for_update())
        now = self.clock()
        if not user or not user["is_active"] or token["consumed_at"] or token["expires_at"] <= now:
            raise expired()
        return token, user, now

    async def consume(self, token, now):
        await self.db.execute(update(email_tokens).where(
            email_tokens.c.digest == token["digest"],
        ).values(consumed_at=now))

    async def confirm(self, proof, purpose, binding=None):
        async with self.db.begin():
            token, user, now = await self.proof_user(proof, purpose)
            if purpose == "email" and user["email"].endswith("@gmail.com"):
                if not self.settings.gmail_delivery or not self.valid_signup_binding(user, binding):
                    raise AuthProblem(409, "verification_browser")
            await self.consume(token, now)
            if purpose == "recovery" and user["verified_at"]:
                grant = await self.issue_proof(user["id"], "reset", now, self.settings.reset_minutes)
                return {"purpose": "recovery", "credential": grant, "maxAge": self.settings.reset_minutes * 60}
            if purpose != "email" or user["verified_at"]:
                raise expired()
            user = await self.row(update(users).where(users.c.id == user["id"]).values(
                verified_at=now, updated_at=now,
            ).returning(users))
            return {"purpose": "email", **(await self.open_session(user, now))}

    async def recovery(self, proof):
        async with self.db.begin():
            await self.proof_user(proof, "reset")
            return {"valid": True}

    async def reset(self, proof, password):
        encoded = await password_hash(password)
        async with self.db.begin():
            token, user, now = await self.proof_user(proof, "reset")
            await self.consume(token, now)
            await self.db.execute(update(users).where(users.c.id == user["id"]).values(
                password_hash=encoded, updated_at=now,
            ))
            await self.db.execute(update(auth_sessions).where(
                auth_sessions.c.user_id == user["id"], auth_sessions.c.revoked_at.is_(None),
            ).values(revoked_at=now))
            await self.db.execute(update(email_tokens).where(
                email_tokens.c.user_id == user["id"], email_tokens.c.consumed_at.is_(None),
                email_tokens.c.purpose.in_(["recovery", "reset"]),
            ).values(consumed_at=now))

    async def open_session(self, user, now):
        raw = new_secret()
        session = await self.row(insert(auth_sessions).values(
            id=uuid4(), user_id=user["id"], digest=digest(raw), created_at=now,
            last_activity_at=now, absolute_expires_at=now + timedelta(hours=self.settings.session_hours),
        ).returning(auth_sessions))
        return {
            **self.receipt(user, session), "credential": raw, "maxAge": self.settings.session_hours * 3600,
            "accessToken": self.tokens.issue(user["id"], session["id"], now),
        }

    def receipt(self, user, session):
        deadline = min(session["last_activity_at"] + IDLE, session["absolute_expires_at"])
        return {
            "user": {"id": str(user["id"]), "email": user["email"], "name": user["full_name"],
                     "emailVerified": user["verified_at"] is not None, "sessionId": str(session["id"])},
            "expiresAt": int(deadline.timestamp() * 1000),
        }

    async def identify(self, criterion, user_id=None, lock=False):
        initial = await self.row(select(auth_sessions).where(criterion))
        if not initial or (user_id is not None and initial["user_id"] != user_id):
            raise unauthorized()
        query = select(users).where(users.c.id == initial["user_id"])
        user = await self.row(query.with_for_update() if lock else query)
        query = select(auth_sessions).where(auth_sessions.c.id == initial["id"])
        session = await self.row(query.with_for_update() if lock else query)
        now = self.clock()
        if not user or not user["is_active"] or not user["verified_at"] or not session or session["revoked_at"]:
            raise unauthorized()
        if now >= min(session["last_activity_at"] + IDLE, session["absolute_expires_at"]):
            raise unauthorized()
        return user, session, now

    async def exchange(self, credential):
        async with self.db.begin():
            user, session, now = await self.identify(auth_sessions.c.digest == digest(credential))
            return {**self.receipt(user, session), "accessToken": self.tokens.issue(user["id"], session["id"], now)}

    async def protected(self, bearer, action="read", name=None):
        claims = self.tokens.read(bearer, self.clock())
        if not claims:
            raise unauthorized()
        async with self.db.begin():
            user, session, now = await self.identify(
                auth_sessions.c.id == claims[1], claims[0], lock=action != "read",
            )
            if action == "profile":
                user = await self.row(update(users).where(users.c.id == user["id"]).values(
                    full_name=name, updated_at=now,
                ).returning(users))
            if action in ("activity", "profile"):
                session = await self.row(update(auth_sessions).where(auth_sessions.c.id == session["id"]).values(
                    last_activity_at=max(now, session["last_activity_at"]),
                ).returning(auth_sessions))
            return self.receipt(user, session)

    async def logout(self, credential):
        async with self.db.begin():
            await self.db.execute(update(auth_sessions).where(
                auth_sessions.c.digest == digest(credential), auth_sessions.c.revoked_at.is_(None),
            ).values(revoked_at=self.clock()))
