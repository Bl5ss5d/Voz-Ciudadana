# Backend MVP — Voz Ciudadana

This API adds server-authoritative voting windows, account email verification, password hashing (PBKDF2-SHA256), signed one-hour session tokens, one vote per account/proposal enforced by a database primary key, results hidden until closing, and a tamper-evident hash-chained audit log.

## Run locally

```sh
python -m venv .venv
. .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
export VC_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export VC_DEV_MODE=1
uvicorn main:app --reload
```

Open `http://127.0.0.1:8000/docs`. In development, `/auth/register` returns a verification token; submit it to `/auth/verify?token=...`, then log in. Production MUST use `VC_DEV_MODE=0`, send verification links through a real mail provider, use HTTPS, managed secrets, backups, monitoring, rate limits, and a reviewed deployment.

## Important boundaries

- This is an MVP backend, not a production-ready election system and not connected to Congress.
- Email verification is **not** Spanish citizenship or identity verification. No DNI is collected or validated. The API does not enforce one vote per citizen, only one vote per account. A real citizen-voting launch requires a lawful, privacy-preserving identity provider and independent security/legal review.
- The API currently does not have admin endpoints for creating proposals. Add an authenticated, audited admin workflow before public deployment.
- SQLite is for local evaluation only; production needs a managed database, transactional deployment, rate limiting, abuse controls, operational monitoring and external audit-log anchoring.
- Never collect/store raw DNI numbers or passwords in plaintext. Do not use this MVP for binding public decisions.

## Added development workflows

- `POST /auth/password-reset/request` sends a reset link when SMTP is configured. Its response is intentionally identical for existing/non-existing addresses. Development mode exposes a one-time reset token for local tests only.
- `POST /auth/password-reset/complete` accepts the one-time token and a new 12+ character password.
- `POST /admin/proposals` creates a proposal; `POST /admin/proposals/{id}/close` closes a started proposal. Both require `X-Admin-Key` matching `VC_ADMIN_KEY`. **Never embed this key in the Android client**; this simple shared-key admin gate is for local/private evaluation only, not public production.
- SMTP settings are optional in development and required to deliver real mail. `VC_PUBLIC_BASE_URL` must be set to the HTTPS deployment URL when deployed.

For local testing, keep `VC_DEV_MODE=1` and set `VC_ADMIN_KEY` to a random value. Before any shared deployment, use a real admin identity/role system, database migrations, rate limiting, managed secrets, HTTPS, backup/restore drills, and external security review. Do not expose the admin key to users or ship it in the app.
