# ADR 001 — Supabase identity and ASPIRE sessions

The target identity architecture is superseded by [ADR 002](002-fastapi-postgresql-identity.md). This record applies to the existing Supabase environment during rehearsal.

## Decision

Use Supabase Auth as the single identity provider. Next.js route handlers validate form requests and pass them through a server-side auth repository. Supabase owns credentials and bcrypt hashing. FastAPI remains the business API, owns its PostgreSQL business data and will accept validated Supabase-issued JWTs or issue an explicitly designed exchange token. Supabase's publishable key identifies the project. It provides no right to access ASPIRE business records.

Supabase SSR sessions are stored in server-set HttpOnly, SameSite=Lax cookies. HTTPS origins also use Secure cookies. Auth routes set private, no-store response headers, and route guards validate the identity server-side. The middleware refreshes provider cookies. Server authorization is checked separately from middleware.

The app's signed activity marker binds the user ID and provider session ID to a 60-minute deadline. The workspace records activity during continued use and shortly after a burst of input. Sessions that reach the deadline require sign-in even if a provider refresh token remains valid. The marker limits ASPIRE workspace access. The FastAPI integration must enforce idle expiry for protected API and WSS operations by using a server-owned session registry or an equivalent verified exchange. Do not treat JWT TTL or Supabase refresh inactivity alone as BR-3.

The recovery link creates a separate, signed ten-minute recovery window. It grants password updates for the matching identity and session, with no protected workspace access. An emailed token is used only after the person submits the callback page. Successful verification leads to sign-in, and successful password reset closes the recovery session and returns to sign-in.

## Configuration and integration

Enable Email/Password with Confirm email. Set the Site URL and allow the exact ASPIRE callback URL. Default Supabase emails work through a server-side PKCE exchange. Sign-up, resend and recovery store a verifier in an HttpOnly cookie. The exchange requires the browser profile that started the request and uses the SDK's recovery marker to choose the recovery session. See the [hosted setup guide](../supabase-setup.md). [Supabase PKCE flow](https://supabase.com/docs/guides/auth/sessions/pkce-flow)

For cross-browser links using custom SMTP, configure these token-hash templates.

```text
Signup confirmation: {{ .RedirectTo }}?token_hash={{ .TokenHash }}&type=email
Password recovery:   {{ .RedirectTo }}?token_hash={{ .TokenHash }}&type=recovery
```

ASPIRE sends `<origin>/auth/callback` as the redirect destination. Set an authorized SMTP service, provider email link expiration and suitable mail quotas. Use test accounts and approved email addresses for validation. Suppress query strings from callback access logs, since they contain one-time tokens. The app uses `Referrer-Policy: no-referrer`.

Set the provider minimum to eight characters and select the letters and digits character set. If configuring through the Management API, use `abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ:0123456789`. ASPIRE uses the same A–Z/a–z and 0–9 groups for its password checklist and server validation. [Provider config reference](https://supabase.com/docs/reference/api/v1-update-auth-service-config)

Apply `docs/archive/202612050001_password_verification_hook.sql` to the authorized Supabase Auth database and configure **Password Verification Attempt** to call `pg-functions://postgres/public/aspire_password_verification_attempt`. The hook keeps durable account-level counters and implements a five-minute pause after five failures within ten minutes. A hosted project must have a plan that supports the hook, or use an equivalent managed enforcement layer. Provider hook rejections use the generic credential error. Provider quota errors use generic rate-limit feedback. Keep provider quotas enabled for unknown addresses and abuse across multiple accounts. Confirm both controls with direct calls on an authorized test project. [Supported auth hooks](https://supabase.com/docs/guides/auth/auth-hooks) · [Password verification hook](https://supabase.com/docs/guides/auth/auth-hooks/password-verification-hook) · [Provider rate limits](https://supabase.com/docs/guides/auth/rate-limits)

For API-1 and API-2, provide compatibility handlers or a coordinated API revision. The handlers should delegate to the same Supabase project, speak the documented SRS path contracts and return only the necessary data to each caller. A verified Supabase subject maps to the FastAPI user record. FastAPI must validate signature, expected issuer, expected audience and expiry using the configured provider key set, resolve the application session and enforce ownership. Preserve the SRS data encryption and agent isolation controls. Local mock sessions are in-memory, loopback-only demos and are rejected in production mode.

## Release evidence

Exercise sign-up and email delivery, old and new token handling, refresh and expiration, session restoration, signed expiry, provider lockout and recovery, duplicate registration privacy, password requirements, FastAPI and WSS authorization, and logout across actual deployment environments. Real credentials and FastAPI are separate integration dependencies. [Supabase SSR setup](https://supabase.com/docs/guides/auth/server-side/creating-a-client) · [Supabase sessions](https://supabase.com/docs/guides/auth/sessions)

Email confirmation now establishes a signed ASPIRE activity session and opens the workspace after provider verification. Password recovery remains a separate restricted session. Sign-out clears the activity markers and opens the public landing page by document navigation. The landing page reads the active server session and presents a workspace link for signed-in visitors. The browser revalidates a workspace page restored from its back-forward cache.
