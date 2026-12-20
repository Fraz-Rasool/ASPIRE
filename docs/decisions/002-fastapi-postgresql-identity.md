# ADR 002 — FastAPI identity and PostgreSQL sessions

## Current local decision, 20 December 2026

FastAPI is the sole persistent provider in this checkout. The local frontend no longer loads a hosted provider SDK, refresh middleware, provider settings or code exchange. Browser verification uses an explicit POST. Local source rollback is archived separately. ADR 001 remains historical for the hosted project. Its source inventory, tested restore, freeze or delta, owner reconciliation and release approval must precede any hosted cutover. No hosted data was changed.

## Original status

Approved target architecture for the Phase 9.1 migration. Phase 9.1A introduces the explicit FastAPI mode in an isolated environment. ADR 001 remains the operating reference for the existing hosted Supabase environment until an authorized cutover.

## Decision

Next.js keeps the same-origin browser boundary and stores an opaque credential in a host-only HttpOnly cookie. FastAPI stores only its digest and owns the authoritative session. The Next.js server uses a separate BFF key to exchange a valid credential for a five-minute JWT. Protected FastAPI operations validate the JWT and current session row. One provider is selected per environment. Provider failures do not switch to any other identity or business adapter.

The server owns the 60-minute idle deadline and absolute deadline. User interactions and explicit profile updates renew activity. Session reads and exchanges leave the deadline unchanged. Logout revokes the session. A successful verified password reset consumes a restricted grant and revokes active sessions for the account. Authorization for run subscriptions will use the same session boundary in Phase 9.1B.

A migration-specific database role owns schema changes. FastAPI uses a restricted runtime role. Current business storage and Supabase cutover remain outside this phase. Source access and account reconciliation require explicit approval.

[Backend setup and verification](../../backend/README.md) · [Execution plan](../plans/phase-9.1-postgresql-migration.md)
