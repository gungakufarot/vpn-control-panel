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
2. If the create form is collapsed, open `Новый клиент`.
3. Fill `Имя`.
4. Select `Тип`.
5. Optionally fill phone, Telegram, and email.
6. Click `Создать`.

Success means the client appears in the `Клиенты` table.

## Create A Site/Object

1. Open `Объекты`.
2. If the create form is collapsed, open `Новый объект`.
3. Select the client.
4. Fill `Название`.
5. Select object type.
6. Fill city and address/note if needed.
7. Click `Создать`.

Success means the object appears in the `Объекты` table.

## Create A Channel

1. Open `Каналы`.
2. If the create form is collapsed, open `Новый канал`.
3. Select the client.
4. Select the object.
5. Fill `Code`, for example `lab-wan1`.
6. Fill provider and line label if needed.
7. Click `Создать`.

Success means the channel appears in the `Каналы` table.

## Generate Router Install Command

1. Open `Подключение`.
2. Select the client.
3. Select the object.
4. Select the channel.
5. Fill router name if useful.
6. Choose expiry in hours.
7. Choose mode `Проверка без установки` for first lab checks, or `Реальная установка` only when you are ready to install the agent on the lab OpenWrt router.
8. Click `Создать`.
9. Copy the generated command shown on the page.

The command includes a one-time enrollment token. Treat it as a secret. Do not paste it into tickets or chat logs.

The same page shows installer links:

- `openwrt.sh`
- stable manifest
- healthcheck script
- uninstall script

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
2. If the create form is collapsed, open `Ручной профиль доступа`.
3. Fill `Название`.
4. Keep or set `Тип`.
5. Paste the profile URL into `Ссылка профиля`.
6. Click `Создать зашифрованный профиль`.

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

## Edit, Pause, Resume, Delete

The main lists are compact and show row actions directly in the table.

Available row actions:

- `Редактировать`: quick edit for the most important fields.
- `Пауза`: marks the row paused where supported.
- `Возобновить`: returns the row to an active/free/assigned state where supported.
- `Удалить`: safe soft-delete/status change, not destructive hard deletion.

Visible actions are available for clients, objects, channels, devices, provider accounts, and access profiles. Deleted devices and profiles are disabled/unassigned so history stays available.

## Admin Account

Open `ЛК админа` from the sidebar, or click the profile button in the top-right corner.

Use it to:

- Change the admin password.
- Change the admin email with a 6-digit confirmation code.
- Check whether SMTP/password reset is available.

Email change flow:

1. Open `ЛК админа`.
2. In `Сменить email`, enter the current password and the new email.
3. Click `Отправить 6-значный код`.
4. Open the email with subject `EdgeLink Manager email confirmation code` on the new address.
5. Enter the 6-digit code in `Код подтверждения`.
6. Click `Подтвердить смену email`.
7. After confirmation, sign in again with the new email.

## Watch Router Status

Open `Устройства`.

Useful fields:

- `Статус`: router/agent state.
- `Последняя связь`: last poll time.
- `Проверка`: last healthcheck result.
- `Задача`: last command/apply result.
- `Профиль`: assigned profile and masked URL.

Success means the router is visible and `Последняя связь` updates.

Status display notes:

- If the router has not reported in more than 5 minutes, the panel shows `нет связи` even if the stored database status is still active.
- `БД:` shows the raw stored status for comparison.
- Manual apply/readiness uses the effective visible status, so stale/offline devices are not treated as ready.

## Manual Apply Button

Open `Устройства` and use `Отправить профиль` only for the intended lab router after readiness checks pass.

The button remains disabled when safety gates are not satisfied. Common blockers:

- Router is not ready.
- Router has stale `Последняя связь` and is shown as `нет связи`.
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

## Backups And Restore

Open `Резервные копии`.

Available from the page:

- View backup readiness and latest snapshot.
- Create an encrypted backup now.
- Run a safe restore-test into a temporary database.
- Save backup display settings and retention targets.
- View backup history from the database.
- Copy server-side disaster recovery commands.

The browser does not download raw backup archives because a full system backup contains `.env` and the app master key. Use restic restore on the server with root-only permissions for full extraction.

Full system restore is intentionally not a one-click destructive action in the live panel. Use a clean/new server and the recovery plan shown on the page:

1. Run `scripts/bootstrap-server.sh` on the target server.
2. Restore the chosen restic snapshot into a root-only directory.
3. Restore `.env`, `secrets/app_master_key`, deploy config, and database dump.
4. Start services and verify health/login before any router apply.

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

Email address changes are confirmed with a 6-digit code sent to the new email. Password reset by email is operational.
