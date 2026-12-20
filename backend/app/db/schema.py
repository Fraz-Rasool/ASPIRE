from sqlalchemy import (
    Boolean, CheckConstraint, Column, DateTime, ForeignKey, Index, MetaData,
    String, Table, Uuid, text,
)
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData()
AUTH_REVISION = "91a0001"

users = Table(
    "users", metadata,
    Column("id", Uuid, primary_key=True),
    Column("email", String(254), nullable=False, unique=True),
    Column("full_name", String(120), nullable=False),
    Column("password_hash", String(60)),
    Column("verified_at", DateTime(timezone=True)),
    Column("is_active", Boolean, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("email = lower(email) AND email = btrim(email)", name="users_normalized_email"),
)
auth_sessions = Table(
    "auth_sessions", metadata,
    Column("id", Uuid, primary_key=True),
    Column("user_id", ForeignKey("users.id"), nullable=False),
    Column("digest", String(64), nullable=False, unique=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("last_activity_at", DateTime(timezone=True), nullable=False),
    Column("absolute_expires_at", DateTime(timezone=True), nullable=False),
    Column("revoked_at", DateTime(timezone=True)),
)
Index("auth_sessions_user_active", auth_sessions.c.user_id, postgresql_where=text("revoked_at IS NULL"))
email_tokens = Table(
    "email_action_tokens", metadata,
    Column("digest", String(64), primary_key=True),
    Column("user_id", ForeignKey("users.id"), nullable=False, index=True),
    Column("purpose", String(12), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False, index=True),
    Column("consumed_at", DateTime(timezone=True)),
    CheckConstraint("purpose IN ('email', 'recovery', 'reset')", name="email_action_purpose"),
)
attempts = Table(
    "auth_attempts", metadata,
    Column("subject", String(96), primary_key=True),
    Column("failures", JSONB, nullable=False),
    Column("locked_until", DateTime(timezone=True)),
    Column("updated_at", DateTime(timezone=True), nullable=False, index=True),
)
