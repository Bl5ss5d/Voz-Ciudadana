# QA report — Voz Ciudadana v0.10.0

## Verified in this environment

- Backend automated tests: **9 passed** (`pytest -q`).
- Python syntax compilation: passed (`python -m py_compile backend/main.py`).
- ZIP integrity: checked after packaging.
- Added regression coverage for password reset, admin proposal creation/closure, invalid duration, and admin-key enforcement.

## Added

- Email delivery through configurable SMTP; dev-only verification token remains gated by `VC_DEV_MODE=1`.
- Password reset request/complete flow with one-time, expiring token; generic response reduces email-account enumeration.
- Admin API endpoints to create proposals and close a started proposal, guarded by `VC_ADMIN_KEY` and logged to the audit chain.

## Not verified / not production-ready

- Android has not been connected to these endpoints, compiled, or exercised on a device.
- SMTP delivery not tested; no provider credentials supplied.
- No production hosting/domain/HTTPS configuration or deployment performed.
- Admin shared-key mechanism is for private development only; production needs proper admin identities/roles, rate limiting, managed secrets, and monitoring.
- SQLite is local MVP storage; no production DB, migrations, backup/restore test, or concurrent-load test.
- Email verification is not identity/citizenship verification; one vote per account is not one vote per person.
- No independent security/privacy/legal review.
