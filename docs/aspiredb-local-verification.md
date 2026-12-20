# ASPIRE development on aspiredb

## Start and verify an account

```powershell
Set-Location F:\ASPIRE
npm run dev
```

1. Wait for **ASPIRE PostgreSQL development is ready** and open [Register](http://127.0.0.1:3000/register).
2. With authenticated SMTP configured, register with the user's `@gmail.com` address. Open the verification link delivered to Gmail in the browser that registered the account, then select **Verify email**. If that browser is no longer available, register again and use the new link.
3. For local tests, use a fresh `@example.com` address. Open the [local inbox](http://127.0.0.1:55992/), enter the same address, use **Find latest message**, and open the verification link.
4. Sign in, save a scenario, and reopen it or run analysis. The local worker stores labeled synthetic analysis, so you can exercise results, Memory and reports.

### Enable Gmail delivery

Set the following keys in the ignored `backend/.env`. A Gmail sender that supports app passwords can use `smtp.gmail.com`, port `587`, and `starttls`. The sender and SMTP username should match the authenticated address or use a sender alias approved by the relay.

```dotenv
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_SENDER=
SMTP_USERNAME=
SMTP_PASSWORD=
```

From the backend directory, run `..venv\Scripts\python.exe -m app.services.mail` to check the relay login without sending an email. Restart `npm run dev` and repeat registration with a consenting Gmail recipient. For users on other computers, the verification email must link to their reachable HTTPS app origin. Configure that origin in both Next.js and FastAPI when deploying.

The SMTP gateway verifies control of the mailbox when the recipient completes the confirmation. ASPIRE keeps its PostgreSQL accounts, hashed passwords, and JWT-backed sessions. Gmail signup requires the original registration browser. Verification tokens are single-use, and a new accepted registration for a pending address invalidates earlier links and replaces the pending password. Existing verified accounts retain their sign-in credentials.

The Gmail policy was checked against PostgreSQL with two synthetic Gmail identities and a captured mail adapter. Edge also exercised the loopback mail mode for a test address and verified that Gmail signup reports a setup error while the relay is absent.

The live development launcher now uses authenticated Gmail SMTP and STARTTLS. A signup through Next.js sent a one-time verification link to a disposable alias of the sender's Gmail inbox. PostgreSQL held the account unverified and blocked sign-in before confirmation. Gmail delivered the message. The link was refused in a separate session, accepted in the original registration session, and refused when replayed. PostgreSQL recorded verification, and the account reopened the dashboard after logout and sign-in.

## Database and backend

- The supplied connection is stored only in the ignored `backend/.env` as `DB_CONNECTION`. The launcher checks PostgreSQL on `localhost:5432`, database `aspiredb`, and the Alembic head before starting FastAPI.
- FastAPI and the worker use the configured connection and select the restricted `aspire_local_app` role for their sessions. The supplied login is administrative, so the stored credential still has its original PostgreSQL privileges. Keep the file private.
- PgAdmin settings are host `localhost`, port `5432`, maintenance database `aspiredb`, and username `postgres`. Supply the password locally. Expand **Databases → aspiredb → Schemas → public → Tables** and refresh after applying migrations.
- For manual checks, from `backend` run `..venv\Scripts\python.exe -m app.check_development` and `..venv\Scripts\python.exe -m alembic current`. Readiness is available at [FastAPI readiness](http://127.0.0.1:8091/health/ready).

```sql
SELECT current_database(), inet_server_port();
SELECT version_num FROM public.alembic_version;
SELECT email, verified_at IS NOT NULL AS verified, created_at
FROM public.users ORDER BY created_at DESC;
SELECT title, status, updated_at FROM public.scenarios ORDER BY updated_at DESC;
SELECT status, fixture, created_at FROM public.analysis_runs ORDER BY created_at DESC;
```

## Changes applied

The Windows service accepted the supplied credentials. The database had no application tables before the migration. Alembic applied `91a0001`, `91b0001` and `91b0002` and the preflight confirmed PostgreSQL 19.0, `aspiredb.public` and the restricted role. The old mock process on port 3000 was stopped. The launcher no longer starts or connects to the port 55491 rehearsal cluster. The earlier database contents and historical evidence were preserved.

## Verification

- Edge registered and verified a synthetic account through the local inbox, restored the session, signed out, and completed password recovery. A restricted SQL connection confirmed verified user, session and consumed proof rows.
- A synthetic owner saved a scenario through the browser. The running FastAPI service authenticated the owner, reopened the stored scenario, completed a run through the worker and returned the stored result and matching PDF.
- The Edge business journey passed after the development routes had compiled. It exercised the authenticated WebSocket, durable results and Memory, the original scenario snapshot after an edit, exact-run PDF download, and denial for a second account. Earlier runs hit cold compile timeouts.
- Alembic schema check, 39 frontend unit tests, two backend unit tests, lint, TypeScript, formatting and production build passed. The eight backend tests that require a separately configured disposable database were skipped. The browser and API checks used only the supplied PostgreSQL target.
