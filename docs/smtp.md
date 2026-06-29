# SMTP And Account Recovery

EdgeLink Manager supports email-based password reset and email-change confirmation only when SMTP is configured.

Default deployment state:

```text
SMTP_ENABLED=false
PUBLIC_PANEL_URL=https://panel.ulukman.top
```

When SMTP is disabled:

- The password reset page exists, but email delivery is unavailable.
- Email-change requests return `smtp_not_configured`.
- Use the server CLI for emergency recovery.

Required environment placeholders:

```text
SMTP_ENABLED=false
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM=
SMTP_TLS=true
PUBLIC_PANEL_URL=https://panel.ulukman.top
```

Gmail note:

- Gmail requires an App Password, not the normal Google account password.
- Create it manually in Google account security settings after enabling 2-Step Verification.
- Do not attempt to generate or store a Google App Password in git.
- The normal Google account password must never be used as the SMTP password.
- The SMTP password must never be committed.

Testing after credentials are added:

1. Add SMTP values only on the server `.env`.
2. Restart the backend container.
3. Open the login page and request password recovery for the admin account.
4. Confirm that the request returns a generic success message.
5. Confirm delivery in the mailbox.
6. Do not print or paste the SMTP password in reports or logs.

Emergency CLI password reset:

```bash
docker compose exec backend python -m app.cli reset-admin-password --email ulukm132@gmail.com
```

Non-interactive emergency mode:

```bash
NEW_ADMIN_PASSWORD='...' docker compose exec backend python -m app.cli reset-admin-password --email ulukm132@gmail.com --from-env
```

Warning: environment-based use may remain in shell history depending on shell usage.

Admin account distinction:

- Admin/login account: `ulukm132@gmail.com`
- Backup storage Google account: `ulukm1324@gmail.com`
- This distinction is private operational documentation and must be removed from any public export.
