import re
from typing import Literal
from urllib.parse import urlsplit

from pydantic import (
    AliasChoices,
    EmailStr,
    Field,
    SecretStr,
    TypeAdapter,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

LOOPBACK = {"localhost", "127.0.0.1", "::1"}


def psycopg_url(value: str):
    url = make_url(value)
    return url.set(drivername="postgresql+psycopg") if url.drivername == "postgresql" else url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True, populate_by_name=True
    )

    database_url: SecretStr = Field(validation_alias=AliasChoices("DB_CONNECTION", "DATABASE_URL"))
    aspire_db_role: str = ""
    jwt_signing_key: SecretStr
    aspire_bff_key: SecretStr
    jwt_issuer: str = "aspire-fastapi"
    jwt_audience: str = "aspire-api"
    aspire_public_origin: str = "http://127.0.0.1:3000"
    aspire_environment: Literal["development", "test", "production"] = "development"
    aspire_data_key: SecretStr | None = None
    aspire_dev_runner: bool = False
    aspire_orchestrator_url: str = ""
    aspire_orchestrator_key: SecretStr | None = None
    session_hours: int = Field(default=12, ge=1, le=168)
    verification_minutes: int = 1440
    recovery_minutes: int = 30
    reset_minutes: int = Field(default=15, ge=1, le=60)
    smtp_host: str = ""
    smtp_port: int = 1025
    smtp_sender: str = "aspire@example.test"
    smtp_security: Literal["local", "starttls", "tls"] = "local"
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")

    @property
    def sqlalchemy_database_url(self):
        return psycopg_url(self.database_url.get_secret_value()).render_as_string(hide_password=False)

    @property
    def gmail_delivery(self):
        return self.smtp_security in {"starttls", "tls"} and bool(
            self.smtp_host and self.smtp_username and self.smtp_password.get_secret_value()
        )

    @model_validator(mode="after")
    def validate_boundaries(self):
        origin = urlsplit(self.aspire_public_origin)
        loopback = origin.hostname in LOOPBACK
        if (
            origin.scheme != "https"
            and not (origin.scheme == "http" and loopback)
            or not origin.hostname
            or origin.username
            or origin.password
            or origin.path
            or origin.query
            or origin.fragment
            or (self.aspire_environment == "production" and origin.scheme != "https")
        ):
            raise ValueError("Use an exact HTTPS origin or a development loopback origin.")
        keys = (self.jwt_signing_key.get_secret_value(), self.aspire_bff_key.get_secret_value())
        if min(len(key.encode()) for key in keys) < 32 or keys[0] == keys[1]:
            raise ValueError("Configure separate JWT and BFF secrets of at least 32 bytes.")
        if min(self.session_hours, self.verification_minutes, self.recovery_minutes, self.reset_minutes) < 1:
            raise ValueError("Session and email lifetimes must be positive.")
        url = psycopg_url(self.database_url.get_secret_value())
        if url.drivername != "postgresql+psycopg" or not url.host:
            raise ValueError("Configure a TCP PostgreSQL URL using psycopg.")
        if (self.aspire_environment == "production" or url.host not in LOOPBACK) and url.query.get(
            "sslmode"
        ) != "verify-full":
            raise ValueError("Require verified TLS to PostgreSQL outside local development.")
        if self.aspire_data_key is not None:
            data = self.aspire_data_key.get_secret_value()
            if len(data) != 64 or any(c not in "0123456789abcdefABCDEF" for c in data):
                raise ValueError("Configure a 32-byte hexadecimal business data key.")
        if self.aspire_environment == "production" and self.aspire_db_role:
            raise ValueError("Use a restricted login directly in production.")
        if self.aspire_dev_runner and (
            self.aspire_environment == "production" or not loopback or url.host not in LOOPBACK
        ):
            raise ValueError("The fixture runner requires an isolated local environment.")
        if self.aspire_orchestrator_url or self.aspire_orchestrator_key:
            remote = urlsplit(self.aspire_orchestrator_url)
            secret = self.aspire_orchestrator_key.get_secret_value() if self.aspire_orchestrator_key else ""
            if (
                remote.port == 0
                or self.aspire_dev_runner
                or remote.scheme != "https"
                or not remote.hostname
                or remote.username is not None
                or remote.password is not None
                or remote.query
                or remote.fragment
                or remote.path not in ("", "/")
                or not self.aspire_data_key
                or len(secret) < 32
                or not secret.isascii()
                or not secret.isprintable()
                or secret.strip() != secret
                or secret in (*keys, self.aspire_data_key.get_secret_value())
            ):
                raise ValueError("Require an exclusive HTTPS runner and dedicated credential.")
        if (
            self.smtp_security == "local"
            and self.smtp_host
            and (self.smtp_host not in LOOPBACK or not loopback or self.aspire_environment == "production")
        ):
            raise ValueError("Plain SMTP is restricted to a local development mail sink.")
        if (self.smtp_username or self.smtp_password.get_secret_value()) and self.smtp_security == "local":
            raise ValueError("SMTP credentials require TLS.")
        if self.smtp_security != "local":
            if not self.gmail_delivery:
                raise ValueError("Configure an authenticated SMTP relay for Gmail signup.")
            TypeAdapter(EmailStr).validate_python(self.smtp_sender)
        if self.aspire_db_role and not re.fullmatch(r"[a-z_][a-z_0-9]{0,62}", self.aspire_db_role):
            raise ValueError("Invalid PostgreSQL application role.")
        return self
