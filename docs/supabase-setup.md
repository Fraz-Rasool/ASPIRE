# Historical Supabase setup

Archived instructions for the former hosted runtime. This checkout no longer includes that client or mode. Use [the local application instructions](../README.md) for the active stack. Do not apply these steps to the local PostgreSQL application.

Use a dedicated development project. The local demo remains available through `npm run dev:mock`.

The hosted ASPIRE project uses South Asia (Mumbai). Supabase does not currently offer a Pakistan region. Mumbai is a nearby supported option. A project keeps its original region. A move to a different supported region would require creating a new project and migrating. [Supabase regions](https://supabase.com/docs/guides/platform/regions)

## Create the project

1. In the Supabase dashboard, choose the **ASPIRE** organization and **New project**.
2. Choose a development project name and keep the **Free** plan. Select **South Asia (Mumbai)** if it is available for the team in Pakistan. The existing project is named **ASPIRE**.
3. Use **Generate a password** or your password manager. Save the database password privately and click **Create new project**. ASPIRE's frontend does not use the database password.
4. Keep **Data API** off for the auth-only project. ASPIRE uses the separate Auth API. Wait for provisioning to finish.

## Configure authentication

1. Open **Authentication → Sign In / Providers → Email**. Enable email sign-in, allow new users to sign up, and keep **Confirm email** enabled.
2. Set the minimum password length to **8** and choose **letters and digits** for required characters. Keep the project rate limits enabled.
3. Under **Authentication → URL Configuration**, set the Site URL to `http://127.0.0.1:3000` and add `http://127.0.0.1:3000/auth/callback` to Redirect URLs. Add the exact HTTPS origin and callback when a frontend is deployed. [Supabase redirect URLs](https://supabase.com/docs/guides/auth/redirect-urls)
4. Keep the default email templates for the first hosted test. Open the link in the browser profile and device that requested it. [Supabase PKCE flow](https://supabase.com/docs/guides/auth/sessions/pkce-flow)

## Connect the local app

1. Open the project's **Connect** dialog or **Settings → API Keys**. Copy the Project URL and the **Publishable** key beginning with `sb_publishable_`. [Supabase key types](https://supabase.com/docs/guides/api/api-keys)
2. In `F:\ASPIRE`, copy `.env.example` to `.env.local` if the file is missing. Set `ASPIRE_AUTH_MODE=supabase` and `ASPIRE_APP_ORIGIN=http://127.0.0.1:3000`. Paste the Project URL into `NEXT_PUBLIC_SUPABASE_URL` and the Publishable key into `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`. Set `ASPIRE_SESSION_SECRET` to a new random value using the command in the [README](../README.md).
3. Stop any mock server on port 3000, start with `npm run dev:frontend`, and open [ASPIRE sign-in](http://127.0.0.1:3000/sign-in).

## Test account email

1. Use an authorized organization team inbox to register. Open the confirmation link in the same browser, then test sign-in, dashboard reload and sign-out. Repeat with the reset flow. The default service currently sends up to two auth emails per project per hour. [Supabase SMTP restrictions](https://supabase.com/docs/guides/auth/auth-smtp)
2. For delivery outside the organization, configure a verified sender with an SMTP provider approved by the project owner. In **Authentication → Emails → SMTP Settings**, enter the sender, host, port and provider credentials directly in Supabase. Test signup, resend and recovery using a permitted outside inbox. [Supabase custom SMTP setup](https://supabase.com/docs/guides/auth/auth-smtp)
3. Custom SMTP permits template edits on new Free projects. If cross-browser email links are needed, the [authentication decision](decisions/001-authentication.md) documents the optional token-hash templates. [Free template limits](https://supabase.com/changelog/46599-changes-to-email-template-customisation-on-free-tier)

## Account lockout before production

The SRS requires a five-minute account lockout after five failed attempts within ten minutes. The hosted Password Verification Attempt hook is available on Team and Enterprise. On a supported plan or a self-hosted Auth installation, apply the hook migration documented in the [authentication decision](decisions/001-authentication.md), activate the hook, and verify the threshold and cooldown. An equivalent provider-enforced design would also meet the requirement. The Free project can use standard Supabase rate limits for development. [Supabase Auth Hook availability](https://supabase.com/docs/guides/auth/auth-hooks)
