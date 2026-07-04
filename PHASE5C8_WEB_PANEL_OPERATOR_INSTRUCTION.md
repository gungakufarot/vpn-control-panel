# EdgeLink Manager Web Panel Operator Instruction

## Open The Panel

Open:

```text
https://panel.ulukman.top
```

Use the admin email currently configured in the system:

```text
ulukm132@gmail.com
```

## Password Reset By Email

The `Забыли пароль?` button is enabled and SMTP is configured.

1. Open `https://panel.ulukman.top`.
2. Enter the admin email.
3. Click `Забыли пароль?`.
4. Open the email with subject `EdgeLink Manager password reset`.
5. Click the reset link.
6. Enter the new password twice.
7. Click `Сохранить`.

Password requirements:

- Minimum 8 characters.
- Latin/ASCII characters only.
- At least one uppercase Latin letter.
- At least one lowercase Latin letter.
- At least one special character.
- Digits are allowed but not required.

Example shape only, not a password to use:

```text
Password!
```

If a reset link was shared or exposed, request a new reset email and use only the newest link. Reset links are one-time and time-limited.

## Server-Side Admin Reset

If email reset is unavailable, reset the admin password from the server:

```bash
ssh root@185.244.163.242
docker compose --project-directory /opt/vpn-control-panel -f /opt/vpn-control-panel/deploy/docker-compose.yml exec backend python -m app.cli reset-admin-password --email ulukm132@gmail.com
```

The command asks for the new password with hidden input and does not print the password or hash.

A temporary admin password was generated during recovery and stored only on the server:

```text
/root/edgelink-admin-temp-password.txt
```

Read it only from the server as root if still needed:

```bash
ssh root@185.244.163.242 'cat /root/edgelink-admin-temp-password.txt'
```

After login and password change, delete the temporary file:

```bash
ssh root@185.244.163.242 'rm -f /root/edgelink-admin-temp-password.txt'
```

## Create A Client

1. Open `Клиенты`.
2. Fill `Имя`.
3. Select `Тип`.
4. Optionally fill phone, Telegram, and email.
5. Click `Создать`.

Success means the client appears in the `Клиенты` table.

## Create A Site/Object

1. Open `Объекты`.
2. Select the client.
3. Fill `Название`.
4. Select object type.
5. Fill city and address/note if needed.
6. Click `Создать`.

Success means the object appears in the `Объекты` table.

## Create A Channel

1. Open `Каналы`.
2. Select the client.
3. Select the object.
4. Fill `Code`, for example `lab-wan1`.
5. Fill provider and line label if needed.
6. Click `Создать`.

Success means the channel appears in the `Каналы` table.

## Generate Router Install Command

1. Open `Подключение`.
2. Select the client.
3. Select the object.
4. Select the channel.
5. Choose expiry in hours.
6. Click `Создать`.
7. Copy the generated command shown on the page.

The command includes a one-time enrollment token. Treat it as a secret. Do not paste it into tickets or chat logs.

## Run The Command On OpenWrt

Run the generated command on the lab OpenWrt router shell.

Expected success signs:

- The install script completes without fatal errors.
- The router enrolls with the backend.
- The router appears in `Устройства`.
- `Последняя связь` starts updating after agent polling.

Do not run the generated command on a production router unless explicitly approved.

## Add A VPN/Profile URL

1. Open `Профили доступа`.
2. Fill `Название`.
3. Keep or set `Тип`.
4. Paste the profile URL into `Ссылка профиля`.
5. Click `Создать зашифрованный профиль`.

Success means the profile appears in the table with a masked URL. The raw URL should not be shown after saving.

## Bind Channel And Profile

Option A from `Каналы`:

1. Open `Каналы`.
2. Find the channel.
3. In `Назначить`, select the profile.

Option B from `Профили доступа`:

1. Open `Профили доступа`.
2. In the profile row, select the channel in `Назначить`.

Success means the channel row shows the assigned profile.

## Watch Router Status

Open `Устройства`.

Useful fields:

- `Статус`: router/agent state.
- `Последняя связь`: last poll time.
- `Проверка`: last healthcheck result.
- `Задача`: last command/apply result.
- `Профиль`: assigned profile and masked URL.

Success means the router is visible and `Последняя связь` updates.

## Manual Apply Button

Open `Устройства` and use `Отправить профиль` only for the intended lab router after readiness checks pass.

The button remains disabled when safety gates are not satisfied. Common blockers:

- Router is not ready.
- Channel is not assigned.
- Profile is not assigned.
- Encrypted URL is missing.
- Last healthcheck is not verified.
- Backup status is not ready.

Do not click apply for production routers without explicit approval.

## Watch Command Status

Open `Задачи`.

Success means command status reaches a completed/success state and the router row shows the updated last task/result.

Failure means the row shows failed/error status or a reason. Do not retry repeatedly; inspect the reason first.

## Health And Incidents

Open `Инциденты` to view open health issues.

Success means no open incidents for the lab flow after a verified healthcheck.

Failure means an incident remains open or the device row shows a failed health status.

## Lab Cleanup

For a lab-only test:

1. Stop using the enrollment command after it is used once.
2. Remove any temporary profile created only for the lab if it is not needed.
3. Leave production routers untouched.
4. Delete the temporary admin password file after the operator password is changed.

## Current Caveat

Email password reset is working through Gmail SMTP. If the SMTP App Password was pasted into chat or any log, revoke it in Google Account security settings, create a new App Password, update `/opt/vpn-control-panel/.env`, and restart backend.

The requested 6-digit code flow for confirming email address changes is not implemented in this deploy. Current password reset by email is operational.
