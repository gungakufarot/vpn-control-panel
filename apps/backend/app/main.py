from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import os
import re
import secrets as py_secrets
import shutil
import smtplib
import subprocess
import time
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlsplit, urlunsplit

import bcrypt
import httpx
import psycopg
import redis
from cryptography.fernet import Fernet, InvalidToken
from fastapi import Body, Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from psycopg import sql
from psycopg.rows import dict_row
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "edgelink-manager"
    app_version: str = "0.5.1-observation"
    phase: str = "5C.4"
    database_url: str
    redis_url: str
    cors_origins: str = ""
    session_cookie_name: str = "vcp_session"
    session_cookie_domain: str | None = None
    session_cookie_secure: bool = True
    app_master_key_path: str = "/run/app-secrets/app_master_key"
    admin_email: str | None = None
    admin_password: str | None = None
    backup_rclone_remote: str = ""
    backup_restic_path: str = "control-panel-backups"
    backup_restic_repository: str = ""
    restic_password: str | None = None
    smtp_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_tls: bool = True
    public_api_url: str = "https://api.example-control.test"
    public_panel_url: str = "https://panel.example-control.test"
    install_base_url: str = "https://install.example-control.test"
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    telegram_relay_url: str = ""
    telegram_relay_token: str = ""
    telegram_relay_socket: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
fernet: Fernet | None = None
master_key_fingerprint: str | None = None
recovery_mode = False


def parse_cors_origins(raw: str) -> list[str]:
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def now_utc() -> datetime:
    return datetime.now(UTC)


def get_conn() -> psycopg.Connection[Any]:
    return psycopg.connect(settings.database_url, row_factory=dict_row)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def email_change_code_hash(user_id: str, code: str) -> str:
    return hash_token(f"email-change:{user_id}:{code}")


def hash_password(raw: str) -> str:
    return bcrypt.hashpw(raw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(raw: str, hashed: str) -> bool:
    return bcrypt.checkpw(raw.encode("utf-8"), hashed.encode("utf-8"))


def mask_secret(raw: str) -> str:
    if not raw:
        return "*** len=0"
    if "://" in raw:
        scheme = raw.split("://", 1)[0]
        return f"{scheme}://*** len={len(raw)}"
    if len(raw) <= 8:
        return f"*** len={len(raw)}"
    return f"{raw[:4]}***{raw[-2:]} len={len(raw)}"


def sanitize_value(value: Any) -> Any:
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for key, item in value.items():
            normalized = str(key).lower()
            if any(secret_key in normalized for secret_key in ("token", "api_key", "url_b64", "connection_url", "old_url", "new_url", "raw_url")):
                sanitized[key] = "***"
            else:
                sanitized[key] = sanitize_value(item)
        return sanitized
    if isinstance(value, list):
        return [sanitize_value(item) for item in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, str) and any(value.startswith(f"{scheme}://") for scheme in ("vless", "trojan", "ss", "hysteria2")):
        return mask_secret(value)
    return value


def is_allowed_vpn_url(raw: str) -> bool:
    return any(raw.startswith(f"{scheme}://") for scheme in ("vless", "trojan", "ss", "hysteria2"))


def int_or_none(value: Any) -> int | None:
    try:
        return int(value) if value not in {None, ""} else None
    except (TypeError, ValueError):
        return None


def smtp_configured() -> bool:
    return bool(settings.smtp_enabled and settings.smtp_host and settings.smtp_from)


def validate_password_strength(password: str) -> list[str]:
    errors: list[str] = []
    password = password or ""
    if len(password) < 8:
        errors.append("min_length_8")
    if any(ord(ch) < 33 or ord(ch) > 126 for ch in password):
        errors.append("latin_ascii_only")
    if not any("a" <= ch <= "z" for ch in password):
        errors.append("need_lower_latin")
    if not any("A" <= ch <= "Z" for ch in password):
        errors.append("need_upper_latin")
    if not any(33 <= ord(ch) <= 126 and not ch.isalnum() for ch in password):
        errors.append("need_special_character")
    return errors


def send_email(to_email: str, subject: str, body: str) -> None:
    if not smtp_configured():
        raise RuntimeError("smtp_not_configured")
    message = f"From: {settings.smtp_from}\r\nTo: {to_email}\r\nSubject: {subject}\r\n\r\n{body}"
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as client:
        if settings.smtp_tls:
            client.starttls()
        if settings.smtp_user:
            client.login(settings.smtp_user, settings.smtp_password)
        client.sendmail(settings.smtp_from, [to_email], message.encode("utf-8"))


def invalidate_user_sessions(user_id: str, keep_token: str | None = None) -> None:
    if keep_token:
        execute("delete from user_sessions where user_id = %s and token_hash <> %s", (user_id, hash_token(keep_token)))
    else:
        execute("delete from user_sessions where user_id = %s", (user_id,))


def read_backup_timer_status() -> dict[str, Any]:
    path = Path("/app/runtime/backup-timer-status.json")
    if not path.exists():
        return {"enabled": False, "status": "unknown"}
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {"enabled": False, "status": "unreadable"}
    return sanitize_value(data)


def read_restore_test_status() -> dict[str, Any]:
    path = Path("/app/runtime/backup-restore-test-status.json")
    if not path.exists():
        return {"status": "not_run"}
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {"status": "unreadable"}
    return sanitize_value(data)


def ensure_master_key() -> tuple[Fernet, str]:
    key_path = Path(settings.app_master_key_path)
    key_path.parent.mkdir(parents=True, exist_ok=True)
    if key_path.exists():
        key = key_path.read_bytes().strip()
    else:
        key = Fernet.generate_key()
        key_path.write_bytes(key + b"\n")
        os.chmod(key_path, 0o600)
    if key_path.stat().st_mode & 0o777 != 0o600:
        os.chmod(key_path, 0o600)
    fingerprint = hashlib.sha256(key).hexdigest()[:24]
    return Fernet(key), fingerprint


def encrypt_secret(raw: str) -> str:
    if recovery_mode or not fernet:
        raise HTTPException(status_code=503, detail="secret_storage_recovery_mode")
    return fernet.encrypt(raw.encode("utf-8")).decode("utf-8")


def decrypt_secret(encrypted: str) -> str:
    if recovery_mode or not fernet:
        raise HTTPException(status_code=503, detail="secret_storage_recovery_mode")
    try:
        return fernet.decrypt(encrypted.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise HTTPException(status_code=503, detail="secret_decrypt_failed") from exc


def query_one(sql: str, params: Iterable[Any] = ()) -> dict[str, Any] | None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, tuple(params))
            return cur.fetchone()


def query_all(sql: str, params: Iterable[Any] = ()) -> list[dict[str, Any]]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, tuple(params))
            return list(cur.fetchall())


def execute_one(sql: str, params: Iterable[Any] = ()) -> dict[str, Any] | None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, tuple(params))
            row = cur.fetchone()
        conn.commit()
    return row


def execute(sql: str, params: Iterable[Any] = ()) -> None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, tuple(params))
        conn.commit()


def apply_migrations() -> None:
    migrations_dir = Path("/app/migrations")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "create table if not exists schema_migrations "
                "(version text primary key, applied_at timestamptz not null default now())"
            )
            for migration in sorted(migrations_dir.glob("*.sql")):
                version = migration.name
                cur.execute("select 1 from schema_migrations where version = %s", (version,))
                if cur.fetchone():
                    continue
                cur.execute(migration.read_text())
                cur.execute("insert into schema_migrations(version) values (%s)", (version,))
        conn.commit()


def get_setting(key: str) -> str | None:
    row = query_one("select value from system_settings where key = %s", (key,))
    return row["value"] if row else None


def set_setting(key: str, value: str) -> None:
    execute(
        "insert into system_settings(key, value) values (%s, %s) "
        "on conflict (key) do update set value = excluded.value, updated_at = now()",
        (key, value),
    )


def get_int_setting(key: str, default: int) -> int:
    value = get_setting(key)
    try:
        return int(value) if value not in {None, ""} else default
    except (TypeError, ValueError):
        return default


def get_bool_setting(key: str, default: bool) -> bool:
    value = get_setting(key)
    if value is None:
        return default
    return str(value).lower() in {"1", "true", "yes", "on"}


def initialize_installation() -> None:
    global recovery_mode
    stored_fingerprint = get_setting("app_master_key_fingerprint")
    initialized_at = get_setting("initialized_at")
    if stored_fingerprint and stored_fingerprint != master_key_fingerprint:
        recovery_mode = True
        return
    if not stored_fingerprint:
        set_setting("app_master_key_fingerprint", master_key_fingerprint or "unknown")
    if not get_setting("installation_id"):
        set_setting("installation_id", str(uuid.uuid4()))
    if not initialized_at:
        set_setting("initialized_at", now_utc().isoformat())


def initialize_secret_storage(require_existing_key: bool = True) -> dict[str, Any]:
    global fernet, master_key_fingerprint, recovery_mode
    try:
        if require_existing_key:
            key_path = Path(settings.app_master_key_path)
            if not key_path.exists():
                raise HTTPException(status_code=503, detail="secret_storage_unavailable")
            key = key_path.read_bytes().strip()
            if not key:
                raise HTTPException(status_code=503, detail="secret_storage_unavailable")
            initialized = Fernet(key)
            fingerprint = hashlib.sha256(key).hexdigest()[:24]
        else:
            initialized, fingerprint = ensure_master_key()
        stored_fingerprint = get_setting("app_master_key_fingerprint")
        fernet = initialized
        master_key_fingerprint = fingerprint
        if stored_fingerprint and stored_fingerprint != fingerprint:
            recovery_mode = True
            raise HTTPException(status_code=503, detail="secret_storage_recovery_mode")
        recovery_mode = False
        return {"ready": True, "master_key_fingerprint_present": bool(fingerprint), "recovery_mode": False}
    except HTTPException:
        raise
    except (OSError, ValueError) as exc:
        recovery_mode = True
        raise HTTPException(status_code=503, detail="secret_storage_unavailable") from exc


def ensure_admin_user() -> None:
    if not settings.admin_email or not settings.admin_password:
        return
    row = query_one("select id from users where lower(email) = lower(%s)", (settings.admin_email,))
    if row:
        return
    execute(
        "insert into users(email, password_hash, role, status) values (%s, %s, 'admin', 'active')",
        (settings.admin_email, hash_password(settings.admin_password)),
    )


def audit_log(
    action: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    actor_id: str | None = None,
    ip_address: str | None = None,
) -> None:
    safe_metadata = sanitize_value(metadata or {})
    safe_ip_address = None
    if ip_address:
        try:
            safe_ip_address = str(ipaddress.ip_address(str(ip_address)))
        except ValueError:
            safe_ip_address = None
    execute(
        "insert into audit_logs(actor_id, action, entity_type, entity_id, metadata_json, ip_address) "
        "values (%s, %s, %s, %s, %s::jsonb, %s)",
        (actor_id, action, entity_type, entity_id, json.dumps(safe_metadata), safe_ip_address),
    )


@asynccontextmanager
async def lifespan(_: FastAPI):
    global fernet, master_key_fingerprint
    fernet, master_key_fingerprint = ensure_master_key()
    apply_migrations()
    initialize_installation()
    ensure_admin_user()
    yield


app = FastAPI(title="EdgeLink Manager", version=settings.app_version, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=parse_cors_origins(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


AUTH_MESSAGES = {
    "invalid_credentials": "Неверный логин или пароль",
    "invalid_request": "Некорректный запрос",
    "server_error": "Ошибка сервера",
    "password_repeat_mismatch": "Пароли не совпадают",
    "password_policy_failed": "Пароль должен быть минимум 8 символов: латиница, одна заглавная, одна строчная и один спецсимвол.",
    "invalid_or_expired_token": "Ссылка восстановления недействительна или устарела",
    "smtp_not_configured": "Восстановление через email пока не настроено. Используйте серверный admin reset.",
}


def auth_json_response(status_code: int, error: str, message: str | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"ok": False, "error": error, "message": message or AUTH_MESSAGES.get(error, AUTH_MESSAGES["server_error"])},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> Response:
    if request.url.path.startswith("/api/auth/"):
        return auth_json_response(status.HTTP_400_BAD_REQUEST, "invalid_request")
    return await request_validation_exception_handler(request, exc)


@app.middleware("http")
async def auth_json_error_middleware(request: Request, call_next: Any) -> Response:
    try:
        return await call_next(request)
    except Exception:
        if request.url.path.startswith("/api/auth/"):
            return auth_json_response(status.HTTP_500_INTERNAL_SERVER_ERROR, "server_error")
        raise


class RouterAuditPayload(BaseModel):
    router_id: str | None = None
    hostname: str | None = None
    model: str | None = None
    openwrt_version: str | None = None
    podkop_status: str | None = None
    external_ip: str | None = None
    checks: dict[str, Any] = Field(default_factory=dict)


def check_database() -> tuple[str, str | None]:
    try:
        with psycopg.connect(settings.database_url, connect_timeout=3) as conn:
            with conn.cursor() as cur:
                cur.execute("select 1")
                cur.fetchone()
        return "ok", None
    except Exception as exc:  # pragma: no cover - operational diagnostics
        return "error", exc.__class__.__name__


def check_redis() -> tuple[str, str | None]:
    try:
        client = redis.from_url(
            settings.redis_url,
            socket_connect_timeout=3,
            socket_timeout=3,
            decode_responses=True,
        )
        client.ping()
        return "ok", None
    except Exception as exc:  # pragma: no cover - operational diagnostics
        return "error", exc.__class__.__name__


def require_user(request: Request) -> dict[str, Any]:
    token = request.cookies.get(settings.session_cookie_name)
    auth_header = request.headers.get("authorization", "")
    if not token and auth_header.lower().startswith("bearer "):
        token = auth_header.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="not_authenticated")
    token_hash = hash_token(token)
    row = query_one(
        "select u.id, u.email, u.role, u.status from user_sessions s "
        "join users u on u.id = s.user_id "
        "where s.token_hash = %s and s.expires_at > now() and u.status = 'active'",
        (token_hash,),
    )
    if not row:
        raise HTTPException(status_code=401, detail="invalid_session")
    return row


def require_admin(user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="admin_required")
    return user


def set_session_cookie(response: Response, token: str) -> None:
    kwargs: dict[str, Any] = {
        "key": settings.session_cookie_name,
        "value": token,
        "httponly": True,
        "secure": settings.session_cookie_secure,
        "samesite": "lax",
        "max_age": 60 * 60 * 24 * 7,
        "path": "/",
    }
    if settings.session_cookie_domain:
        kwargs["domain"] = settings.session_cookie_domain
    response.set_cookie(**kwargs)


def clear_session_cookie(response: Response) -> None:
    kwargs: dict[str, Any] = {"key": settings.session_cookie_name, "path": "/"}
    if settings.session_cookie_domain:
        kwargs["domain"] = settings.session_cookie_domain
    response.delete_cookie(**kwargs)


def allowed_fields(data: dict[str, Any], fields: set[str]) -> dict[str, Any]:
    return {key: value for key, value in data.items() if key in fields}


def insert_row(table: str, data: dict[str, Any]) -> dict[str, Any]:
    if not data:
        raise HTTPException(status_code=400, detail="empty_payload")
    columns = list(data.keys())
    placeholders = ", ".join(["%s"] * len(columns))
    sql = f"insert into {table} ({', '.join(columns)}) values ({placeholders}) returning *"
    row = execute_one(sql, [data[column] for column in columns])
    if not row:
        raise HTTPException(status_code=500, detail="insert_failed")
    return row


def update_row(table: str, row_id: str, data: dict[str, Any]) -> dict[str, Any]:
    if not data:
        raise HTTPException(status_code=400, detail="empty_payload")
    columns = list(data.keys())
    assignments = ", ".join([f"{column} = %s" for column in columns])
    sql = f"update {table} set {assignments}, updated_at = now() where id = %s returning *"
    row = execute_one(sql, [data[column] for column in columns] + [row_id])
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    return row


def normalize_client_contacts(raw_contacts: Any) -> list[dict[str, Any]]:
    if raw_contacts is None:
        return []
    if not isinstance(raw_contacts, list):
        raise HTTPException(status_code=400, detail="contacts_must_be_list")
    contacts: list[dict[str, Any]] = []
    for index, item in enumerate(raw_contacts):
        if not isinstance(item, dict):
            continue
        value = str(item.get("value") or "").strip()
        if not value:
            continue
        label = str(item.get("label") or "Связь").strip()[:80] or "Связь"
        contacts.append({"label": label, "value": value[:500], "sort_order": int_or_none(item.get("sort_order")) or (index + 1) * 10})
    return contacts


def replace_client_contacts(client_id: str, raw_contacts: Any) -> list[dict[str, Any]]:
    contacts = normalize_client_contacts(raw_contacts)
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("delete from client_contacts where client_id = %s", (client_id,))
            rows: list[dict[str, Any]] = []
            for contact in contacts:
                cur.execute(
                    "insert into client_contacts(client_id, label, value, sort_order) values (%s, %s, %s, %s) returning *",
                    (client_id, contact["label"], contact["value"], contact["sort_order"]),
                )
                row = cur.fetchone()
                if row:
                    rows.append(row)
        conn.commit()
    return rows


def contacts_by_client_id() -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in query_all("select * from client_contacts order by client_id, sort_order asc, created_at asc"):
        grouped.setdefault(str(row["client_id"]), []).append(row)
    return grouped


def normalize_client_data(data: dict[str, Any]) -> dict[str, Any]:
    for field in ("service_start_date", "service_end_date"):
        if data.get(field) == "":
            data[field] = None
    if data.get("service_indefinite") is True:
        data["service_end_date"] = None
    return data


def hard_delete_router_scope(cur: Any, where_sql: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
    router_scope = f"select id from routers where {where_sql}"
    cur.execute(f"delete from enrollment_tokens where router_id in ({router_scope})", params)
    cur.execute(f"delete from commands where router_id in ({router_scope})", params)
    cur.execute(f"delete from automation_locks where router_id in ({router_scope})", params)
    cur.execute(f"delete from automation_counter_resets where router_id in ({router_scope})", params)
    cur.execute(f"delete from automation_actions where router_id in ({router_scope})", params)
    cur.execute(f"delete from automation_decisions where router_id in ({router_scope})", params)
    cur.execute(f"delete from incidents where router_id in ({router_scope})", params)
    cur.execute(f"delete from router_channel_bindings where router_id in ({router_scope})", params)
    cur.execute(f"delete from routers where {where_sql} returning *", params)
    return list(cur.fetchall())


def hard_delete_channel_scope(cur: Any, where_sql: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
    channel_scope = f"select id from internet_channels where {where_sql}"
    cur.execute(
        f"update vpn_configs set assigned_internet_channel_id = null, "
        f"status = case when status = 'assigned' then 'free' else status end, updated_at = now() "
        f"where assigned_internet_channel_id in ({channel_scope})",
        params,
    )
    cur.execute(f"delete from enrollment_tokens where internet_channel_id in ({channel_scope})", params)
    cur.execute(f"delete from commands where internet_channel_id in ({channel_scope})", params)
    cur.execute(f"delete from automation_locks where internet_channel_id in ({channel_scope})", params)
    cur.execute(f"delete from automation_counter_resets where internet_channel_id in ({channel_scope})", params)
    cur.execute(f"delete from automation_actions where internet_channel_id in ({channel_scope})", params)
    cur.execute(f"delete from automation_decisions where internet_channel_id in ({channel_scope})", params)
    cur.execute(f"delete from incidents where internet_channel_id in ({channel_scope})", params)
    cur.execute(f"delete from router_channel_bindings where internet_channel_id in ({channel_scope})", params)
    cur.execute(f"delete from channel_automation_policies where internet_channel_id in ({channel_scope})", params)
    cur.execute(f"delete from internet_channels where {where_sql} returning *", params)
    return list(cur.fetchall())


def build_enrollment_command(token: str, install_mode: str, channel: str = "stable") -> str:
    install_base_url = settings.install_base_url.rstrip("/")
    public_api_url = settings.public_api_url.rstrip("/")
    mode_flag = "--execute" if install_mode == "execute" else "--dry-run"
    return (
        f"wget -O /tmp/edgelink-install.sh {install_base_url}/openwrt.sh && "
        f"sh /tmp/edgelink-install.sh --panel-url {public_api_url} --enrollment-token {token} --channel {channel} {mode_flag}"
    )


def unique_channel_code(cur: Any, prefix: str = "wan") -> str:
    for _ in range(20):
        code = f"{prefix}-{py_secrets.token_hex(3)}"
        cur.execute("select id from internet_channels where code = %s limit 1", (code,))
        if not cur.fetchone():
            return code
    return f"{prefix}-{py_secrets.token_hex(8)}"


def profile_active_channel_conflict(cur: Any, profile: dict[str, Any], allowed_channel_id: str | None = None) -> dict[str, Any] | None:
    linked_channel_id = profile.get("assigned_internet_channel_id")
    if linked_channel_id and (not allowed_channel_id or str(linked_channel_id) != str(allowed_channel_id)):
        cur.execute(
            "select id, code from internet_channels where id = %s and coalesce(status, 'active') <> 'disabled' limit 1",
            (linked_channel_id,),
        )
        row = cur.fetchone()
        if row:
            return row
    params: list[Any] = [profile["id"]]
    sql_text = "select id, code from internet_channels where assigned_vpn_config_id = %s and coalesce(status, 'active') <> 'disabled'"
    if allowed_channel_id:
        sql_text += " and id <> %s"
        params.append(allowed_channel_id)
    cur.execute(sql_text + " order by created_at desc limit 1", params)
    return cur.fetchone()


def lock_access_profile_for_channel(cur: Any, profile_id: str, channel_id: str | None = None, require_secret: bool = False) -> dict[str, Any]:
    cur.execute("select * from vpn_configs where id = %s for update", (profile_id,))
    profile = cur.fetchone()
    if not profile:
        raise HTTPException(status_code=404, detail="access_profile_not_found")
    if str(profile.get("status") or "free") in {"disabled", "deleted", "revoked", "blocked"}:
        raise HTTPException(status_code=404, detail="access_profile_not_found")
    if require_secret and not profile.get("connection_url_secret_id"):
        raise HTTPException(status_code=400, detail="access_profile_missing_secret")
    if profile.get("expires_at") and profile["expires_at"] <= now_utc():
        raise HTTPException(status_code=400, detail="access_profile_expired")
    if profile.get("is_online") is False:
        raise HTTPException(status_code=400, detail="access_profile_offline")
    conflict = profile_active_channel_conflict(cur, profile, channel_id)
    if conflict:
        raise HTTPException(status_code=409, detail="access_profile_already_assigned")
    return profile


def select_free_access_profile(cur: Any) -> dict[str, Any] | None:
    cur.execute(
        "select vc.* from vpn_configs vc "
        "where coalesce(vc.status, 'free') in ('free', 'available') "
        "and vc.connection_url_secret_id is not null "
        "and coalesce(vc.is_online, true) = true "
        "and (vc.expires_at is null or vc.expires_at > now()) "
        "and not exists (select 1 from internet_channels ic where ic.assigned_vpn_config_id = vc.id and coalesce(ic.status, 'active') <> 'disabled') "
        "and not exists (select 1 from internet_channels ic where ic.id = vc.assigned_internet_channel_id and coalesce(ic.status, 'active') <> 'disabled') "
        "order by case when lower(coalesce(vc.protocol, '')) = 'vless' or lower(coalesce(vc.connection_url_masked, '')) like 'vless://%' then 0 else 1 end, "
        "vc.expires_at nulls last, vc.created_at asc "
        "limit 1 for update of vc skip locked"
    )
    return cur.fetchone()


def assign_locked_access_profile_to_channel(cur: Any, channel_id: str, profile_id: str) -> dict[str, Any]:
    cur.execute("select id, assigned_vpn_config_id from internet_channels where id = %s for update", (channel_id,))
    channel = cur.fetchone()
    if not channel:
        raise HTTPException(status_code=404, detail="channel_not_found")
    previous_profile_id = channel.get("assigned_vpn_config_id")
    cur.execute(
        "update vpn_configs set assigned_internet_channel_id = null, "
        "status = case when status = 'assigned' then 'free' else status end, updated_at = now() "
        "where assigned_internet_channel_id = %s and id <> %s",
        (channel_id, profile_id),
    )
    if previous_profile_id and str(previous_profile_id) != str(profile_id):
        cur.execute(
            "update vpn_configs set assigned_internet_channel_id = null, "
            "status = case when status = 'assigned' then 'free' else status end, updated_at = now() where id = %s",
            (previous_profile_id,),
        )
    cur.execute(
        "update internet_channels set assigned_vpn_config_id = null, updated_at = now() "
        "where id <> %s and assigned_vpn_config_id = %s and coalesce(status, 'active') = 'disabled'",
        (channel_id, profile_id),
    )
    cur.execute("update internet_channels set assigned_vpn_config_id = %s, updated_at = now() where id = %s returning *", (profile_id, channel_id))
    updated_channel = cur.fetchone()
    cur.execute("update vpn_configs set assigned_internet_channel_id = %s, status = 'assigned', updated_at = now() where id = %s", (channel_id, profile_id))
    return updated_channel


def active_policy_scope_for_bound_channel(cur: Any, channel_id: str) -> dict[str, Any] | None:
    cur.execute(
        "select ic.id channel_id, ic.client_id, ic.site_id, ic.assigned_vpn_config_id, array_agg(distinct r.id) router_ids "
        "from internet_channels ic "
        "join vpn_configs vc on vc.id = ic.assigned_vpn_config_id "
        "join stealthsurf_accounts ssa on ssa.id = vc.stealthsurf_account_id and ssa.api_key_secret_id is not null "
        "join router_channel_bindings rcb on rcb.internet_channel_id = ic.id and rcb.status = 'active' "
        "join routers r on r.id = rcb.router_id and coalesce(r.status, 'active') not in ('disabled', 'blocked') "
        "where ic.id = %s and coalesce(ic.status, 'active') <> 'disabled' "
        "and vc.connection_url_secret_id is not null and coalesce(vc.status, 'assigned') <> 'disabled' "
        "group by ic.id",
        (channel_id,),
    )
    scope = cur.fetchone()
    if not scope or not scope.get("assigned_vpn_config_id") or not scope.get("router_ids"):
        return None
    return scope


def ensure_active_policy_for_bound_channel(cur: Any, channel_id: str) -> dict[str, Any] | None:
    scope = active_policy_scope_for_bound_channel(cur, channel_id)
    if not scope:
        return None
    client_ids = [str(scope["client_id"])] if scope.get("client_id") else []
    site_ids = [str(scope["site_id"])] if scope.get("site_id") else []
    router_ids = [str(item) for item in scope.get("router_ids") or []]
    channel_ids = [str(scope["channel_id"])]
    profile_ids = [str(scope["assigned_vpn_config_id"])]
    cur.execute(
        "insert into channel_automation_policies(internet_channel_id, enabled, mode, fail_threshold_seconds, check_interval_seconds, "
        "cooldown_seconds, max_attempts_per_window, attempt_window_seconds, min_devices_down, auto_refresh_allowed, auto_push_allowed, "
        "dry_run_only, global_automation_enabled, kill_switch_enabled, allowed_client_ids, allowed_site_ids, allowed_router_ids, "
        "allowed_channel_ids, allowed_profile_ids, active_enabled_at) "
        "values (%s, true, 'active', 15, 5, 120, 3, 900, 1, true, true, false, true, false, %s::uuid[], %s::uuid[], %s::uuid[], %s::uuid[], %s::uuid[], now()) "
        "on conflict (internet_channel_id) do update set enabled = true, mode = 'active', fail_threshold_seconds = 15, check_interval_seconds = 5, "
        "cooldown_seconds = 120, auto_refresh_allowed = true, auto_push_allowed = true, dry_run_only = false, global_automation_enabled = true, "
        "kill_switch_enabled = false, allowed_client_ids = excluded.allowed_client_ids, allowed_site_ids = excluded.allowed_site_ids, "
        "allowed_router_ids = excluded.allowed_router_ids, allowed_channel_ids = excluded.allowed_channel_ids, allowed_profile_ids = excluded.allowed_profile_ids, "
        "active_enabled_at = coalesce(channel_automation_policies.active_enabled_at, now()), updated_at = now() returning *",
        (channel_id, client_ids, site_ids, router_ids, channel_ids, profile_ids),
    )
    return cur.fetchone()


def ensure_active_policy_for_bound_channel_id(channel_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        with conn.cursor() as cur:
            row = ensure_active_policy_for_bound_channel(cur, channel_id)
        conn.commit()
    return row


def telegram_status() -> dict[str, Any]:
    return {
        "configured": bool(settings.telegram_bot_token and settings.telegram_chat_id),
        "bot_token_present": bool(settings.telegram_bot_token),
        "chat_id_present": bool(settings.telegram_chat_id),
        "relay_configured": bool(settings.telegram_relay_url or settings.telegram_relay_socket),
        "relay_socket_configured": bool(settings.telegram_relay_socket),
    }


def send_telegram_message(text: str) -> dict[str, Any]:
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        raise HTTPException(status_code=400, detail="telegram_not_configured")
    if settings.telegram_relay_url or settings.telegram_relay_socket:
        relay_url = settings.telegram_relay_url or "http://telegram-relay/send"
        headers = {"X-Telegram-Relay-Token": settings.telegram_relay_token} if settings.telegram_relay_token else {}
        try:
            transport = httpx.HTTPTransport(uds=settings.telegram_relay_socket) if settings.telegram_relay_socket else None
            with httpx.Client(timeout=20, transport=transport) as client:
                response = client.post(relay_url, headers=headers, json={"text": text})
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail="telegram_send_failed") from exc
        if response.status_code < 200 or response.status_code >= 300:
            raise HTTPException(status_code=502, detail="telegram_send_failed")
        return {"status": "sent"}
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    try:
        with httpx.Client(timeout=20) as client:
            response = client.post(url, json={"chat_id": settings.telegram_chat_id, "text": text, "disable_web_page_preview": True})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="telegram_send_failed") from exc
    if response.status_code < 200 or response.status_code >= 300:
        raise HTTPException(status_code=502, detail="telegram_send_failed")
    return {"status": "sent"}


def record_telegram_notification(event_type: str, entity_type: str, entity_id: str, notification_key: str, text: str, payload: dict[str, Any] | None = None) -> dict[str, Any] | None:
    event = execute_one(
        "insert into notification_events(event_type, entity_type, entity_id, notification_key, channel, status, payload_json) "
        "values (%s, %s, %s, %s, 'telegram', 'queued', %s::jsonb) on conflict (notification_key) do nothing returning *",
        (event_type, entity_type, entity_id, notification_key, json.dumps(sanitize_value(payload or {}))),
    )
    if not event:
        return None
    if not telegram_status()["configured"]:
        execute("update notification_events set status = 'skipped', error_message = 'telegram_not_configured', updated_at = now() where id = %s", (event["id"],))
        return event
    try:
        send_telegram_message(text)
        execute("update notification_events set status = 'sent', sent_at = now(), updated_at = now() where id = %s", (event["id"],))
    except HTTPException as exc:
        execute("update notification_events set status = 'failed', error_message = %s, updated_at = now() where id = %s", (str(exc.detail), event["id"]))
    except Exception as exc:
        execute("update notification_events set status = 'failed', error_message = %s, updated_at = now() where id = %s", (exc.__class__.__name__, event["id"]))
    return event


def health_status_label(value: Any) -> str:
    labels = {
        "success_verified": "норма: интернет и VPN-профиль работают",
        "service_running_proxy_verified": "норма: служба работает, proxy проверен",
        "profile_path_failed": "VPN-путь сломан: интернет есть, но текущий профиль/VLESS не работает",
        "wan_down": "нет прямого интернета/WAN",
        "backend_unreachable": "роутер не достаёт сервер управления",
        "sing_box_down": "служба sing-box не запущена",
        "mixed_listener_missing": "локальный proxy-порт не слушает",
        "podkop_missing": "podkop не установлен или не настроен",
        "unknown": "непонятная ошибка проверки",
        "failed": "операция завершилась ошибкой",
        "failed_rolled_back": "новый профиль не прошёл проверку, откат выполнен",
        "rollback_failed": "новый профиль не прошёл проверку, откат не завершён",
        "healthcheck_failed": "проверка после применения не прошла",
        "command_timeout": "команда применения зависла и была остановлена по таймауту",
    }
    return labels.get(str(value or ""), str(value or "не указано"))


def decision_reason_label(value: Any) -> str:
    labels = {
        "eligible_for_refresh": "можно менять профиль",
        "health_status_not_eligible": "это не поломка VPN-профиля",
        "blocked_by_ineligible_health_status": "это не поломка VPN-профиля",
        "policy_disabled": "автозамена выключена политикой канала",
        "access_profile_not_assigned": "на канале нет назначенного профиля доступа",
        "device_not_selected": "не выбран роутер для применения",
        "min_devices_down_not_reached": "порог количества проблемных роутеров не достигнут",
        "blocked_by_kill_switch": "включён стоп-кран автоматизации",
        "global_automation_disabled": "глобальное разрешение active automation выключено",
        "active_mode_disabled": "канал не в active-режиме",
        "dry_run_only": "включён только режим наблюдения, без реальных изменений",
        "auto_refresh_not_allowed": "запрещено обновлять профиль у поставщика",
        "auto_push_not_allowed": "запрещено отправлять профиль на роутер",
        "blocked_by_allowlist": "объект не входит в разрешённый scope политики",
        "blocked_by_cooldown": "ещё действует cooldown после прошлой попытки",
        "blocked_by_attempt_limit": "исчерпан лимит попыток в окне времени",
        "provider_account_missing": "у профиля нет привязанного API поставщика",
        "provider_api_key_missing": "нет API-ключа поставщика",
        "provider_profile_id_missing": "у профиля нет ID у поставщика",
        "provider_refresh_payload_empty": "не хватает параметров для обновления профиля у поставщика",
        "provider_rate_limited": "поставщик временно ограничил запросы",
        "provider_refresh_failed": "поставщик не обновил профиль",
        "provider_refresh_missing_connection_url": "поставщик не вернул новую ссылку подключения",
        "access_profile_missing_secret": "у профиля нет сохранённой ссылки подключения",
        "access_profile_expired": "профиль доступа истёк",
        "access_profile_offline": "профиль доступа offline",
        "access_profile_already_assigned": "профиль уже назначен другому активному каналу",
        "command_queue_dirty": "у роутера уже есть незавершённая команда применения",
        "command_runner_not_polling": "агент применения на роутере не опрашивает backend",
        "command_timeout": "команда применения зависла и была остановлена по таймауту",
        "vpn_agent_down": "агент применения на роутере недоступен",
    }
    return labels.get(str(value or ""), str(value or "не указано"))


def incident_explanation(incident_type: str) -> str:
    explanations = {
        "profile_path_failed": "Прямой интернет и backend доступны, но через текущий VPN/VLESS профиль трафик не проходит. Это кандидат на автозамену профиля.",
        "wan_down": "У роутера нет прямого интернета. VLESS профиль не меняем, сначала нужно восстановить WAN/провайдера.",
        "backend_unreachable": "Роутер не может связаться с панелью управления. VLESS профиль не меняем, сначала нужна связь с backend.",
        "sing_box_down": "VPN-движок на роутере не запущен. Это ремонт роутера/службы, не замена профиля.",
        "mixed_listener_missing": "Локальный proxy-порт не поднялся. Это ремонт podkop/sing-box, не слепая замена профиля.",
        "podkop_missing": "На роутере нет podkop. Нужно установить/починить пакет, профиль не меняем.",
    }
    return explanations.get(incident_type, "Проверка роутера не прошла. Система не будет менять профиль, пока не определит, что сломан именно VPN-путь.")


def format_decision_summary(decision: dict[str, Any] | None) -> str:
    if not decision:
        return "Действие: решение ещё не принято."
    reason = decision_reason_label(decision.get("reason"))
    if decision.get("actual_refresh_executed") and decision.get("actual_push_executed"):
        action = "Действие: профиль обновлён у поставщика, задача применения отправлена роутеру."
    elif decision.get("actual_refresh_executed"):
        action = "Действие: профиль обновлён у поставщика, но отправка на роутер не выполнена."
    elif decision.get("active_eligible"):
        action = "Действие: автозамена разрешена, запускаю обновление профиля."
    elif decision.get("would_refresh"):
        action = "Действие: профиль менять нужно, но политика сейчас блокирует реальные изменения."
    else:
        action = "Действие: профиль не меняем."
    extra_reasons = [decision_reason_label(item) for item in (decision.get("provider_gate_reasons") or []) + (decision.get("auto_push_gate_reasons") or [])]
    reason_text = f"Почему: {reason}"
    if extra_reasons:
        reason_text += "; " + "; ".join(dict.fromkeys(extra_reasons))
    mode = "active" if decision.get("decision_mode") == "active" else "наблюдение/dry-run"
    return f"{action}\nРежим: {mode}\n{reason_text}"


def format_automation_notification(event_type: str, action: dict[str, Any], fallback_text: str, payload: dict[str, Any] | None = None) -> str:
    payload = payload or {}
    action_id = str(action.get("id") or "")
    context = query_one(
        "select aa.id, aa.state, aa.router_id, aa.internet_channel_id, aa.vpn_config_id, c.name client_name, ic.code channel_code, "
        "r.name router_name, vc.title profile_title "
        "from automation_actions aa "
        "left join internet_channels ic on ic.id = aa.internet_channel_id "
        "left join clients c on c.id = ic.client_id "
        "left join routers r on r.id = aa.router_id "
        "left join vpn_configs vc on vc.id = aa.vpn_config_id "
        "where aa.id = %s",
        (action_id,),
    ) or action
    titles = {
        "automation_push_blocked": "Автозамена профиля приостановлена",
        "automation_push_queued": "Автозамена профиля запущена",
        "automation_refresh_failed": "Не удалось обновить профиль у поставщика",
        "automation_success_verified": "Автозамена профиля завершена успешно",
        "automation_rollback_succeeded": "Новый профиль не прошёл проверку, выполнен откат",
        "automation_rollback_failed": "Критично: откат после неудачной замены не завершён",
        "automation_push_failed": "Роутер не подтвердил новый профиль",
    }
    details = {
        "automation_push_blocked": "Профиль у поставщика мог быть обновлён, но отправка на роутер сейчас небезопасна или command-runner не готов.",
        "automation_push_queued": "Поставщик выдал обновлённый профиль, задача применения поставлена в очередь роутеру.",
        "automation_refresh_failed": "Система не смогла получить новый профиль у поставщика. Старый профиль на роутер не отправлялся.",
        "automation_success_verified": "Роутер применил профиль и healthcheck подтвердил рабочий VPN-путь.",
        "automation_rollback_succeeded": "Новый профиль не заработал, роутер вернул предыдущую рабочую конфигурацию.",
        "automation_rollback_failed": "Новый профиль не заработал и откат не подтвердился. Стоп-кран automation включён.",
        "automation_push_failed": "Задача применения завершилась ошибкой или healthcheck после применения не прошёл.",
    }
    reason_items = payload.get("reasons") or payload.get("auto_push_gate_reasons") or []
    if isinstance(reason_items, str):
        reason_items = [reason_items]
    reason_text = "; ".join(decision_reason_label(item) for item in reason_items)
    reason = payload.get("reason") or payload.get("status") or payload.get("health_status") or payload.get("result_status")
    status_text = health_status_label(reason) if reason else "не указано"
    command_id = payload.get("command_id") or context.get("push_command_id")
    lines = [
        "EdgeLink Manager",
        "",
        titles.get(event_type, "Событие автоматизации"),
        "",
        f"Клиент: {context.get('client_name') or 'не указан'}",
        f"Канал: {context.get('channel_code') or context.get('internet_channel_id') or 'не указан'}",
        f"Роутер: {context.get('router_name') or context.get('router_id') or 'не указан'}",
        f"Профиль: {context.get('profile_title') or context.get('vpn_config_id') or 'не указан'}",
        f"Что произошло: {details.get(event_type, fallback_text or 'нет деталей')}",
    ]
    if command_id:
        lines.append(f"Задача роутеру: {command_id}")
    if reason_text:
        lines.append(f"Причины: {reason_text}")
    elif reason:
        lines.append(f"Статус: {status_text}")
    return "\n".join(lines)


def notify_incident_event(event_type: str, incident: dict[str, Any], decision: dict[str, Any] | None = None) -> None:
    try:
        incident_id = str(incident.get("id") or "")
        if not incident_id:
            return
        router = query_one(
            "select r.name router_name, ic.code channel_code, c.name client_name, vc.title profile_title "
            "from incidents i "
            "left join routers r on r.id = i.router_id "
            "left join internet_channels ic on ic.id = i.internet_channel_id "
            "left join clients c on c.id = ic.client_id "
            "left join vpn_configs vc on vc.id = ic.assigned_vpn_config_id "
            "where i.id = %s",
            (incident_id,),
        ) or {}
        incident_type = normalize_health_status(incident.get("incident_type") or incident.get("health_status"))
        event_labels = {
            "incident_created": "Обнаружена проблема",
            "incident_decision": "Решение по проблеме",
            "incident_resolved": "Проблема закрыта",
        }
        text = "\n".join([
            "EdgeLink Manager",
            "",
            event_labels.get(event_type, "Событие по инциденту"),
            "",
            f"Проблема: {incident_title(incident_type)}",
            f"Статус проверки: {health_status_label(incident_type)}",
            f"Клиент: {router.get('client_name') or 'не указан'}",
            f"Канал: {router.get('channel_code') or incident.get('internet_channel_id') or 'не указан'}",
            f"Роутер: {router.get('router_name') or incident.get('router_id') or 'не указан'}",
            f"Профиль: {router.get('profile_title') or 'не указан'}",
            f"Проблема длится: {incident.get('failed_seconds') or 0} сек.",
            f"Пояснение: {incident_explanation(incident_type)}",
            format_decision_summary(decision),
        ])
        record_telegram_notification(event_type, "incident", incident_id, f"telegram:{event_type}:{incident_id}", text, {"decision": decision or {}, "incident_type": incident.get("incident_type")})
    except Exception:
        return


def notify_automation_event(event_type: str, action: dict[str, Any], text: str, payload: dict[str, Any] | None = None) -> None:
    try:
        action_id = str(action.get("id") or "")
        if not action_id:
            return
        record_telegram_notification(event_type, "automation_action", action_id, f"telegram:{event_type}:{action_id}", format_automation_notification(event_type, action, text, payload), payload or {})
    except Exception:
        return


def format_expiry_notification(profile: dict[str, Any], days_left: int) -> str:
    client = profile.get("client_name") or "не указан"
    channel = profile.get("channel_code") or "не назначен"
    routers = profile.get("router_names") or "нет"
    api_label = profile.get("provider_label") or "не указан"
    title = profile.get("title") or profile.get("stealthsurf_config_id") or profile.get("id")
    date_value = profile.get("expires_at")
    if days_left > 0:
        headline = f"Через {days_left} дн. заканчивается StealthSurf конфиг."
    elif days_left == 0:
        headline = "Сегодня заканчивается StealthSurf конфиг."
    else:
        headline = "StealthSurf конфиг уже просрочен."
    return "\n".join([
        "EdgeLink Manager",
        "",
        headline,
        "",
        f"Клиент: {client}",
        f"Канал: {channel}",
        f"Роутеры: {routers}",
        f"API: {api_label}",
        f"Конфиг: {title}",
        f"Дата окончания: {date_value}",
    ])


def create_secret(secret_type: str, raw_value: str) -> dict[str, Any]:
    encrypted = encrypt_secret(raw_value)
    masked = mask_secret(raw_value)
    row = execute_one(
        "insert into secrets(secret_type, encrypted_value, masked_value, fingerprint) "
        "values (%s, %s, %s, %s) returning id, masked_value",
        (secret_type, encrypted, masked, master_key_fingerprint),
    )
    if not row:
        raise HTTPException(status_code=500, detail="secret_create_failed")
    return row


def update_secret(secret_id: str, raw_value: str) -> dict[str, Any]:
    encrypted = encrypt_secret(raw_value)
    masked = mask_secret(raw_value)
    row = execute_one(
        "update secrets set encrypted_value = %s, masked_value = %s, fingerprint = %s, updated_at = now() "
        "where id = %s returning id, masked_value",
        (encrypted, masked, master_key_fingerprint, secret_id),
    )
    if not row:
        raise HTTPException(status_code=404, detail="secret_not_found")
    return row


def get_secret(secret_id: str) -> str:
    row = query_one("select encrypted_value from secrets where id = %s", (secret_id,))
    if not row:
        raise HTTPException(status_code=404, detail="secret_not_found")
    return decrypt_secret(row["encrypted_value"])


@app.get("/health")
def health() -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_200_OK, content={"status": "ok"})


@app.get("/version")
def version() -> dict[str, str]:
    return {"name": settings.app_name, "version": settings.app_version}


@app.get("/api/system/status")
def system_status(request: Request, _user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    database, _ = check_database()
    redis_status, _ = check_redis()
    counts = query_one(
        "select "
        "(select count(*) from clients) clients, "
        "(select count(*) from sites) sites, "
        "(select count(*) from internet_channels) internet_channels, "
        "(select count(*) from routers) routers, "
        "(select count(*) from vpn_configs) vpn_configs"
    ) or {}
    return {
        "service": settings.app_name,
        "phase": settings.phase,
        "version": settings.app_version,
        "timestamp": now_utc().isoformat(),
        "database": database,
        "redis": redis_status,
        "recovery_mode": recovery_mode,
        "smtp": {
            "configured": smtp_configured(),
            "password_reset_email_available": smtp_configured(),
            "email_change_confirmation_available": smtp_configured(),
            "email_change_confirmation_mode": "six_digit_code" if smtp_configured() else "unavailable",
        },
        "counts": counts,
        "client_host": request.client.host if request.client else None,
    }


@app.get("/api/system/config")
def system_config(user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return {
        "service": settings.app_name,
        "phase": settings.phase,
        "version": settings.app_version,
        "installation_id": get_setting("installation_id"),
        "master_key_fingerprint": master_key_fingerprint,
        "recovery_mode": recovery_mode,
        "user": {"email": user["email"], "role": user["role"]},
    }


@app.get("/api/system/links")
def system_links(_: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    install_base = settings.install_base_url.rstrip("/")
    return {
        "panel_url": settings.public_panel_url.rstrip("/"),
        "api_url": settings.public_api_url.rstrip("/"),
        "install_base_url": install_base,
        "openwrt_installer_url": f"{install_base}/openwrt.sh",
        "openwrt_manifest_stable_url": f"{install_base}/openwrt/stable/manifest.json",
        "openwrt_manifest_beta_url": f"{install_base}/openwrt/beta/manifest.json",
        "openwrt_healthcheck_url": f"{install_base}/openwrt/stable/openwrt-healthcheck.sh",
        "openwrt_uninstall_url": f"{install_base}/openwrt/stable/openwrt-uninstall.sh",
        "server_bootstrap_script": "scripts/bootstrap-server.sh",
        "server_restore_script": "scripts/restore-server.sh",
        "backup_now_script": "scripts/backup-now.sh",
        "backup_restore_test_script": "scripts/backup-restore-test.sh",
    }


@app.post("/api/auth/login")
def login(request: Request, payload: dict[str, str] = Body(...)) -> JSONResponse:
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""
    row = query_one("select * from users where lower(email) = lower(%s)", (email,))
    if not row or row["status"] != "active" or not verify_password(password, row["password_hash"]):
        audit_log("login_failed", "user", email, {"email": email}, ip_address=request.client.host if request.client else None)
        return auth_json_response(status.HTTP_401_UNAUTHORIZED, "invalid_credentials")
    token = py_secrets.token_urlsafe(48)
    execute(
        "insert into user_sessions(user_id, token_hash, expires_at) values (%s, %s, %s)",
        (row["id"], hash_token(token), now_utc() + timedelta(days=7)),
    )
    login_response = JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"ok": True, "status": "ok", "access_token": token, "user": {"id": str(row["id"]), "email": row["email"], "role": row["role"]}},
    )
    set_session_cookie(login_response, token)
    audit_log("login_success", "user", str(row["id"]), {}, str(row["id"]), request.client.host if request.client else None)
    return login_response


@app.post("/api/auth/logout")
def logout(response: Response, request: Request, user: dict[str, Any] = Depends(require_user)) -> dict[str, str]:
    token = request.cookies.get(settings.session_cookie_name)
    if token:
        execute("delete from user_sessions where token_hash = %s", (hash_token(token),))
    clear_session_cookie(response)
    return {"status": "ok"}


@app.get("/api/auth/me")
def me(user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return {"user": user}


@app.post("/api/account/change-password")
def change_password(request: Request, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, str]:
    audit_log("account_password_change_requested", "user", str(user["id"]), {}, str(user["id"]), request.client.host if request.client else None)
    current_password = payload.get("current_password") or ""
    new_password = payload.get("new_password") or ""
    repeat_password = payload.get("repeat_password") or ""
    row = query_one("select id, password_hash from users where id = %s", (user["id"],))
    if not row or not verify_password(current_password, row["password_hash"]):
        audit_log("account_password_change_failed", "user", str(user["id"]), {"reason": "current_password_invalid"}, str(user["id"]), request.client.host if request.client else None)
        raise HTTPException(status_code=400, detail="current_password_invalid")
    if new_password != repeat_password:
        audit_log("account_password_change_failed", "user", str(user["id"]), {"reason": "password_repeat_mismatch"}, str(user["id"]), request.client.host if request.client else None)
        raise HTTPException(status_code=400, detail="password_repeat_mismatch")
    strength_errors = validate_password_strength(new_password)
    if strength_errors:
        audit_log("account_password_change_failed", "user", str(user["id"]), {"reason": "password_policy", "errors": strength_errors}, str(user["id"]), request.client.host if request.client else None)
        raise HTTPException(status_code=400, detail={"password_policy": strength_errors, "message": AUTH_MESSAGES["password_policy_failed"]})
    execute("update users set password_hash = %s, updated_at = now() where id = %s", (hash_password(new_password), user["id"]))
    current_token = request.cookies.get(settings.session_cookie_name)
    invalidate_user_sessions(str(user["id"]), keep_token=current_token)
    audit_log("account_password_changed", "user", str(user["id"]), {"other_sessions_invalidated": True}, str(user["id"]), request.client.host if request.client else None)
    return {"status": "ok", "session_policy": "current_session_kept_other_sessions_invalidated"}


@app.post("/api/account/change-email/request")
def change_email_request(request: Request, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    current_password = payload.get("current_password") or ""
    new_email = (payload.get("new_email") or "").strip().lower()
    row = query_one("select id, email, password_hash from users where id = %s", (user["id"],))
    if not new_email or "@" not in new_email:
        raise HTTPException(status_code=400, detail="new_email_invalid")
    if not row or not verify_password(current_password, row["password_hash"]):
        audit_log("account_email_change_failed", "user", str(user["id"]), {"reason": "current_password_invalid"}, str(user["id"]), request.client.host if request.client else None)
        raise HTTPException(status_code=400, detail="current_password_invalid")
    if not smtp_configured():
        audit_log("account_email_change_failed", "user", str(user["id"]), {"reason": "smtp_not_configured"}, str(user["id"]), request.client.host if request.client else None)
        return {"status": "smtp_not_configured", "message": "Подтверждение по email пока не настроено. Используйте серверную CLI-команду."}
    code = f"{py_secrets.randbelow(1_000_000):06d}"
    execute("delete from email_change_tokens where user_id = %s", (user["id"],))
    execute(
        "insert into email_change_tokens(user_id, new_email, token_hash, expires_at) values (%s, %s, %s, %s)",
        (user["id"], new_email, email_change_code_hash(str(user["id"]), code), now_utc() + timedelta(minutes=15)),
    )
    send_email(
        new_email,
        "EdgeLink Manager email confirmation code",
        "Код подтверждения смены email: "
        f"{code}\n\nКод действует 15 минут. Если вы не запрашивали смену email, просто игнорируйте это письмо.",
    )
    audit_log("account_email_change_requested", "user", str(user["id"]), {"new_email": new_email}, str(user["id"]), request.client.host if request.client else None)
    return {"status": "code_sent", "new_email": new_email, "message": "Код подтверждения отправлен на новый email."}


@app.post("/api/account/change-email/confirm")
def change_email_confirm(request: Request, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, str]:
    code = "".join(ch for ch in str(payload.get("code") or "") if ch.isdigit())
    if len(code) != 6:
        raise HTTPException(status_code=400, detail="code_required")
    row = query_one(
        "select * from email_change_tokens where user_id = %s and token_hash = %s and used_at is null and expires_at > now()",
        (user["id"], email_change_code_hash(str(user["id"]), code)),
    )
    if not row:
        audit_log("account_email_change_failed", "user", str(user["id"]), {"reason": "invalid_or_expired_code"}, str(user["id"]), request.client.host if request.client else None)
        raise HTTPException(status_code=400, detail="invalid_or_expired_code")
    execute("update users set email = %s, updated_at = now() where id = %s", (row["new_email"], row["user_id"]))
    execute("update email_change_tokens set used_at = now() where id = %s", (row["id"],))
    invalidate_user_sessions(str(row["user_id"]))
    audit_log("account_email_changed", "user", str(row["user_id"]), {"new_email": row["new_email"]}, ip_address=request.client.host if request.client else None)
    return {"status": "ok", "email": row["new_email"], "message": "Email изменён. Войдите заново с новым email."}


@app.post("/api/auth/password-reset/request")
def password_reset_request(request: Request, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    email = (payload.get("email") or "").strip().lower()
    row = query_one("select id, email from users where lower(email) = lower(%s) and status = 'active'", (email,))
    smtp_ready = smtp_configured()
    if row and smtp_ready:
        token = py_secrets.token_urlsafe(32)
        execute(
            "insert into password_reset_tokens(user_id, token_hash, expires_at, requester_ip) values (%s, %s, %s, %s)",
            (row["id"], hash_token(token), now_utc() + timedelta(minutes=15), request.client.host if request.client else None),
        )
        link = f"{settings.public_panel_url.rstrip('/')}/reset-password?token={token}"
        try:
            send_email(row["email"], "EdgeLink Manager password reset", f"Reset password: {link}")
        except Exception:
            audit_log("password_reset_failed", "user", str(row["id"]), {"reason": "email_delivery_failed"}, ip_address=request.client.host if request.client else None)
            return auth_json_response(status.HTTP_500_INTERNAL_SERVER_ERROR, "server_error")
        audit_log("password_reset_requested", "user", str(row["id"]), {"delivery": "email"}, ip_address=request.client.host if request.client else None)
    elif row:
        audit_log("password_reset_requested", "user", str(row["id"]), {"delivery": "smtp_disabled"}, ip_address=request.client.host if request.client else None)
    message = "Если такой администратор есть, ссылка восстановления будет отправлена."
    if not smtp_ready:
        message = AUTH_MESSAGES["smtp_not_configured"]
    return {"ok": True, "status": "ok", "smtp_configured": smtp_ready, "message": message}


@app.post("/api/auth/password-reset/confirm")
def password_reset_confirm(request: Request, payload: dict[str, Any] = Body(...)) -> Any:
    token = payload.get("token") or ""
    new_password = payload.get("new_password") or ""
    repeat_password = payload.get("repeat_password") or ""
    if new_password != repeat_password:
        return auth_json_response(status.HTTP_400_BAD_REQUEST, "password_repeat_mismatch")
    strength_errors = validate_password_strength(new_password)
    if strength_errors:
        return auth_json_response(status.HTTP_400_BAD_REQUEST, "password_policy_failed")
    row = query_one("select * from password_reset_tokens where token_hash = %s and used_at is null and expires_at > now()", (hash_token(token),))
    if not row:
        return auth_json_response(status.HTTP_400_BAD_REQUEST, "invalid_or_expired_token")
    execute("update users set password_hash = %s, updated_at = now() where id = %s", (hash_password(new_password), row["user_id"]))
    execute("update password_reset_tokens set used_at = now() where id = %s", (row["id"],))
    invalidate_user_sessions(str(row["user_id"]))
    audit_log("password_reset_confirmed", "user", str(row["user_id"]), {}, ip_address=request.client.host if request.client else None)
    return {"ok": True, "status": "ok", "message": "Пароль изменён"}


CLIENT_FIELDS = {"name", "type", "status", "phone", "telegram", "email", "notes", "service_start_date", "service_end_date", "service_indefinite"}
SITE_FIELDS = {"client_id", "name", "type", "city", "address_note", "status", "notes"}
CHANNEL_FIELDS = {
    "client_id",
    "site_id",
    "name",
    "code",
    "label",
    "provider_name",
    "wan_label",
    "current_external_ip",
    "current_asn",
    "current_geo",
    "status",
    "auto_rotation_enabled",
    "fail_threshold_seconds",
    "cooldown_seconds",
    "notes",
}
ROUTER_FIELDS = {
    "client_id",
    "site_id",
    "name",
    "model",
    "board",
    "architecture",
    "openwrt_version",
    "kernel_version",
    "agent_version",
    "status",
    "podkop_status",
    "current_external_ip",
    "current_wan_interface",
    "notes",
}
VPN_CONFIG_FIELDS = {
    "title",
    "source_type",
    "protocol",
    "location_id",
    "server_id",
    "expires_at",
    "is_online",
    "auto_renewal",
    "status",
}
ALLOWED_COMMAND_TYPES = {
    "initial_provision_podkop_profile",
    "apply_connection_url",
    "apply_connection_url_test_force_failure",
    "run_healthcheck",
    "podkop_audit",
    "restart_podkop",
}
GENERIC_QUEUE_COMMAND_TYPES = {"run_healthcheck", "podkop_audit"}
APPLY_SUCCESS_STATUSES = {"success_verified", "service_running_proxy_verified"}
FINAL_SUCCESS_STATUSES = APPLY_SUCCESS_STATUSES | {"success", "healthcheck_success", "podkop_audit_success", "restart_success"}
FINAL_FAILURE_STATUSES = {
    "failed",
    "failed_rolled_back",
    "rollback_failed",
    "healthcheck_failed",
    "vpn_proxy_failed",
    "proxy_listener_missing",
    "sing_box_down",
    "podkop_missing",
    "wan_down",
    "backend_unreachable",
    "mixed_listener_missing",
    "profile_path_failed",
    "unknown",
}
WATCHDOG_FAILURE_STATUSES = {"wan_down", "backend_unreachable", "sing_box_down", "podkop_missing", "mixed_listener_missing", "profile_path_failed", "unknown"}
WATCHDOG_POLICY_DEFAULTS: dict[str, Any] = {
    "enabled": False,
    "mode": "dry_run",
    "fail_threshold_seconds": 15,
    "check_interval_seconds": 5,
    "cooldown_seconds": 120,
    "max_attempts_per_window": 3,
    "attempt_window_seconds": 900,
    "min_devices_down": 1,
    "auto_refresh_allowed": False,
    "auto_push_allowed": False,
    "dry_run_only": True,
    "global_automation_enabled": False,
    "kill_switch_enabled": True,
    "allowed_client_ids": [],
    "allowed_site_ids": [],
    "allowed_router_ids": [],
    "allowed_channel_ids": [],
    "allowed_profile_ids": [],
    "active_enabled_at": None,
    "last_active_action_id": None,
    "last_active_state": None,
    "last_provider_refresh_result": {},
    "last_push_result": {},
    "last_rollback_result": {},
}
WATCHDOG_POLICY_FIELDS = set(WATCHDOG_POLICY_DEFAULTS.keys())
AUTOMATION_UUID_LIST_FIELDS = {
    "allowed_client_ids",
    "allowed_site_ids",
    "allowed_router_ids",
    "allowed_channel_ids",
    "allowed_profile_ids",
}
ACTIVE_AUTOMATION_STATES = {
    "observed_failure",
    "eligible_for_refresh",
    "refresh_started",
    "refresh_failed",
    "refresh_succeeded",
    "push_started",
    "push_failed",
    "push_succeeded",
    "healthcheck_started",
    "healthcheck_failed",
    "rollback_started",
    "rollback_failed",
    "rollback_succeeded",
    "success_verified",
    "blocked_by_policy",
    "blocked_by_kill_switch",
    "blocked_by_cooldown",
    "blocked_by_attempt_limit",
    "blocked_by_allowlist",
    "blocked_by_ineligible_health_status",
}
ACTIVE_LOCK_TTL_SECONDS = 900
ROUTER_COMMAND_RUNNING_TIMEOUT_SECONDS = 300
ROUTER_COMMAND_APPLY_TIMEOUT_SECONDS = 180
ACTIVE_AUTOMATION_CONFIRMATION = "i-understand-this-can-change-customer-access"
CANARY_BACKUP_MAX_AGE_SECONDS = 24 * 60 * 60
CANARY_RUNNER_SOURCE = "canary_runner"
CANARY_TERMINAL_STATES = {
    "refresh_failed",
    "push_failed",
    "healthcheck_failed",
    "rollback_failed",
    "rollback_succeeded",
    "success_verified",
    "blocked_by_policy",
    "blocked_by_kill_switch",
    "blocked_by_cooldown",
    "blocked_by_attempt_limit",
    "blocked_by_allowlist",
    "blocked_by_ineligible_health_status",
}
HEALTH_STATUS_ALIASES = {
    "vpn_proxy_failed": "profile_path_failed",
    "proxy_listener_missing": "mixed_listener_missing",
    "service_running_proxy_verified": "success_verified",
    "healthcheck_success": "success_verified",
}


def router_token_from_request(request: Request, payload: dict[str, Any] | None = None) -> str | None:
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()
    if request.headers.get("x-router-token"):
        return request.headers.get("x-router-token")
    if payload:
        return payload.get("router_token") or payload.get("agent_token")
    return None


def require_router_auth(router_id: str | None, token: str | None) -> dict[str, Any]:
    if not router_id or not token:
        raise HTTPException(status_code=400, detail="router_id_and_token_required")
    row = query_one("select * from routers where id = %s", (router_id,))
    if not row or row.get("agent_token_hash") != hash_token(token):
        raise HTTPException(status_code=401, detail="invalid_router_token")
    return row


def enrollment_failure_key(token: str) -> str:
    return "enrollment-fail:" + hash_token(token)[:32]


def enforce_enrollment_failure_limit(token: str, limit: int = 10) -> None:
    try:
        client = redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1, decode_responses=True)
        current = client.get(enrollment_failure_key(token))
        if current is not None and int(current) >= limit:
            raise HTTPException(status_code=429, detail="too_many_enrollment_attempts")
    except HTTPException:
        raise
    except Exception:
        return


def record_enrollment_failure(token: str) -> None:
    try:
        client = redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1, decode_responses=True)
        key = enrollment_failure_key(token)
        count = client.incr(key)
        if count == 1:
            client.expire(key, 300)
    except Exception:
        return


def get_router_apply_context(router_id: str) -> dict[str, Any]:
    row = query_one(
        "select r.*, ic.id internet_channel_id, ic.code internet_channel_code, ic.assigned_vpn_config_id, "
        "vc.id vpn_config_id, vc.title vpn_config_title, vc.connection_url_secret_id, vc.connection_url_masked, "
        "vc.config_version, vc.status vpn_config_status "
        "from routers r "
        "left join router_channel_bindings rcb on rcb.router_id = r.id and rcb.is_primary = true and rcb.status = 'active' "
        "left join internet_channels ic on ic.id = rcb.internet_channel_id and coalesce(ic.status, 'active') <> 'disabled' "
        "left join vpn_configs vc on vc.id = ic.assigned_vpn_config_id "
        "where r.id = %s",
        (router_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="router_not_found")
    return row


def router_apply_base_reasons(context: dict[str, Any], require_running_profile_path: bool = True) -> list[str]:
    reasons: list[str] = []
    if require_running_profile_path:
        if context.get("status") != "podkop_running":
            reasons.append("router_status_not_podkop_running")
        if context.get("podkop_status") != "podkop_running":
            reasons.append("podkop_status_not_running")
        if context.get("podkop_url_field") != "podkop.main.proxy_string":
            reasons.append("podkop_url_field_not_confirmed")
        if int(context.get("mixed_proxy_port") or 0) != 2080:
            reasons.append("mixed_proxy_port_not_2080")
    else:
        if context.get("podkop_url_field") and context.get("podkop_url_field") != "podkop.main.proxy_string":
            reasons.append("podkop_url_field_not_confirmed")
        if int(context.get("mixed_proxy_port") or 2080) != 2080:
            reasons.append("mixed_proxy_port_not_2080")
    if not context.get("internet_channel_id"):
        reasons.append("router_not_bound_to_internet_channel")
    if not context.get("vpn_config_id"):
        reasons.append("internet_channel_has_no_assigned_vpn_config")
    if not context.get("connection_url_secret_id"):
        reasons.append("assigned_vpn_config_has_no_encrypted_url")
    return reasons


def apply_readiness_response(context: dict[str, Any], reasons: list[str], backup_state: dict[str, Any] | None = None, mode: str = "normal") -> dict[str, Any]:
    return {
        "enabled": not reasons,
        "mode": mode,
        "reasons": reasons,
        "router": sanitize_value(context),
        "backup_status": {"status": backup_state.get("status"), "last_snapshot_id": backup_state.get("last_snapshot_id")} if backup_state else None,
        "confirmation": {
            "router": context.get("name") or context.get("id"),
            "internet_channel": context.get("internet_channel_code"),
            "masked_vpn_url": context.get("connection_url_masked"),
            "config_version": context.get("config_version"),
            "podkop_field": context.get("podkop_url_field"),
            "mixed_proxy_port": context.get("mixed_proxy_port"),
        },
    }


def backup_readiness_reasons(include_backup: bool) -> tuple[list[str], dict[str, Any] | None]:
    if not include_backup:
        return [], None
    backup_state = None
    reasons: list[str] = []
    backup_state = backup_status({})
    if backup_state.get("status") != "ready":
        reasons.append("backup_status_not_ready")
    return reasons, backup_state


def router_apply_readiness(router_id: str, include_backup: bool = True) -> dict[str, Any]:
    context = get_router_apply_context(router_id)
    reasons = router_apply_base_reasons(context)
    channel_id = str(context.get("internet_channel_id") or "")
    if context.get("last_healthcheck_status") not in APPLY_SUCCESS_STATUSES:
        reasons.append("last_healthcheck_not_proxy_verified")
    if context.get("sing_box_status") != "running":
        reasons.append("sing_box_down")
    if not context.get("agent_token_hash"):
        reasons.append("vpn_agent_down")
    elif not router_command_runner_recent(context):
        reasons.append("command_runner_not_polling")
    if count_router_commands_in_progress(router_id) > 0:
        reasons.append("command_queue_dirty")
    if count_open_critical_incidents(router_id, channel_id) > 0:
        reasons.append("critical_incident_open")
    if count_stuck_automation_locks() > 0:
        reasons.append("active_lock_stuck")
    backup_reasons, backup_state = backup_readiness_reasons(include_backup)
    reasons.extend(backup_reasons)
    return apply_readiness_response(context, reasons, backup_state, "normal")


def router_needs_initial_profile_apply(context: dict[str, Any]) -> bool:
    if not context.get("applied_config_version") or not context.get("applied_vpn_config_id"):
        return True
    if context.get("status") != "podkop_running" or context.get("podkop_status") != "podkop_running":
        return True
    return False


def router_initial_apply_readiness(router_id: str, include_backup: bool = True) -> dict[str, Any]:
    context = get_router_apply_context(router_id)
    reasons = router_apply_base_reasons(context, require_running_profile_path=False)
    channel_id = str(context.get("internet_channel_id") or "")
    if not context.get("agent_token_hash"):
        reasons.append("vpn_agent_down")
    elif not router_command_runner_recent(context):
        reasons.append("command_runner_not_polling")
    if count_router_commands_in_progress(router_id) > 0:
        reasons.append("command_queue_dirty")
    if count_open_critical_incidents(router_id, channel_id) > 0:
        reasons.append("critical_incident_open")
    if count_stuck_automation_locks() > 0:
        reasons.append("active_lock_stuck")
    backup_reasons, backup_state = backup_readiness_reasons(include_backup)
    reasons.extend(backup_reasons)
    return apply_readiness_response(context, reasons, backup_state, "initial_profile_apply")


def router_profile_apply_readiness(router_id: str, include_backup: bool = True) -> dict[str, Any]:
    context = get_router_apply_context(router_id)
    if router_needs_initial_profile_apply(context):
        return router_initial_apply_readiness(router_id, include_backup)
    return router_apply_readiness(router_id, include_backup)


def queue_router_profile_apply(router_id: str, reason: str = "manual") -> dict[str, Any]:
    readiness = router_profile_apply_readiness(router_id)
    if not readiness.get("enabled"):
        raise HTTPException(status_code=400, detail={"reasons": readiness.get("reasons") or [], "readiness": readiness})
    context = get_router_apply_context(router_id)
    initial = readiness.get("mode") == "initial_profile_apply"
    command_payload = {
        "podkop_url_field": context.get("podkop_url_field") or "podkop.main.proxy_string",
        "mixed_proxy_port": int(context.get("mixed_proxy_port") or 2080),
        "url_secret_id": str(context.get("connection_url_secret_id")),
        "rollback_on_fail": not initial,
        "vpn_config_id": str(context.get("vpn_config_id")),
        "masked_vpn_url": context.get("connection_url_masked"),
        "config_version": context.get("config_version"),
        "apply_reason": reason,
    }
    if initial:
        command_payload.update({"initial_provision": True, "phase": "initial_profile_apply"})
    command_type = "initial_provision_podkop_profile" if initial else "apply_connection_url"
    command = create_router_command(router_id, command_type, command_payload, context.get("internet_channel_id"), context.get("config_version"))
    audit_log(
        "router_profile_apply_command_created",
        "router",
        router_id,
        {"command_id": str(command["id"]), "command_type": command_type, "mode": readiness.get("mode"), "config_version": context.get("config_version"), "reason": reason},
    )
    return command


def latest_profile_path_failure_event(router_id: str, channel_id: str) -> dict[str, Any]:
    row = query_one(
        "select last_event_json from incidents where router_id = %s and internet_channel_id = %s "
        "and incident_type = 'profile_path_failed' and status in ('open', 'acknowledged') "
        "order by last_seen_at desc nulls last, created_at desc limit 1",
        (router_id, channel_id),
    )
    return (row or {}).get("last_event_json") or {}


def count_router_commands_in_progress(router_id: str) -> int:
    expire_stale_router_commands(router_id)
    row = query_one("select count(*) command_count from commands where router_id = %s and status in ('queued', 'running')", (router_id,))
    return int((row or {}).get("command_count") or 0)


def stale_running_command_for_router(router_id: str, timeout_seconds: int = ROUTER_COMMAND_RUNNING_TIMEOUT_SECONDS) -> dict[str, Any] | None:
    return query_one(
        "select *, extract(epoch from (now() - coalesce(started_at, picked_up_at, updated_at, created_at)))::int age_seconds "
        "from commands where router_id = %s and status = 'running' "
        "and coalesce(started_at, picked_up_at, updated_at, created_at) < now() - (%s::text || ' seconds')::interval "
        "order by coalesce(started_at, picked_up_at, updated_at, created_at) asc limit 1",
        (router_id, timeout_seconds),
    )


def expire_stale_router_commands(router_id: str, timeout_seconds: int = ROUTER_COMMAND_RUNNING_TIMEOUT_SECONDS) -> list[dict[str, Any]]:
    rows = query_all(
        "update commands set status = 'failed', result_status = 'command_timeout', error_message = 'command_timeout', "
        "finished_at = now(), updated_at = now() where router_id = %s and status = 'running' "
        "and coalesce(started_at, picked_up_at, updated_at, created_at) < now() - (%s::text || ' seconds')::interval "
        "returning *",
        (router_id, timeout_seconds),
    )
    for command in rows:
        payload = command.get("payload_json") or {}
        action_id = payload.get("automation_action_id")
        result = {
            "status": "failed",
            "reason": "command_timeout",
            "command_id": str(command.get("id")),
            "command_type": command.get("command_type"),
            "timeout_seconds": timeout_seconds,
        }
        audit_log("router_command_timed_out", "command", str(command.get("id")), result)
        if not action_id:
            continue
        action = query_one("select * from automation_actions where id = %s", (action_id,))
        if not action or action.get("finished_at") or action.get("state") in CANARY_TERMINAL_STATES:
            continue
        execute(
            "update automation_actions set push_result_json = %s::jsonb, push_finished_at = now(), error_message = %s, updated_at = now() where id = %s",
            (json.dumps(sanitize_value(result)), "command_timeout", action_id),
        )
        if action.get("policy_id"):
            execute(
                "update channel_automation_policies set last_push_result = %s::jsonb, updated_at = now() where id = %s",
                (json.dumps(sanitize_value(result)), action.get("policy_id")),
            )
        append_automation_state(str(action_id), "push_failed", result)
        scope_key = automation_scope_key(str(action.get("router_id") or router_id), str(action.get("internet_channel_id") or command.get("internet_channel_id") or ""), str(action.get("vpn_config_id") or payload.get("vpn_config_id") or ""))
        release_automation_lock(scope_key)
        notify_automation_event("automation_push_failed", action, "EdgeLink Manager\n\nАвтозамена VPN: команда применения на роутере зависла и остановлена по таймауту.", result)
    return rows


def count_open_critical_incidents(router_id: str | None = None, channel_id: str | None = None) -> int:
    if router_id and channel_id:
        row = query_one(
            "select count(*) incident_count from incidents where router_id = %s and internet_channel_id = %s "
            "and status in ('open', 'acknowledged') and severity = 'critical'",
            (router_id, channel_id),
        )
    else:
        row = query_one("select count(*) incident_count from incidents where status in ('open', 'acknowledged') and severity = 'critical'")
    return int((row or {}).get("incident_count") or 0)


def count_stuck_automation_locks() -> int:
    row = query_one("select count(*) lock_count from automation_locks where released_at is null and expires_at <= now()")
    return int((row or {}).get("lock_count") or 0)


def router_agent_recent(context: dict[str, Any], max_age_seconds: int = 180) -> bool:
    last_seen = context.get("last_seen_at")
    if not isinstance(last_seen, datetime):
        return False
    if last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=UTC)
    return last_seen >= now_utc() - timedelta(seconds=max_age_seconds)


def router_command_runner_recent(context: dict[str, Any], max_age_seconds: int = 180) -> bool:
    last_seen = context.get("command_runner_last_seen_at")
    if not isinstance(last_seen, datetime):
        return False
    if last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=UTC)
    return last_seen >= now_utc() - timedelta(seconds=max_age_seconds)


def router_recovery_apply_readiness(router_id: str, profile_id: str, config_version: int, include_backup: bool = True) -> dict[str, Any]:
    context = get_router_apply_context(router_id)
    reasons = router_apply_base_reasons(context)
    channel_id = str(context.get("internet_channel_id") or "")
    expected_profile_id = str(profile_id)
    try:
        expected_version = int(config_version)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="invalid_config_version") from exc

    if str(context.get("vpn_config_id") or "") != expected_profile_id or str(context.get("assigned_vpn_config_id") or "") != expected_profile_id:
        reasons.append("pending_version_scope_mismatch")
    if int(context.get("config_version") or 0) != expected_version:
        reasons.append("pending_version_mismatch")
    if int(context.get("applied_config_version") or 0) >= expected_version:
        reasons.append("pending_version_missing")

    health_status = normalize_health_status(context.get("last_healthcheck_status"))
    if health_status != "profile_path_failed":
        reasons.append("recovery_health_not_profile_path_failed")
    event = latest_profile_path_failure_event(router_id, channel_id) if channel_id else {}
    if not event:
        reasons.append("profile_path_failure_event_missing")
    else:
        if str(event.get("backend_health") or "").lower() != "ok":
            reasons.append("backend_unreachable")
        if not bool_from_payload(event.get("listener_2080"), False):
            reasons.append("mixed_listener_missing")
        if str(event.get("sing_box_status") or "") != "running":
            reasons.append("sing_box_down")
        if not event.get("direct_ip"):
            reasons.append("wan_down")
    if context.get("sing_box_status") != "running":
        reasons.append("sing_box_down")
    if not context.get("agent_token_hash"):
        reasons.append("vpn_agent_down")
    elif not router_command_runner_recent(context):
        reasons.append("command_runner_not_polling")
    if count_router_commands_in_progress(router_id) > 0:
        reasons.append("command_queue_dirty")
    if count_open_critical_incidents(router_id, channel_id) > 0:
        reasons.append("critical_incident_open")
    if count_stuck_automation_locks() > 0:
        reasons.append("active_lock_stuck")
    backup_reasons, backup_state = backup_readiness_reasons(include_backup)
    reasons.extend(backup_reasons)
    return apply_readiness_response(context, reasons, backup_state, "recovery_apply")


def queue_pending_recovery_apply(
    client_id: str,
    site_id: str,
    router_id: str,
    channel_id: str,
    profile_id: str,
    provider_credential_id: str,
    config_version: int,
) -> dict[str, Any]:
    context, reasons = exact_canary_scope_context(client_id, site_id, router_id, channel_id, profile_id, provider_credential_id)
    if not context:
        raise HTTPException(status_code=400, detail={"reasons": reasons})
    secret_readiness = canary_secret_storage_readiness(context)
    if not secret_readiness.get("ready"):
        reasons.append(str(secret_readiness.get("reason") or "secret_storage_unavailable"))
    readiness = router_recovery_apply_readiness(router_id, profile_id, config_version)
    if not readiness.get("enabled"):
        reasons.extend(f"router_not_ready:{reason}" for reason in readiness.get("reasons") or [])
    if reasons:
        raise HTTPException(status_code=400, detail={"reasons": reasons, "readiness": readiness, "secret_storage": secret_readiness})
    apply_context = get_router_apply_context(router_id)
    command_payload = {
        "podkop_url_field": apply_context.get("podkop_url_field"),
        "mixed_proxy_port": int(apply_context.get("mixed_proxy_port") or 2080),
        "url_secret_id": str(apply_context.get("connection_url_secret_id")),
        "rollback_on_fail": True,
        "vpn_config_id": profile_id,
        "recovery_remediation_profile_id": profile_id,
        "phase": "5C.3.1",
        "masked_vpn_url": apply_context.get("connection_url_masked"),
        "config_version": config_version,
    }
    command = create_router_command(router_id, "apply_connection_url", command_payload, channel_id, config_version)
    audit_log(
        "pending_recovery_apply_queued",
        "router",
        router_id,
        {"command_id": str(command["id"]), "profile_id": profile_id, "config_version": config_version, "scope_key": automation_scope_key(router_id, channel_id, profile_id)},
    )
    return sanitize_value({"status": "queued", "command": command, "readiness": readiness, "secret_storage": secret_readiness})


def create_router_command(router_id: str, command_type: str, payload: dict[str, Any], internet_channel_id: str | None = None, config_version: int | None = None) -> dict[str, Any]:
    if command_type not in ALLOWED_COMMAND_TYPES:
        raise HTTPException(status_code=400, detail="command_type_not_allowed")
    row = execute_one(
        "insert into commands(router_id, internet_channel_id, command_type, payload_json, config_version) "
        "values (%s, %s, %s, %s::jsonb, %s) returning *",
        (router_id, internet_channel_id, command_type, json.dumps(sanitize_value(payload)), config_version),
    )
    if not row:
        raise HTTPException(status_code=500, detail="command_create_failed")
    return row


def queue_initial_provision_if_ready(router_id: str) -> dict[str, Any] | None:
    context = get_router_apply_context(router_id)
    if not context.get("internet_channel_id") or not context.get("vpn_config_id") or not context.get("connection_url_secret_id"):
        return None
    existing = query_one(
        "select id from commands where router_id = %s and status in ('queued', 'running') "
        "and command_type in ('initial_provision_podkop_profile', 'apply_connection_url') limit 1",
        (router_id,),
    )
    if existing:
        return None
    command_payload = {
        "podkop_url_field": context.get("podkop_url_field") or "podkop.main.proxy_string",
        "mixed_proxy_port": int(context.get("mixed_proxy_port") or 2080),
        "url_secret_id": str(context.get("connection_url_secret_id")),
        "rollback_on_fail": True,
        "vpn_config_id": str(context.get("vpn_config_id")),
        "initial_provision": True,
        "phase": "initial_enrollment",
        "masked_vpn_url": context.get("connection_url_masked"),
        "config_version": context.get("config_version"),
    }
    command = create_router_command(
        router_id,
        "initial_provision_podkop_profile",
        command_payload,
        str(context.get("internet_channel_id")),
        context.get("config_version"),
    )
    audit_log(
        "initial_provision_command_created",
        "router",
        router_id,
        {"command_id": str(command["id"]), "profile_id": str(context.get("vpn_config_id")), "config_version": context.get("config_version")},
    )
    return command


def normalize_health_status(value: Any) -> str:
    status_value = str(value or "unknown")
    return HEALTH_STATUS_ALIASES.get(status_value, status_value)


def bool_from_payload(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def positive_int(value: Any, default: int, minimum: int = 1, maximum: int = 86400) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, parsed))


def uuid_list_from_payload(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    items = value if isinstance(value, list) else [value]
    parsed: list[str] = []
    for item in items:
        try:
            parsed.append(str(uuid.UUID(str(item))))
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail="invalid_allowlist_uuid") from exc
    return parsed


def uuid_list_from_row(value: Any) -> list[str]:
    if not value:
        return []
    return [str(item) for item in value]


def dangerous_automation_change(current: dict[str, Any], data: dict[str, Any]) -> bool:
    merged = {**WATCHDOG_POLICY_DEFAULTS, **current, **data}
    active_switch_changed = any(
        field in data
        for field in (
            "global_automation_enabled",
            "auto_refresh_allowed",
            "auto_push_allowed",
            "dry_run_only",
            "kill_switch_enabled",
            "mode",
        )
    )
    if not active_switch_changed:
        return False
    if data.get("mode") == "active" or merged.get("mode") == "active":
        return True
    if data.get("global_automation_enabled") or data.get("auto_refresh_allowed") or data.get("auto_push_allowed"):
        return True
    if "dry_run_only" in data and not merged.get("dry_run_only", True):
        return True
    if "kill_switch_enabled" in data and not merged.get("kill_switch_enabled", True):
        return True
    return False


def dangerous_change_confirmed(payload: dict[str, Any]) -> bool:
    return payload.get("confirm_dangerous_change") == ACTIVE_AUTOMATION_CONFIRMATION or payload.get("i_understand_this_can_change_customer_access") is True


def policy_provider_active_possible(policy: dict[str, Any]) -> bool:
    return bool(
        policy.get("enabled")
        and policy.get("global_automation_enabled")
        and policy.get("mode") == "active"
        and policy.get("auto_refresh_allowed")
        and not policy.get("dry_run_only", True)
        and not policy.get("kill_switch_enabled", True)
    )


def automation_scope_key(router_id: str | None, channel_id: str | None, profile_id: str | None) -> str:
    return f"router={router_id or ''}|channel={channel_id or ''}|profile={profile_id or ''}"


def automation_context(router_id: str | None, channel_id: str | None, profile_id: str | None = None) -> dict[str, Any]:
    row = query_one(
        "select ic.id internet_channel_id, ic.client_id, ic.site_id, ic.assigned_vpn_config_id, "
        "coalesce(%s::uuid, rcb.router_id) router_id, vc.id vpn_config_id, vc.stealthsurf_account_id, "
        "ssa.api_key_secret_id provider_key_secret_id, r.agent_token_hash, r.command_runner_last_seen_at "
        "from internet_channels ic "
        "left join router_channel_bindings rcb on rcb.internet_channel_id = ic.id and rcb.is_primary = true and rcb.status = 'active' "
        "left join routers r on r.id = coalesce(%s::uuid, rcb.router_id) "
        "left join vpn_configs vc on vc.id = coalesce(%s::uuid, ic.assigned_vpn_config_id) "
        "left join stealthsurf_accounts ssa on ssa.id = vc.stealthsurf_account_id "
        "where ic.id = %s order by rcb.priority asc limit 1",
        (router_id or None, router_id or None, profile_id or None, channel_id),
    ) if channel_id else None
    if not row:
        return {
            "router_id": router_id or "",
            "internet_channel_id": channel_id or "",
            "vpn_config_id": profile_id or "",
            "client_id": "",
            "site_id": "",
        }
    return {key: (str(value) if isinstance(value, uuid.UUID) else value) for key, value in row.items()}


def automation_allowlist_state(policy: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    requirements = {
        "allowed_client_ids": context.get("client_id"),
        "allowed_site_ids": context.get("site_id"),
        "allowed_router_ids": context.get("router_id"),
        "allowed_channel_ids": context.get("internet_channel_id"),
        "allowed_profile_ids": context.get("vpn_config_id") or context.get("assigned_vpn_config_id"),
    }
    mismatches: list[str] = []
    for field, expected in requirements.items():
        allowed = uuid_list_from_row(policy.get(field))
        if not expected or str(expected) not in allowed:
            mismatches.append(field)
    return {"matched": not mismatches, "mismatches": mismatches}


def get_channel_policy(channel_id: str, create: bool = True) -> dict[str, Any]:
    channel = query_one("select id from internet_channels where id = %s", (channel_id,))
    if not channel:
        raise HTTPException(status_code=404, detail="channel_not_found")
    row = query_one("select * from channel_automation_policies where internet_channel_id = %s", (channel_id,))
    if row or not create:
        return row or {"internet_channel_id": channel_id, **WATCHDOG_POLICY_DEFAULTS}
    row = execute_one(
        "insert into channel_automation_policies(internet_channel_id, enabled, mode, fail_threshold_seconds, check_interval_seconds, "
        "cooldown_seconds, max_attempts_per_window, attempt_window_seconds, min_devices_down, auto_refresh_allowed, auto_push_allowed, dry_run_only) "
        "values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning *",
        (
            channel_id,
            WATCHDOG_POLICY_DEFAULTS["enabled"],
            WATCHDOG_POLICY_DEFAULTS["mode"],
            WATCHDOG_POLICY_DEFAULTS["fail_threshold_seconds"],
            WATCHDOG_POLICY_DEFAULTS["check_interval_seconds"],
            WATCHDOG_POLICY_DEFAULTS["cooldown_seconds"],
            WATCHDOG_POLICY_DEFAULTS["max_attempts_per_window"],
            WATCHDOG_POLICY_DEFAULTS["attempt_window_seconds"],
            WATCHDOG_POLICY_DEFAULTS["min_devices_down"],
            WATCHDOG_POLICY_DEFAULTS["auto_refresh_allowed"],
            WATCHDOG_POLICY_DEFAULTS["auto_push_allowed"],
            WATCHDOG_POLICY_DEFAULTS["dry_run_only"],
        ),
    )
    if not row:
        raise HTTPException(status_code=500, detail="automation_policy_create_failed")
    return row


def policy_update_from_payload(current: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    data = allowed_fields(payload, WATCHDOG_POLICY_FIELDS)
    if "mode" in data and data["mode"] not in {"dry_run", "active"}:
        raise HTTPException(status_code=400, detail="automation_mode_not_allowed")
    for field in ("enabled", "auto_refresh_allowed", "auto_push_allowed", "dry_run_only", "global_automation_enabled", "kill_switch_enabled"):
        if field in data:
            data[field] = bool_from_payload(data[field], bool(current.get(field, WATCHDOG_POLICY_DEFAULTS[field])))
    for field in ("fail_threshold_seconds", "check_interval_seconds", "cooldown_seconds", "max_attempts_per_window", "attempt_window_seconds", "min_devices_down"):
        if field in data:
            data[field] = positive_int(data[field], int(current.get(field) or WATCHDOG_POLICY_DEFAULTS[field]))
    for field in AUTOMATION_UUID_LIST_FIELDS:
        if field in data:
            data[field] = uuid_list_from_payload(data[field])
    if dangerous_automation_change(current, data) and not dangerous_change_confirmed(payload):
        raise HTTPException(status_code=400, detail="phase5b_dangerous_automation_confirmation_required")
    merged = {**WATCHDOG_POLICY_DEFAULTS, **current, **data}
    if merged.get("mode") == "dry_run" and (merged.get("auto_refresh_allowed") or merged.get("auto_push_allowed") or not merged.get("dry_run_only", True)):
        raise HTTPException(status_code=400, detail="active_requires_active_mode")
    return data


def update_channel_policy(channel_id: str, payload: dict[str, Any], user: dict[str, Any], request: Request) -> dict[str, Any]:
    current = get_channel_policy(channel_id)
    data = policy_update_from_payload(current, payload)
    merged = {**WATCHDOG_POLICY_DEFAULTS, **current, **data}
    active_enabled_at = now_utc() if policy_provider_active_possible(merged) and not policy_provider_active_possible(current) else None
    row = execute_one(
        "update channel_automation_policies set enabled = coalesce(%s, enabled), mode = coalesce(%s, mode), "
        "fail_threshold_seconds = coalesce(%s, fail_threshold_seconds), check_interval_seconds = coalesce(%s, check_interval_seconds), "
        "cooldown_seconds = coalesce(%s, cooldown_seconds), max_attempts_per_window = coalesce(%s, max_attempts_per_window), "
        "attempt_window_seconds = coalesce(%s, attempt_window_seconds), min_devices_down = coalesce(%s, min_devices_down), "
        "auto_refresh_allowed = coalesce(%s, auto_refresh_allowed), auto_push_allowed = coalesce(%s, auto_push_allowed), "
        "dry_run_only = coalesce(%s, dry_run_only), global_automation_enabled = coalesce(%s, global_automation_enabled), "
        "kill_switch_enabled = coalesce(%s, kill_switch_enabled), allowed_client_ids = coalesce(%s, allowed_client_ids), "
        "allowed_site_ids = coalesce(%s, allowed_site_ids), allowed_router_ids = coalesce(%s, allowed_router_ids), "
        "allowed_channel_ids = coalesce(%s, allowed_channel_ids), allowed_profile_ids = coalesce(%s, allowed_profile_ids), "
        "active_enabled_at = coalesce(%s, active_enabled_at), updated_at = now() where internet_channel_id = %s returning *",
        (
            data.get("enabled"),
            data.get("mode"),
            data.get("fail_threshold_seconds"),
            data.get("check_interval_seconds"),
            data.get("cooldown_seconds"),
            data.get("max_attempts_per_window"),
            data.get("attempt_window_seconds"),
            data.get("min_devices_down"),
            data.get("auto_refresh_allowed"),
            data.get("auto_push_allowed"),
            data.get("dry_run_only"),
            data.get("global_automation_enabled"),
            data.get("kill_switch_enabled"),
            data.get("allowed_client_ids"),
            data.get("allowed_site_ids"),
            data.get("allowed_router_ids"),
            data.get("allowed_channel_ids"),
            data.get("allowed_profile_ids"),
            active_enabled_at,
            channel_id,
        ),
    )
    if not row:
        raise HTTPException(status_code=500, detail="automation_policy_update_failed")
    if not current.get("enabled") and row.get("enabled"):
        audit_log("watchdog_enabled_dry_run", "internet_channel", channel_id, {"policy_id": str(row["id"]), "dry_run_only": bool(row.get("dry_run_only", True)), "mode": row.get("mode")}, str(user["id"]), request.client.host if request.client else None)
        execute("update routers set watchdog_status = 'dry_run_enabled', updated_at = now() where id in (select router_id from router_channel_bindings where internet_channel_id = %s and status = 'active')", (channel_id,))
    elif current.get("enabled") and not row.get("enabled"):
        audit_log("watchdog_disabled", "internet_channel", channel_id, {"policy_id": str(row["id"])}, str(user["id"]), request.client.host if request.client else None)
        execute("update routers set watchdog_status = 'disabled', watchdog_consecutive_failures = 0, watchdog_failed_seconds = 0, updated_at = now() where id in (select router_id from router_channel_bindings where internet_channel_id = %s and status = 'active')", (channel_id,))
    if policy_provider_active_possible(row) and not policy_provider_active_possible(current):
        audit_log("active_automation_scope_enabled", "internet_channel", channel_id, {"policy_id": str(row["id"]), "active_enabled_at": row.get("active_enabled_at")}, str(user["id"]), request.client.host if request.client else None)
    if row.get("kill_switch_enabled") and not current.get("kill_switch_enabled", True):
        audit_log("active_automation_kill_switch_enabled", "internet_channel", channel_id, {"policy_id": str(row["id"])}, str(user["id"]), request.client.host if request.client else None)
    return row


def primary_channel_for_router(router_id: str) -> dict[str, Any] | None:
    return query_one(
        "select ic.id internet_channel_id, ic.assigned_vpn_config_id, vc.config_version assigned_config_version "
        "from router_channel_bindings rcb join internet_channels ic on ic.id = rcb.internet_channel_id "
        "left join vpn_configs vc on vc.id = ic.assigned_vpn_config_id "
        "where rcb.router_id = %s and rcb.is_primary = true and rcb.status = 'active' order by rcb.priority asc limit 1",
        (router_id,),
    )


def watchdog_policy_for_router(router_id: str) -> dict[str, Any]:
    channel = primary_channel_for_router(router_id)
    if not channel or not channel.get("internet_channel_id"):
        return {"enabled": False, "reason": "channel_not_bound", **WATCHDOG_POLICY_DEFAULTS}
    policy = get_channel_policy(str(channel["internet_channel_id"]))
    effective_enabled = bool(policy.get("enabled") and policy.get("mode") in {"dry_run", "active"})
    stale_command = stale_running_command_for_router(router_id)
    return {
        **policy,
        "enabled": effective_enabled,
        "policy_enabled": bool(policy.get("enabled")),
        "router_id": router_id,
        "internet_channel_id": str(channel["internet_channel_id"]),
        "assigned_vpn_config_id": str(channel["assigned_vpn_config_id"] or ""),
        "assigned_config_version": channel.get("assigned_config_version"),
        "stale_running_command_id": str(stale_command.get("id")) if stale_command else "",
        "stale_running_command_age_seconds": int(stale_command.get("age_seconds") or 0) if stale_command else 0,
        "command_runner_restart_after_seconds": ROUTER_COMMAND_RUNNING_TIMEOUT_SECONDS,
        "apply_timeout_seconds": ROUTER_COMMAND_APPLY_TIMEOUT_SECONDS,
        "reason": "enabled" if effective_enabled else "policy_disabled",
    }


def watchdog_policy_text(policy: dict[str, Any]) -> str:
    fields = {
        "ENABLED": 1 if policy.get("enabled") else 0,
        "MODE": policy.get("mode") or "dry_run",
        "DRY_RUN_ONLY": 1 if policy.get("dry_run_only") else 0,
        "GLOBAL_AUTOMATION_ENABLED": 1 if policy.get("global_automation_enabled") else 0,
        "KILL_SWITCH_ENABLED": 1 if policy.get("kill_switch_enabled", True) else 0,
        "AUTO_REFRESH_ALLOWED": 1 if policy.get("auto_refresh_allowed") else 0,
        "AUTO_PUSH_ALLOWED": 1 if policy.get("auto_push_allowed") else 0,
        "FAIL_THRESHOLD_SECONDS": policy.get("fail_threshold_seconds") or 15,
        "CHECK_INTERVAL_SECONDS": policy.get("check_interval_seconds") or 5,
        "COOLDOWN_SECONDS": policy.get("cooldown_seconds") or 120,
        "MAX_ATTEMPTS_PER_WINDOW": policy.get("max_attempts_per_window") or 3,
        "ATTEMPT_WINDOW_SECONDS": policy.get("attempt_window_seconds") or 900,
        "MIN_DEVICES_DOWN": policy.get("min_devices_down") or 1,
        "INTERNET_CHANNEL_ID": policy.get("internet_channel_id") or "",
        "ASSIGNED_CONFIG_VERSION": policy.get("assigned_config_version") or "",
        "STALE_RUNNING_COMMAND_ID": policy.get("stale_running_command_id") or "",
        "STALE_RUNNING_COMMAND_AGE_SECONDS": policy.get("stale_running_command_age_seconds") or 0,
        "COMMAND_RUNNER_RESTART_AFTER_SECONDS": policy.get("command_runner_restart_after_seconds") or ROUTER_COMMAND_RUNNING_TIMEOUT_SECONDS,
        "APPLY_TIMEOUT_SECONDS": policy.get("apply_timeout_seconds") or ROUTER_COMMAND_APPLY_TIMEOUT_SECONDS,
        "REASON": policy.get("reason") or "unknown",
    }
    return "\n".join(f"{key}={value}" for key, value in fields.items()) + "\n"


def active_devices_down_count(channel_id: str, incident_type: str) -> int:
    row = query_one(
        "select count(distinct router_id) devices_down from incidents "
        "where internet_channel_id = %s and incident_type = %s and status in ('open', 'acknowledged')",
        (channel_id, incident_type),
    )
    return int((row or {}).get("devices_down") or 0)


def decision_attempt_state(policy: dict[str, Any], channel_id: str, options: dict[str, Any] | None = None) -> dict[str, Any]:
    options = options or {}
    window_seconds = int(policy.get("attempt_window_seconds") or WATCHDOG_POLICY_DEFAULTS["attempt_window_seconds"])
    cooldown_seconds = int(policy.get("cooldown_seconds") or WATCHDOG_POLICY_DEFAULTS["cooldown_seconds"])
    max_attempts = int(policy.get("max_attempts_per_window") or WATCHDOG_POLICY_DEFAULTS["max_attempts_per_window"])
    rows = query_all(
        "select created_at from automation_decisions where internet_channel_id = %s and would_refresh = true "
        "and decision_mode = 'dry_run' and created_at > now() - (%s::text || ' seconds')::interval order by created_at desc",
        (channel_id, window_seconds),
    )
    simulated_prior = positive_int(options.get("simulate_prior_attempts"), 0, minimum=0, maximum=100) if "simulate_prior_attempts" in options else 0
    attempts_used = len(rows) + simulated_prior
    latest = rows[0]["created_at"] if rows else None
    if options.get("simulate_last_attempt_seconds_ago") is not None:
        latest = now_utc() - timedelta(seconds=positive_int(options.get("simulate_last_attempt_seconds_ago"), 0, minimum=0, maximum=86400))
    cooldown_active = False
    if latest and not options.get("ignore_cooldown"):
        if latest.tzinfo is None:
            latest = latest.replace(tzinfo=UTC)
        cooldown_active = latest > now_utc() - timedelta(seconds=cooldown_seconds)
    attempts_remaining = max(0, max_attempts - attempts_used)
    return {
        "attempts_used": attempts_used,
        "attempts_remaining": attempts_remaining,
        "cooldown_active": cooldown_active,
        "attempt_limit_active": attempts_remaining <= 0,
    }


def active_attempt_state(policy: dict[str, Any], scope_key: str, options: dict[str, Any] | None = None) -> dict[str, Any]:
    options = options or {}
    window_seconds = int(policy.get("attempt_window_seconds") or WATCHDOG_POLICY_DEFAULTS["attempt_window_seconds"])
    cooldown_seconds = int(policy.get("cooldown_seconds") or WATCHDOG_POLICY_DEFAULTS["cooldown_seconds"])
    max_attempts = int(policy.get("max_attempts_per_window") or WATCHDOG_POLICY_DEFAULTS["max_attempts_per_window"])
    active_enabled_at = policy.get("active_enabled_at") or now_utc()
    reset_row = query_one("select max(reset_after) reset_after from automation_counter_resets where scope_key = %s", (scope_key,))
    reset_after = (reset_row or {}).get("reset_after")
    if reset_after and reset_after > active_enabled_at:
        active_enabled_at = reset_after
    rows = query_all(
        "select created_at from automation_actions where concat('router=', router_id::text, '|channel=', internet_channel_id::text, '|profile=', vpn_config_id::text) = %s "
        "and actual_refresh_executed = true and is_simulation = false and created_at >= %s "
        "and created_at > now() - (%s::text || ' seconds')::interval order by created_at desc",
        (scope_key, active_enabled_at, window_seconds),
    )
    attempts_used = len(rows)
    latest = rows[0]["created_at"] if rows else None
    if options.get("simulate_active_last_attempt_seconds_ago") is not None:
        latest = now_utc() - timedelta(seconds=positive_int(options.get("simulate_active_last_attempt_seconds_ago"), 0, minimum=0, maximum=86400))
    cooldown_active = False
    if latest and not options.get("ignore_cooldown"):
        if latest.tzinfo is None:
            latest = latest.replace(tzinfo=UTC)
        cooldown_active = latest > now_utc() - timedelta(seconds=cooldown_seconds)
    attempts_remaining = max(0, max_attempts - attempts_used)
    return {
        "attempts_used": attempts_used,
        "attempts_remaining": attempts_remaining,
        "cooldown_active": cooldown_active,
        "attempt_limit_active": attempts_remaining <= 0,
        "active_enabled_at": active_enabled_at,
    }


def create_automation_action(incident: dict[str, Any], decision: dict[str, Any], state: str = "observed_failure") -> dict[str, Any]:
    if state not in ACTIVE_AUTOMATION_STATES:
        raise HTTPException(status_code=500, detail="automation_state_invalid")
    row = execute_one(
        "insert into automation_actions(incident_id, router_id, internet_channel_id, vpn_config_id, policy_id, state, state_history, "
        "eligibility_json, dry_run, is_simulation, created_at, updated_at) "
        "values (%s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb, %s, %s, now(), now()) returning *",
        (
            incident.get("id"),
            decision.get("selected_device_id") or incident.get("router_id"),
            decision.get("selected_channel_id") or incident.get("internet_channel_id"),
            decision.get("selected_profile_id") or None,
            decision.get("policy_id") or None,
            state,
            json.dumps([{"state": state, "at": now_utc().isoformat(), "reason": decision.get("reason")}]),
            json.dumps(sanitize_value(decision)),
            bool(decision.get("decision_mode") == "dry_run"),
            bool(decision.get("is_simulation")),
        ),
    )
    if not row:
        raise HTTPException(status_code=500, detail="automation_action_create_failed")
    execute(
        "update channel_automation_policies set last_active_action_id = %s, last_active_state = %s, updated_at = now() where id = %s",
        (row["id"], state, decision.get("policy_id")),
    )
    audit_log("automation_action_created", "automation_action", str(row["id"]), {"state": state, "scope_key": decision.get("scope_key")})
    return row


def append_automation_state(action_id: str, state: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
    if state not in ACTIVE_AUTOMATION_STATES:
        raise HTTPException(status_code=500, detail="automation_state_invalid")
    event = {"state": state, "at": now_utc().isoformat(), **sanitize_value(metadata or {})}
    row = execute_one(
        "update automation_actions set previous_state = state, state = %s, "
        "state_history = state_history || %s::jsonb, updated_at = now(), "
        "finished_at = case when %s in ('refresh_failed','push_failed','healthcheck_failed','success_verified','blocked_by_policy','blocked_by_kill_switch','blocked_by_cooldown','blocked_by_attempt_limit','blocked_by_allowlist','blocked_by_ineligible_health_status','rollback_failed','rollback_succeeded') then now() else finished_at end "
        "where id = %s returning *",
        (state, json.dumps([event]), state, action_id),
    )
    if not row:
        raise HTTPException(status_code=404, detail="automation_action_not_found")
    execute(
        "update channel_automation_policies set last_active_action_id = %s, last_active_state = %s, updated_at = now() where id = %s",
        (action_id, state, row.get("policy_id")),
    )
    audit_log("automation_action_state_changed", "automation_action", action_id, {"state": state, **(metadata or {})})
    return row


def acquire_automation_lock(router_id: str, channel_id: str, profile_id: str, action_id: str, owner: str = "watchdog") -> dict[str, Any] | None:
    scope_key = automation_scope_key(router_id, channel_id, profile_id)
    execute("delete from automation_locks where scope_key = %s and (released_at is not null or expires_at < now())", (scope_key,))
    return execute_one(
        "insert into automation_locks(scope_key, router_id, internet_channel_id, vpn_config_id, action_id, owner, expires_at) "
        "values (%s, %s, %s, %s, %s, %s, now() + (%s::text || ' seconds')::interval) "
        "on conflict (scope_key) do nothing returning *",
        (scope_key, router_id, channel_id, profile_id, action_id, owner, ACTIVE_LOCK_TTL_SECONDS),
    )


def release_automation_lock(scope_key: str) -> None:
    execute("update automation_locks set released_at = now(), updated_at = now() where scope_key = %s and released_at is null", (scope_key,))


def evaluate_auto_refresh_decision(incident: dict[str, Any], options: dict[str, Any] | None = None) -> dict[str, Any]:
    options = options or {}
    source = options.get("source") or incident.get("source") or "watchdog"
    is_simulation = bool(options.get("is_simulation") or source == "simulation")
    incident_type = normalize_health_status(incident.get("incident_type") or incident.get("health_status"))
    channel_id = str(incident.get("internet_channel_id") or "")
    router_id = str(incident.get("router_id") or "")
    policy = get_channel_policy(channel_id) if channel_id else {**WATCHDOG_POLICY_DEFAULTS, "internet_channel_id": None}
    context = automation_context(router_id or None, channel_id or None)
    selected_profile_id = str(context.get("vpn_config_id") or context.get("assigned_vpn_config_id") or "")
    router_id = str(router_id or context.get("router_id") or "")
    context["router_id"] = router_id
    context["vpn_config_id"] = selected_profile_id
    if router_id:
        expire_stale_router_commands(router_id)
    down_count = active_devices_down_count(channel_id, incident_type) if channel_id else 0
    scope_key = automation_scope_key(router_id, channel_id, selected_profile_id)
    dry_attempt_state = decision_attempt_state(policy, channel_id, options) if channel_id else {"attempts_used": 0, "attempts_remaining": 0, "cooldown_active": False, "attempt_limit_active": False}
    active_policy_considered = bool(policy.get("mode") == "active" and not is_simulation)
    active_counter_state = active_attempt_state(policy, scope_key, options) if active_policy_considered and router_id and channel_id and selected_profile_id else {"attempts_used": 0, "attempts_remaining": int(policy.get("max_attempts_per_window") or 0), "cooldown_active": False, "attempt_limit_active": False, "active_enabled_at": policy.get("active_enabled_at")}
    allowlist = automation_allowlist_state(policy, context)
    eligible = incident_type == "profile_path_failed"
    would_refresh = False
    reason = "health_status_not_eligible"
    state = "blocked_by_ineligible_health_status"
    decision_mode = "active" if active_policy_considered else "dry_run"
    provider_gate_reasons: list[str] = []
    push_gate_reasons: list[str] = []
    active_eligible = False
    auto_push_eligible = False
    if eligible:
        if not policy.get("enabled"):
            reason = "policy_disabled"
            state = "blocked_by_policy"
        elif not selected_profile_id:
            reason = "access_profile_not_assigned"
            state = "blocked_by_policy"
        elif not router_id:
            reason = "device_not_selected"
            state = "blocked_by_policy"
        elif down_count < int(policy.get("min_devices_down") or 1):
            reason = "min_devices_down_not_reached"
            state = "blocked_by_policy"
        elif active_policy_considered:
            would_refresh = True
            if policy.get("kill_switch_enabled", True):
                provider_gate_reasons.append("blocked_by_kill_switch")
            if not policy.get("global_automation_enabled"):
                provider_gate_reasons.append("global_automation_disabled")
            if policy.get("mode") != "active":
                provider_gate_reasons.append("active_mode_disabled")
            if policy.get("dry_run_only", True):
                provider_gate_reasons.append("dry_run_only")
            if not policy.get("auto_refresh_allowed"):
                provider_gate_reasons.append("auto_refresh_not_allowed")
            if not allowlist["matched"]:
                provider_gate_reasons.append("blocked_by_allowlist")
            if not context.get("agent_token_hash"):
                provider_gate_reasons.append("vpn_agent_down")
            elif not router_command_runner_recent(context):
                provider_gate_reasons.append("command_runner_not_polling")
            elif count_router_commands_in_progress(router_id) > 0:
                provider_gate_reasons.append("command_queue_dirty")
            if active_counter_state["cooldown_active"]:
                provider_gate_reasons.append("blocked_by_cooldown")
            if active_counter_state["attempt_limit_active"]:
                provider_gate_reasons.append("blocked_by_attempt_limit")
            if not context.get("stealthsurf_account_id"):
                provider_gate_reasons.append("provider_account_missing")
            if not context.get("provider_key_secret_id"):
                provider_gate_reasons.append("provider_api_key_missing")
            if provider_gate_reasons:
                reason = provider_gate_reasons[0]
                if reason == "blocked_by_kill_switch":
                    state = "blocked_by_kill_switch"
                elif reason == "blocked_by_allowlist":
                    state = "blocked_by_allowlist"
                elif reason == "blocked_by_cooldown":
                    state = "blocked_by_cooldown"
                elif reason == "blocked_by_attempt_limit":
                    state = "blocked_by_attempt_limit"
                else:
                    state = "blocked_by_policy"
            else:
                active_eligible = True
                reason = "eligible_for_refresh"
                state = "eligible_for_refresh"
                if policy.get("kill_switch_enabled", True):
                    push_gate_reasons.append("blocked_by_kill_switch")
                if not policy.get("auto_push_allowed"):
                    push_gate_reasons.append("auto_push_not_allowed")
                if policy.get("dry_run_only", True):
                    push_gate_reasons.append("dry_run_only")
                if not allowlist["matched"]:
                    push_gate_reasons.append("blocked_by_allowlist")
                auto_push_eligible = not push_gate_reasons
        elif dry_attempt_state["cooldown_active"]:
            reason = "dry_run_would_be_blocked_by_cooldown"
            state = "blocked_by_cooldown"
        elif dry_attempt_state["attempt_limit_active"]:
            reason = "dry_run_would_be_blocked_by_attempt_limit"
            state = "blocked_by_attempt_limit"
        else:
            would_refresh = True
            reason = "dry_run_only" if policy.get("dry_run_only") else "phase5a_execution_disabled"
            state = "blocked_by_policy"
    blocked_by_policy = bool(
        (decision_mode == "dry_run" and would_refresh)
        or (decision_mode == "active" and would_refresh and not active_eligible)
    )
    return {
        "would_refresh": would_refresh,
        "reason": reason,
        "state": state,
        "decision_mode": decision_mode,
        "blocked_by_policy": blocked_by_policy,
        "cooldown_active": active_counter_state["cooldown_active"] if decision_mode == "active" else dry_attempt_state["cooldown_active"],
        "attempt_limit_active": active_counter_state["attempt_limit_active"] if decision_mode == "active" else dry_attempt_state["attempt_limit_active"],
        "attempts_remaining": active_counter_state["attempts_remaining"] if decision_mode == "active" else dry_attempt_state["attempts_remaining"],
        "attempts_used": active_counter_state["attempts_used"] if decision_mode == "active" else dry_attempt_state["attempts_used"],
        "dry_run_attempts_used": dry_attempt_state["attempts_used"],
        "active_attempts_used": active_counter_state["attempts_used"],
        "active_enabled_at": active_counter_state.get("active_enabled_at"),
        "selected_profile_id": selected_profile_id,
        "selected_device_id": router_id,
        "selected_channel_id": channel_id,
        "policy_id": str(policy.get("id")) if policy.get("id") else None,
        "scope_key": scope_key,
        "is_simulation": is_simulation,
        "active_eligible": active_eligible,
        "provider_refresh_allowed": active_eligible,
        "auto_push_eligible": auto_push_eligible,
        "provider_gate_reasons": provider_gate_reasons,
        "auto_push_gate_reasons": push_gate_reasons,
        "allowlist_matched": allowlist["matched"],
        "allowlist_mismatches": allowlist["mismatches"],
        "actual_refresh_executed": False,
        "actual_push_executed": False,
        "dry_run_only": bool(policy.get("dry_run_only")),
        "global_automation_enabled": bool(policy.get("global_automation_enabled")),
        "kill_switch_enabled": bool(policy.get("kill_switch_enabled", True)),
        "auto_refresh_allowed": bool(policy.get("auto_refresh_allowed")),
        "auto_push_allowed": bool(policy.get("auto_push_allowed")),
    }


def record_decision(incident: dict[str, Any], decision: dict[str, Any], source: str) -> dict[str, Any] | None:
    row = execute_one(
        "insert into automation_decisions(incident_id, router_id, internet_channel_id, vpn_config_id, decision_json, would_refresh, "
        "blocked_by_policy, cooldown_active, attempt_limit_active, actual_refresh_executed, actual_push_executed, reason, source, decision_mode, scope_key) "
        "values (%s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s, false, false, %s, %s, %s, %s) returning *",
        (
            incident.get("id"),
            incident.get("router_id"),
            incident.get("internet_channel_id"),
            decision.get("selected_profile_id") or None,
            json.dumps(sanitize_value(decision)),
            bool(decision.get("would_refresh")),
            bool(decision.get("blocked_by_policy")),
            bool(decision.get("cooldown_active")),
            bool(decision.get("attempt_limit_active")),
            decision.get("reason"),
            source,
            decision.get("decision_mode") or "dry_run",
            decision.get("scope_key"),
        ),
    )
    mode = decision.get("decision_mode") or "dry_run"
    audit_log(f"{mode}_decision_evaluated", "incident", str(incident.get("id")), decision)
    if decision.get("would_refresh"):
        audit_log(f"{mode}_would_refresh", "incident", str(incident.get("id")), decision)
    if decision.get("blocked_by_policy"):
        audit_log(f"{mode}_blocked_by_policy", "incident", str(incident.get("id")), decision)
    if decision.get("cooldown_active"):
        audit_log(f"{mode}_blocked_by_cooldown", "incident", str(incident.get("id")), decision)
    if decision.get("attempt_limit_active"):
        audit_log(f"{mode}_blocked_by_attempt_limit", "incident", str(incident.get("id")), decision)
    return row


def create_incident_task(incident: dict[str, Any], decision: dict[str, Any], source: str) -> dict[str, Any] | None:
    return execute_one(
        "insert into commands(router_id, internet_channel_id, command_type, payload_json, status, result_status, result, started_at, finished_at, completed_at, updated_at) "
        "values (%s, %s, 'dry_run_auto_refresh_decision', %s::jsonb, 'completed', %s, %s::jsonb, now(), now(), now(), now()) returning *",
        (
            incident.get("router_id"),
            incident.get("internet_channel_id"),
            json.dumps(sanitize_value({"incident_id": str(incident.get("id")), "source": source})),
            decision.get("reason"),
            json.dumps(sanitize_value(decision)),
        ),
    )


def require_uuid(value: str, field: str) -> str:
    try:
        return str(uuid.UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"invalid_{field}") from exc


def latest_successful_backup(max_age_seconds: int = CANARY_BACKUP_MAX_AGE_SECONDS) -> dict[str, Any] | None:
    return query_one(
        "select * from backups where status = 'success' and coalesce(finished_at, created_at) >= now() - (%s::text || ' seconds')::interval "
        "and coalesce(file_name, remote_path, '') <> '' order by coalesce(finished_at, created_at) desc limit 1",
        (max_age_seconds,),
    )


def exact_canary_scope_context(client_id: str, site_id: str, router_id: str, channel_id: str, profile_id: str, provider_credential_id: str) -> tuple[dict[str, Any] | None, list[str]]:
    ids = {
        "client_id": require_uuid(client_id, "client_id"),
        "site_id": require_uuid(site_id, "site_id"),
        "router_id": require_uuid(router_id, "router_id"),
        "channel_id": require_uuid(channel_id, "channel_id"),
        "profile_id": require_uuid(profile_id, "profile_id"),
        "provider_credential_id": require_uuid(provider_credential_id, "provider_credential_id"),
    }
    row = query_one(
        "select c.id client_id, s.id site_id, r.id router_id, ic.id internet_channel_id, vc.id vpn_config_id, "
        "vc.stealthsurf_account_id provider_credential_id, vc.connection_url_secret_id, vc.connection_url_masked, vc.config_version, "
        "vc.stealthsurf_config_id, vc.external_config_id, vc.location_id, vc.server_id, vc.protocol, "
        "ssa.api_key_secret_id provider_key_secret_id, r.status router_status, r.podkop_status, r.sing_box_status, "
        "r.last_healthcheck_status, r.watchdog_status, r.watchdog_consecutive_failures, r.applied_config_version, "
        "ic.assigned_vpn_config_id "
        "from clients c "
        "join sites s on s.client_id = c.id and s.id = %s "
        "join internet_channels ic on (ic.client_id = c.id or ic.client_id is null) and ic.site_id = s.id and ic.id = %s "
        "join router_channel_bindings rcb on rcb.internet_channel_id = ic.id and rcb.router_id = %s and rcb.is_primary = true and rcb.status = 'active' "
        "join routers r on r.id = rcb.router_id and (r.client_id = c.id or r.client_id is null) and (r.site_id = s.id or r.site_id is null) "
        "join vpn_configs vc on vc.id = %s and vc.id = ic.assigned_vpn_config_id "
        "left join stealthsurf_accounts ssa on ssa.id = vc.stealthsurf_account_id "
        "where c.id = %s",
        (ids["site_id"], ids["channel_id"], ids["router_id"], ids["profile_id"], ids["client_id"]),
    )
    if not row:
        return None, ["exact_scope_not_matched"]
    context = {key: (str(value) if isinstance(value, uuid.UUID) else value) for key, value in row.items()}
    reasons: list[str] = []
    if str(context.get("provider_credential_id") or "") != ids["provider_credential_id"]:
        reasons.append("provider_credential_mismatch")
    router_count = query_one(
        "select count(*) active_router_count from router_channel_bindings where internet_channel_id = %s and status = 'active' and is_primary = true",
        (ids["channel_id"],),
    )
    channel_count = query_one(
        "select count(*) assigned_channel_count from internet_channels where assigned_vpn_config_id = %s",
        (ids["profile_id"],),
    )
    if int((router_count or {}).get("active_router_count") or 0) != 1:
        reasons.append("channel_active_router_count_not_one")
    if int((channel_count or {}).get("assigned_channel_count") or 0) != 1:
        reasons.append("profile_assigned_channel_count_not_one")
    if not context.get("provider_key_secret_id"):
        reasons.append("provider_api_key_missing")
    if not context.get("connection_url_secret_id"):
        reasons.append("access_profile_secret_missing")
    if not (context.get("stealthsurf_config_id") or context.get("external_config_id")):
        reasons.append("provider_config_id_missing")
    if not any(context.get(field) for field in ("location_id", "server_id", "protocol")):
        reasons.append("provider_refresh_payload_empty")
    return context, reasons


def canary_policy_is_safe(policy: dict[str, Any]) -> bool:
    return bool(
        (policy.get("mode") or "dry_run") == "dry_run"
        and policy.get("dry_run_only", True)
        and policy.get("kill_switch_enabled", True)
        and not policy.get("global_automation_enabled", False)
        and not policy.get("auto_refresh_allowed", False)
        and not policy.get("auto_push_allowed", False)
    )


def active_lock_for_scope(scope_key: str) -> dict[str, Any] | None:
    return query_one("select * from automation_locks where scope_key = %s and released_at is null and expires_at > now()", (scope_key,))


def running_action_for_scope(scope_key: str) -> dict[str, Any] | None:
    return query_one(
        "select * from automation_actions where concat('router=', router_id::text, '|channel=', internet_channel_id::text, '|profile=', vpn_config_id::text) = %s "
        "and state not in ('refresh_failed','push_failed','healthcheck_failed','rollback_failed','rollback_succeeded','success_verified','blocked_by_policy','blocked_by_kill_switch','blocked_by_cooldown','blocked_by_attempt_limit','blocked_by_allowlist','blocked_by_ineligible_health_status') "
        "and finished_at is null order by created_at desc limit 1",
        (scope_key,),
    )


def canary_secret_storage_readiness(context: dict[str, Any]) -> dict[str, Any]:
    readiness: dict[str, Any] = {
        "ready": False,
        "reason": None,
        "secret_storage_initialized": False,
        "provider_credential_decrypt_probe": "not_run",
        "access_url_decrypt_probe": "not_run",
        "encryption_self_check": "not_run",
    }
    try:
        initialize_secret_storage(require_existing_key=True)
        readiness["secret_storage_initialized"] = True
    except HTTPException as exc:
        detail = str(exc.detail)
        readiness["reason"] = "secret_storage_recovery_mode" if detail == "secret_storage_recovery_mode" else "secret_storage_unavailable"
        return readiness
    provider_secret_id = context.get("provider_key_secret_id")
    if not provider_secret_id:
        readiness["reason"] = "provider_api_key_missing"
        return readiness
    try:
        if not get_secret(str(provider_secret_id)):
            readiness["reason"] = "credential_decrypt_failed"
            return readiness
        readiness["provider_credential_decrypt_probe"] = "pass"
    except HTTPException as exc:
        readiness["reason"] = "credential_decrypt_failed" if str(exc.detail) == "secret_decrypt_failed" else "secret_storage_unavailable"
        return readiness
    access_secret_id = context.get("connection_url_secret_id")
    if not access_secret_id:
        readiness["reason"] = "access_profile_secret_missing"
        return readiness
    try:
        current_url = get_secret(str(access_secret_id))
        if not current_url or not is_allowed_vpn_url(current_url):
            readiness["reason"] = "access_url_decrypt_failed"
            return readiness
        readiness["access_url_decrypt_probe"] = "pass"
    except HTTPException as exc:
        readiness["reason"] = "access_url_decrypt_failed" if str(exc.detail) == "secret_decrypt_failed" else "secret_storage_unavailable"
        return readiness
    try:
        probe = "canary-secret-storage-self-check"
        encrypted_probe = encrypt_secret(probe)
        if decrypt_secret(encrypted_probe) != probe:
            readiness["reason"] = "access_url_encrypt_failed"
            return readiness
        readiness["encryption_self_check"] = "pass"
    except HTTPException:
        readiness["reason"] = "access_url_encrypt_failed"
        return readiness
    readiness["ready"] = True
    return readiness


def controlled_canary_preflight(
    client_id: str,
    site_id: str,
    router_id: str,
    channel_id: str,
    profile_id: str,
    provider_credential_id: str,
    max_backup_age_seconds: int = CANARY_BACKUP_MAX_AGE_SECONDS,
) -> dict[str, Any]:
    context, reasons = exact_canary_scope_context(client_id, site_id, router_id, channel_id, profile_id, provider_credential_id)
    if context:
        router_id = str(context["router_id"])
        channel_id = str(context["internet_channel_id"])
        profile_id = str(context["vpn_config_id"])
    scope_key = automation_scope_key(router_id, channel_id, profile_id)
    policy = get_channel_policy(channel_id, create=True)
    if not canary_policy_is_safe(policy):
        reasons.append("policy_not_safe_before_canary")
    backup = latest_successful_backup(max_backup_age_seconds)
    if not backup:
        reasons.append("fresh_successful_backup_missing")
    secret_readiness: dict[str, Any] = {"ready": False, "reason": "scope_not_valid"}
    if context:
        secret_readiness = canary_secret_storage_readiness(context)
        if not secret_readiness.get("ready"):
            reasons.append(str(secret_readiness.get("reason") or "secret_storage_unavailable"))
    readiness: dict[str, Any] = {"enabled": False, "reasons": ["scope_not_valid"], "backup_status": None}
    if context:
        readiness = router_apply_readiness(router_id, include_backup=False)
        if not readiness.get("enabled"):
            reasons.extend(f"router_not_ready:{reason}" for reason in readiness.get("reasons") or [])
    lock = active_lock_for_scope(scope_key)
    if lock:
        reasons.append("active_lock_already_held")
    running_action = running_action_for_scope(scope_key)
    if running_action:
        reasons.append("active_action_already_running")
    return sanitize_value(
        {
            "status": "ready" if not reasons else "blocked",
            "ready": not reasons,
            "reasons": reasons,
            "scope_key": scope_key,
            "context": context,
            "policy": policy,
            "policy_safe_before_canary": canary_policy_is_safe(policy),
            "backup": backup,
            "backup_max_age_seconds": max_backup_age_seconds,
            "secret_storage": secret_readiness,
            "router_readiness": readiness,
            "active_lock": lock,
            "running_action": running_action,
            "provider_patch_cap": 1,
            "router_apply_cap": 1,
        }
    )


def restore_safe_canary_guardrails(channel_id: str) -> None:
    execute(
        "update channel_automation_policies set enabled = true, mode = 'dry_run', dry_run_only = true, global_automation_enabled = false, "
        "auto_refresh_allowed = false, auto_push_allowed = false, kill_switch_enabled = true, allowed_client_ids = '{}'::uuid[], "
        "allowed_site_ids = '{}'::uuid[], allowed_router_ids = '{}'::uuid[], allowed_channel_ids = '{}'::uuid[], "
        "allowed_profile_ids = '{}'::uuid[], active_enabled_at = null, updated_at = now() where internet_channel_id = %s",
        (channel_id,),
    )
    audit_log("controlled_canary_guardrails_restored", "internet_channel", channel_id, {"mode": "dry_run", "kill_switch_enabled": True})


def open_canary_guardrails(context: dict[str, Any]) -> dict[str, Any]:
    row = execute_one(
        "update channel_automation_policies set enabled = true, mode = 'active', dry_run_only = false, global_automation_enabled = true, "
        "auto_refresh_allowed = true, auto_push_allowed = true, kill_switch_enabled = false, allowed_client_ids = %s, "
        "allowed_site_ids = %s, allowed_router_ids = %s, allowed_channel_ids = %s, allowed_profile_ids = %s, active_enabled_at = now(), updated_at = now() "
        "where internet_channel_id = %s returning *",
        (
            [context["client_id"]],
            [context["site_id"]],
            [context["router_id"]],
            [context["internet_channel_id"]],
            [context["vpn_config_id"]],
            context["internet_channel_id"],
        ),
    )
    if not row:
        raise HTTPException(status_code=500, detail="canary_policy_open_failed")
    audit_log("controlled_canary_guardrails_opened", "internet_channel", str(context["internet_channel_id"]), {"scope_key": automation_scope_key(str(context["router_id"]), str(context["internet_channel_id"]), str(context["vpn_config_id"])), "provider_patch_cap": 1, "router_apply_cap": 1})
    return row


def wait_for_canary_action(action_id: str, wait_seconds: int) -> dict[str, Any]:
    deadline = time.monotonic() + max(1, wait_seconds)
    latest = query_one("select * from automation_actions where id = %s", (action_id,))
    while time.monotonic() < deadline:
        latest = query_one("select * from automation_actions where id = %s", (action_id,))
        if latest and latest.get("state") in CANARY_TERMINAL_STATES:
            return latest
        time.sleep(2)
    if not latest:
        raise HTTPException(status_code=404, detail="canary_action_not_found")
    command_id = latest.get("push_command_id")
    if command_id:
        execute(
            "update commands set status = 'failed', result_status = 'controlled_canary_timeout', error_message = 'controlled_canary_timeout', finished_at = now(), updated_at = now() "
            "where id = %s and status in ('queued', 'running')",
            (command_id,),
        )
    append_automation_state(str(action_id), "push_failed", {"reason": "controlled_canary_timeout", "wait_seconds": wait_seconds, "command_id": str(command_id) if command_id else None})
    latest = query_one("select * from automation_actions where id = %s", (action_id,)) or latest
    release_automation_lock(automation_scope_key(str(latest.get("router_id") or ""), str(latest.get("internet_channel_id") or ""), str(latest.get("vpn_config_id") or "")))
    return latest


def controlled_canary_run(
    client_id: str,
    site_id: str,
    router_id: str,
    channel_id: str,
    profile_id: str,
    provider_credential_id: str,
    *,
    preflight_only: bool = True,
    dry_run: bool = True,
    confirmed: bool = False,
    wait_seconds: int = ACTIVE_LOCK_TTL_SECONDS,
    max_backup_age_seconds: int = CANARY_BACKUP_MAX_AGE_SECONDS,
) -> dict[str, Any]:
    preflight = controlled_canary_preflight(client_id, site_id, router_id, channel_id, profile_id, provider_credential_id, max_backup_age_seconds)
    audit_log("controlled_canary_preflight", "internet_channel", channel_id, {"status": preflight.get("status"), "scope_key": preflight.get("scope_key"), "reasons": preflight.get("reasons")})
    if preflight_only or dry_run:
        return {"status": "ready" if preflight.get("ready") else "blocked", "mode": "preflight" if preflight_only else "dry_run", "preflight": preflight, "destructive_executed": False}
    if not confirmed:
        raise HTTPException(status_code=400, detail="controlled_canary_confirmation_required")
    if not preflight.get("ready"):
        raise HTTPException(status_code=400, detail={"reasons": preflight.get("reasons") or []})
    context = preflight.get("context") or {}
    scope_key = str(preflight.get("scope_key") or automation_scope_key(str(context.get("router_id")), str(context.get("internet_channel_id")), str(context.get("vpn_config_id"))))
    action: dict[str, Any] | None = None
    try:
        policy = open_canary_guardrails(context)
        incident = {
            "id": None,
            "incident_type": "profile_path_failed",
            "internet_channel_id": str(context["internet_channel_id"]),
            "router_id": str(context["router_id"]),
            "source": CANARY_RUNNER_SOURCE,
        }
        decision = {
            "decision_mode": "active",
            "would_refresh": True,
            "is_simulation": False,
            "active_eligible": True,
            "auto_push_eligible": True,
            "auto_push_gate_reasons": [],
            "selected_device_id": str(context["router_id"]),
            "selected_channel_id": str(context["internet_channel_id"]),
            "selected_profile_id": str(context["vpn_config_id"]),
            "policy_id": str(policy["id"]),
            "scope_key": scope_key,
            "reason": "controlled_canary_one_shot",
            "state": "eligible_for_refresh",
            "provider_patch_cap": 1,
            "router_apply_cap": 1,
        }
        action = execute_active_auto_refresh(incident, decision, None, CANARY_RUNNER_SOURCE)
        if action and action.get("push_command_id") and wait_seconds > 0:
            action = wait_for_canary_action(str(action["id"]), wait_seconds)
        result_status = "success" if action and action.get("state") == "success_verified" else "failed"
        return sanitize_value({"status": result_status, "mode": "active", "preflight": preflight, "action": action, "destructive_executed": True})
    except Exception:
        release_automation_lock(scope_key)
        raise
    finally:
        restore_safe_canary_guardrails(str(context["internet_channel_id"]))


def execute_active_auto_refresh(incident: dict[str, Any], decision: dict[str, Any], decision_row: dict[str, Any] | None, source: str) -> dict[str, Any] | None:
    if decision.get("decision_mode") != "active" or not decision.get("would_refresh") or decision.get("is_simulation"):
        return None
    action = create_automation_action(incident, decision)
    if decision_row:
        execute("update automation_decisions set active_action_id = %s where id = %s", (action["id"], decision_row["id"]))
    if not decision.get("active_eligible"):
        append_automation_state(str(action["id"]), decision.get("state") or "blocked_by_policy", {"reason": decision.get("reason")})
        return action
    router_id = str(decision.get("selected_device_id"))
    channel_id = str(decision.get("selected_channel_id"))
    profile_id = str(decision.get("selected_profile_id"))
    scope_key = str(decision.get("scope_key") or automation_scope_key(router_id, channel_id, profile_id))
    append_automation_state(str(action["id"]), "eligible_for_refresh", {"scope_key": scope_key})
    lock = acquire_automation_lock(router_id, channel_id, profile_id, str(action["id"]), source)
    if not lock:
        append_automation_state(str(action["id"]), "blocked_by_policy", {"reason": "active_lock_already_held", "scope_key": scope_key})
        return action
    refresh_started = False
    try:
        append_automation_state(str(action["id"]), "refresh_started", {"scope_key": scope_key})
        refresh_started = True
        execute("update automation_actions set actual_refresh_executed = true, refresh_started_at = now(), updated_at = now() where id = %s", (action["id"],))
        if decision_row:
            execute("update automation_decisions set actual_refresh_executed = true where id = %s", (decision_row["id"],))
        profile = get_access_profile_refresh_context(profile_id)
        refreshed, provider_status_code = provider_refresh_profile(profile)
        updated = store_refreshed_access_profile(profile, refreshed, provider_status_code)
        provider_result = {
            "status": "success",
            "provider_status_code": provider_status_code,
            "old_config_version": int(profile.get("config_version") or 1),
            "new_config_version": updated.get("config_version"),
            "masked_url": updated.get("connection_url_masked"),
        }
        execute(
            "update automation_actions set provider_result_json = %s::jsonb, refresh_finished_at = now(), updated_at = now() where id = %s",
            (json.dumps(sanitize_value(provider_result)), action["id"]),
        )
        execute(
            "update channel_automation_policies set last_provider_refresh_result = %s::jsonb, updated_at = now() where id = %s",
            (json.dumps(sanitize_value(provider_result)), decision.get("policy_id")),
        )
        append_automation_state(str(action["id"]), "refresh_succeeded", provider_result)
        audit_log("active_profile_refresh_success", "automation_action", str(action["id"]), {"profile_id": profile_id, **provider_result})
        if not decision.get("auto_push_eligible"):
            push_result = {"status": "blocked_by_policy", "provider_refresh_only": True, "auto_push_gate_reasons": decision.get("auto_push_gate_reasons")}
            execute("update automation_actions set push_result_json = %s::jsonb, push_finished_at = now(), updated_at = now() where id = %s", (json.dumps(sanitize_value(push_result)), action["id"]))
            execute("update channel_automation_policies set last_push_result = %s::jsonb, updated_at = now() where id = %s", (json.dumps(sanitize_value(push_result)), decision.get("policy_id")))
            release_automation_lock(scope_key)
            append_automation_state(str(action["id"]), "blocked_by_policy", push_result)
            notify_automation_event("automation_push_blocked", action, "EdgeLink Manager\n\nАвтозамена обновила профиль, но автоотправка на роутер заблокирована политикой.\n\nПричины: " + ", ".join(decision.get("auto_push_gate_reasons") or []), push_result)
            return query_one("select * from automation_actions where id = %s", (action["id"],))
        readiness = router_recovery_apply_readiness(router_id, profile_id, int(updated.get("config_version") or 0))
        if not readiness["enabled"]:
            push_result = {"status": "blocked", "reasons": readiness["reasons"]}
            execute("update automation_actions set push_result_json = %s::jsonb, push_finished_at = now(), updated_at = now() where id = %s", (json.dumps(sanitize_value(push_result)), action["id"]))
            execute("update channel_automation_policies set last_push_result = %s::jsonb, updated_at = now() where id = %s", (json.dumps(sanitize_value(push_result)), decision.get("policy_id")))
            release_automation_lock(scope_key)
            append_automation_state(str(action["id"]), "push_failed", push_result)
            notify_automation_event("automation_push_blocked", action, "EdgeLink Manager\n\nАвтозамена обновила профиль, но отправка на роутер заблокирована.\n\nПричины: " + ", ".join(readiness["reasons"]), push_result)
            return query_one("select * from automation_actions where id = %s", (action["id"],))
        context = get_router_apply_context(router_id)
        command_payload = {
            "podkop_url_field": context.get("podkop_url_field") or "podkop.main.proxy_string",
            "mixed_proxy_port": int(context.get("mixed_proxy_port") or 2080),
            "url_secret_id": str(updated.get("connection_url_secret_id")),
            "rollback_on_fail": True,
            "vpn_config_id": profile_id,
            "automation_action_id": str(action["id"]),
            "auto_refresh_profile_id": profile_id,
            "masked_vpn_url": updated.get("connection_url_masked"),
            "config_version": updated.get("config_version"),
        }
        command = create_router_command(router_id, "apply_connection_url", command_payload, channel_id, updated.get("config_version"))
        push_result = {"status": "queued", "command_id": str(command["id"]), "config_version": updated.get("config_version")}
        execute(
            "update automation_actions set actual_push_executed = true, push_command_id = %s, push_result_json = %s::jsonb, push_started_at = now(), updated_at = now() where id = %s",
            (command["id"], json.dumps(sanitize_value(push_result)), action["id"]),
        )
        if decision_row:
            execute("update automation_decisions set actual_push_executed = true where id = %s", (decision_row["id"],))
        execute("update channel_automation_policies set last_push_result = %s::jsonb, updated_at = now() where id = %s", (json.dumps(sanitize_value(push_result)), decision.get("policy_id")))
        append_automation_state(str(action["id"]), "push_started", push_result)
        audit_log("active_profile_push_queued", "automation_action", str(action["id"]), {"profile_id": profile_id, "router_id": router_id, **push_result})
        notify_automation_event("automation_push_queued", action, "EdgeLink Manager\n\nАвтозамена VPN запущена. Новый профиль обновлён через API и задача отправки поставлена роутеру.\n\nCommand: " + str(command["id"]), push_result)
        return query_one("select * from automation_actions where id = %s", (action["id"],))
    except HTTPException as exc:
        error_result = {"status": "failed", "reason": str(exc.detail)}
        execute(
            "update automation_actions set provider_result_json = case when %s then %s::jsonb else provider_result_json end, error_message = %s, refresh_finished_at = case when %s then now() else refresh_finished_at end, updated_at = now() where id = %s",
            (refresh_started, json.dumps(sanitize_value(error_result)), str(exc.detail), refresh_started, action["id"]),
        )
        execute("update channel_automation_policies set last_provider_refresh_result = %s::jsonb, updated_at = now() where id = %s", (json.dumps(sanitize_value(error_result)), decision.get("policy_id")))
        release_automation_lock(scope_key)
        append_automation_state(str(action["id"]), "refresh_failed", error_result)
        audit_log("active_profile_refresh_failed", "automation_action", str(action["id"]), error_result)
        notify_automation_event("automation_refresh_failed", action, "EdgeLink Manager\n\nАвтозамена VPN не смогла обновить профиль у поставщика.\n\nReason: " + error_result["reason"], error_result)
        return query_one("select * from automation_actions where id = %s", (action["id"],))
    except Exception as exc:
        error_result = {"status": "failed", "reason": exc.__class__.__name__}
        execute(
            "update automation_actions set provider_result_json = case when %s then %s::jsonb else provider_result_json end, error_message = %s, refresh_finished_at = case when %s then now() else refresh_finished_at end, updated_at = now() where id = %s",
            (refresh_started, json.dumps(sanitize_value(error_result)), error_result["reason"], refresh_started, action["id"]),
        )
        execute("update channel_automation_policies set last_provider_refresh_result = %s::jsonb, updated_at = now() where id = %s", (json.dumps(sanitize_value(error_result)), decision.get("policy_id")))
        release_automation_lock(scope_key)
        append_automation_state(str(action["id"]), "refresh_failed", error_result)
        audit_log("active_profile_refresh_failed", "automation_action", str(action["id"]), error_result)
        notify_automation_event("automation_refresh_failed", action, "EdgeLink Manager\n\nАвтозамена VPN не смогла обновить профиль у поставщика.\n\nReason: " + error_result["reason"], error_result)
        return query_one("select * from automation_actions where id = %s", (action["id"],))


def incident_title(incident_type: str) -> str:
    labels = {
        "profile_path_failed": "Проверка профиля не прошла",
        "wan_down": "Основная линия недоступна",
        "backend_unreachable": "Сервер управления недоступен",
        "sing_box_down": "Служба связи недоступна",
        "mixed_listener_missing": "Локальный порт профиля недоступен",
        "podkop_missing": "Служба профилей не установлена",
    }
    return labels.get(incident_type, "Проверка устройства не прошла")


HEALTH_INCIDENT_TYPES = (
    "profile_path_failed",
    "wan_down",
    "backend_unreachable",
    "sing_box_down",
    "mixed_listener_missing",
    "podkop_missing",
)


def resolve_health_incidents_after_success(router_id: str, channel_id: str | None, source: str) -> list[dict[str, Any]]:
    if not channel_id:
        return []
    resolved = query_all(
        "update incidents set status = 'resolved', resolved_at = now(), last_seen_at = now(), updated_at = now() "
        "where router_id = %s and internet_channel_id = %s and status in ('open', 'acknowledged') "
        "and incident_type = any(%s) returning id, incident_type, severity, status, resolved_at",
        (router_id, channel_id, list(HEALTH_INCIDENT_TYPES)),
    )
    for incident in resolved:
        audit_log(
            "incident_resolved_by_watchdog_success",
            "incident",
            str(incident["id"]),
            {"router_id": router_id, "internet_channel_id": channel_id, "incident_type": incident.get("incident_type"), "source": source},
        )
        notify_incident_event("incident_resolved", {**incident, "router_id": router_id, "internet_channel_id": channel_id})
    return resolved


def record_watchdog_router_state(router_id: str, payload: dict[str, Any], incident_id: str | None = None, decision: dict[str, Any] | None = None) -> None:
    status_value = normalize_health_status(payload.get("health_status") or payload.get("incident_type"))
    direct_ip = payload.get("direct_ip") or None
    proxy_ip = payload.get("proxy_ip") or None
    consecutive_failures = positive_int(payload.get("consecutive_failures"), 0, minimum=0, maximum=100000)
    failed_seconds = positive_int(payload.get("failed_seconds"), 0, minimum=0, maximum=31536000)
    watchdog_status = "healthy" if status_value == "success_verified" else "failing"
    execute(
        "update routers set last_seen_at = now(), direct_ip = coalesce(%s::inet, direct_ip), proxy_ip = coalesce(%s::inet, proxy_ip), "
        "sing_box_status = coalesce(%s, sing_box_status), last_healthcheck_status = %s, last_healthcheck_at = now(), "
        "watchdog_status = %s, watchdog_last_check_at = now(), watchdog_consecutive_failures = %s, watchdog_last_health_status = %s, "
        "watchdog_failed_seconds = %s, watchdog_last_incident_id = coalesce(%s::uuid, watchdog_last_incident_id), "
        "watchdog_last_decision = coalesce(%s::jsonb, watchdog_last_decision), updated_at = now() where id = %s",
        (
            direct_ip,
            proxy_ip,
            payload.get("sing_box_status"),
            status_value,
            watchdog_status,
            consecutive_failures,
            status_value,
            failed_seconds,
            incident_id,
            json.dumps(sanitize_value(decision)) if decision else None,
            router_id,
        ),
    )


def upsert_watchdog_incident(router_id: str, channel_id: str | None, payload: dict[str, Any], source: str = "watchdog", options: dict[str, Any] | None = None) -> dict[str, Any]:
    incident_type = normalize_health_status(payload.get("incident_type") or payload.get("health_status"))
    if incident_type == "success_verified":
        record_watchdog_router_state(router_id, {**payload, "consecutive_failures": 0, "failed_seconds": 0})
        resolved_incidents = resolve_health_incidents_after_success(router_id, channel_id, source)
        audit_log("watchdog_health_success", "router", router_id, {"internet_channel_id": channel_id, "health_status": incident_type, "source": source, "resolved_incident_count": len(resolved_incidents)})
        return {"status": "ok", "incident": None, "decision": None, "task": None, "resolved_incident_count": len(resolved_incidents)}
    event = sanitize_value(
        {
            "source": source,
            "health_status": incident_type,
            "consecutive_failures": positive_int(payload.get("consecutive_failures"), 0, minimum=0, maximum=100000),
            "failed_seconds": positive_int(payload.get("failed_seconds"), 0, minimum=0, maximum=31536000),
            "direct_ip": payload.get("direct_ip") or "",
            "proxy_ip": payload.get("proxy_ip") or "",
            "backend_health": payload.get("backend_health") or payload.get("backend_ok") or "unknown",
            "sing_box_status": payload.get("sing_box_status") or "unknown",
            "listener_2080": bool_from_payload(payload.get("listener_2080"), False),
            "applied_config_version": int_or_none(payload.get("applied_config_version")),
        }
    )
    existing = query_one(
        "select * from incidents where router_id = %s and internet_channel_id = %s and incident_type = %s "
        "and status in ('open', 'acknowledged') order by created_at desc limit 1",
        (router_id, channel_id, incident_type),
    )
    if existing:
        details = existing.get("details") or {}
        events = list(details.get("events") or [])[-9:]
        events.append({**event, "seen_at": now_utc().isoformat()})
        details.update({"last_event": event, "events": events})
        incident = execute_one(
            "update incidents set severity = %s, details = %s::jsonb, occurrence_count = occurrence_count + 1, "
            "last_seen_at = now(), failed_seconds = %s, last_event_json = %s::jsonb, updated_at = now() where id = %s returning *",
            ("warning", json.dumps(sanitize_value(details)), event["failed_seconds"], json.dumps(event), existing["id"]),
        )
        audit_log("incident_updated", "incident", str(existing["id"]), {"router_id": router_id, "internet_channel_id": channel_id, "incident_type": incident_type, "source": source})
    else:
        details = {"last_event": event, "events": [{**event, "seen_at": now_utc().isoformat()}]}
        incident = execute_one(
            "insert into incidents(router_id, internet_channel_id, incident_type, severity, status, title, details, occurrence_count, last_seen_at, failed_seconds, last_event_json, updated_at) "
            "values (%s, %s, %s, 'warning', 'open', %s, %s::jsonb, 1, now(), %s, %s::jsonb, now()) returning *",
            (router_id, channel_id, incident_type, incident_title(incident_type), json.dumps(sanitize_value(details)), event["failed_seconds"], json.dumps(event)),
        )
        audit_log("incident_created", "incident", str(incident["id"]), {"router_id": router_id, "internet_channel_id": channel_id, "incident_type": incident_type, "source": source})
    if not incident:
        raise HTTPException(status_code=500, detail="incident_write_failed")
    decision_options = {**(options or {}), "source": source, "is_simulation": source == "simulation"}
    decision = evaluate_auto_refresh_decision(incident, decision_options)
    decision_row = record_decision(incident, decision, source)
    action = execute_active_auto_refresh(incident, decision, decision_row, source)
    if action:
        decision["active_action_id"] = str(action["id"])
        decision["actual_refresh_executed"] = bool(action.get("actual_refresh_executed"))
        decision["actual_push_executed"] = bool(action.get("actual_push_executed"))
    if not existing:
        notify_incident_event("incident_created", incident, decision)
    task = create_incident_task(incident, decision, source) if decision.get("decision_mode") == "dry_run" else None
    execute("update incidents set dry_run_decision = %s::jsonb, updated_at = now() where id = %s", (json.dumps(sanitize_value(decision)), incident["id"]))
    record_watchdog_router_state(router_id, payload, str(incident["id"]), decision)
    return {"status": "ok", "incident": sanitize_value(incident), "decision": decision, "task": sanitize_value(task) if task else None, "action": sanitize_value(action) if action else None}


@app.get("/api/clients")
def list_clients(_: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    rows = query_all(
        "select c.*, "
        "(select count(*) from sites s where s.client_id = c.id and coalesce(s.status, 'active') <> 'disabled') sites_count, "
        "(select count(*) from internet_channels ic where ic.client_id = c.id and coalesce(ic.status, 'active') <> 'disabled') internet_channels_count, "
        "(select count(*) from routers r where r.client_id = c.id and coalesce(r.status, 'active') not in ('disabled', 'blocked')) routers_count "
        "from clients c order by c.created_at desc"
    )
    grouped_contacts = contacts_by_client_id()
    for row in rows:
        row["contacts"] = grouped_contacts.get(str(row["id"]), [])
    return rows


@app.post("/api/clients")
def create_client(request: Request, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    data = normalize_client_data(allowed_fields(payload, CLIENT_FIELDS))
    contacts_payload = payload.get("contacts")
    if not data.get("name"):
        raise HTTPException(status_code=400, detail="name_required")
    data.setdefault("status", "waiting_config")
    row = insert_row("clients", data)
    if contacts_payload is not None:
        row["contacts"] = replace_client_contacts(str(row["id"]), contacts_payload)
    else:
        row["contacts"] = []
    audit_log("client_created", "client", str(row["id"]), {"name": row["name"]}, str(user["id"]), request.client.host if request.client else None)
    return row


@app.post("/api/clients/onboarding")
def create_client_onboarding(request: Request, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    client_payload = payload.get("client") if isinstance(payload.get("client"), dict) else payload
    site_payload = payload.get("site") if isinstance(payload.get("site"), dict) else {}
    channel_payload = payload.get("channel") if isinstance(payload.get("channel"), dict) else {}
    router_payload = payload.get("router") if isinstance(payload.get("router"), dict) else {}
    client_data = normalize_client_data(allowed_fields(client_payload, CLIENT_FIELDS))
    if not client_data.get("name"):
        raise HTTPException(status_code=400, detail="name_required")
    site_name = str(site_payload.get("name") or site_payload.get("address_note") or "Основной объект").strip()
    router_name = str(router_payload.get("name") or router_payload.get("router_name") or "OpenWrt").strip()
    if not site_name:
        raise HTTPException(status_code=400, detail="site_name_required")
    if not router_name:
        raise HTTPException(status_code=400, detail="router_name_required")
    client_data.setdefault("status", "waiting_config")
    site_data = allowed_fields(site_payload, SITE_FIELDS - {"client_id"})
    site_data["name"] = site_name
    site_data.setdefault("type", "office")
    site_data.setdefault("status", "active")
    channel_data = allowed_fields(channel_payload, CHANNEL_FIELDS - {"client_id", "site_id"})
    if not channel_data.get("code"):
        channel_data["code"] = f"wan-{py_secrets.token_hex(3)}"
    channel_data.setdefault("label", channel_data["code"])
    channel_data.setdefault("name", channel_data.get("label") or channel_data["code"])
    channel_data.setdefault("status", "active")
    router_data = allowed_fields(router_payload, ROUTER_FIELDS - {"client_id", "site_id"})
    router_data["name"] = router_name
    router_data.setdefault("status", "waiting_config")
    router_data.setdefault("podkop_status", "unknown")
    install_mode = payload.get("install_mode") or "execute"
    if install_mode not in {"dry_run", "execute"}:
        raise HTTPException(status_code=400, detail="invalid_install_mode")
    token = py_secrets.token_urlsafe(32)
    expires_at = now_utc() + timedelta(minutes=15)
    with get_conn() as conn:
        with conn.cursor() as cur:
            client_columns = list(client_data.keys())
            cur.execute(
                f"insert into clients({', '.join(client_columns)}) values ({', '.join(['%s'] * len(client_columns))}) returning *",
                [client_data[column] for column in client_columns],
            )
            client = cur.fetchone()
            if not client:
                raise HTTPException(status_code=500, detail="client_create_failed")
            contacts: list[dict[str, Any]] = []
            for contact in normalize_client_contacts(client_payload.get("contacts")):
                cur.execute(
                    "insert into client_contacts(client_id, label, value, sort_order) values (%s, %s, %s, %s) returning *",
                    (client["id"], contact["label"], contact["value"], contact["sort_order"]),
                )
                contact_row = cur.fetchone()
                if contact_row:
                    contacts.append(contact_row)
            site_data["client_id"] = client["id"]
            site_columns = list(site_data.keys())
            cur.execute(
                f"insert into sites({', '.join(site_columns)}) values ({', '.join(['%s'] * len(site_columns))}) returning *",
                [site_data[column] for column in site_columns],
            )
            site = cur.fetchone()
            if not site:
                raise HTTPException(status_code=500, detail="site_create_failed")
            channel_data["client_id"] = client["id"]
            channel_data["site_id"] = site["id"]
            channel_columns = list(channel_data.keys())
            cur.execute(
                f"insert into internet_channels({', '.join(channel_columns)}) values ({', '.join(['%s'] * len(channel_columns))}) returning *",
                [channel_data[column] for column in channel_columns],
            )
            channel = cur.fetchone()
            if not channel:
                raise HTTPException(status_code=500, detail="channel_create_failed")
            router_data["client_id"] = client["id"]
            router_data["site_id"] = site["id"]
            router_columns = list(router_data.keys())
            cur.execute(
                f"insert into routers({', '.join(router_columns)}) values ({', '.join(['%s'] * len(router_columns))}) returning *",
                [router_data[column] for column in router_columns],
            )
            router = cur.fetchone()
            if not router:
                raise HTTPException(status_code=500, detail="router_create_failed")
            cur.execute(
                "insert into router_channel_bindings(router_id, internet_channel_id, is_primary, priority, status) values (%s, %s, true, 100, 'active')",
                (router["id"], channel["id"]),
            )
            cur.execute(
                "insert into enrollment_tokens(token_hash, client_id, site_id, internet_channel_id, router_id, router_name, status, expires_at, max_uses, used_count, created_by, notes) "
                "values (%s, %s, %s, %s, %s, %s, 'pending', %s, 1, 0, %s, %s) returning *",
                (hash_token(token), client["id"], site["id"], channel["id"], router["id"], router["name"], expires_at, str(user["id"]), payload.get("notes")),
            )
            token_row = cur.fetchone()
        conn.commit()
    client["contacts"] = contacts
    command = build_enrollment_command(token, install_mode, str(payload.get("installer_channel") or "stable"))
    audit_log("client_onboarding_created", "client", str(client["id"]), {"site_id": str(site["id"]), "channel_id": str(channel["id"]), "router_id": str(router["id"]), "setup_link_id": str(token_row["id"] if token_row else "")}, str(user["id"]), request.client.host if request.client else None)
    public_token = {key: value for key, value in (token_row or {}).items() if key != "token_hash"}
    return {"client": client, "site": site, "channel": channel, "router": router, "setup_link": {**public_token, "token_shown_once": True, "command": command, "install_mode": install_mode}}


@app.get("/api/clients/{client_id}/overview")
def client_overview(client_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    client = get_client(client_id, _)
    sites = query_all("select * from sites where client_id = %s order by created_at desc", (client_id,))
    channels = query_all(
        "select ic.*, vc.title access_profile_title, vc.config_version access_profile_version, vc.expires_at access_profile_expires_at, "
        "ssa.label provider_account_label, ssa.owner_type provider_owner_type "
        "from internet_channels ic "
        "left join vpn_configs vc on vc.id = ic.assigned_vpn_config_id "
        "left join stealthsurf_accounts ssa on ssa.id = vc.stealthsurf_account_id "
        "where ic.client_id = %s or ic.site_id in (select id from sites where client_id = %s) order by ic.created_at desc",
        (client_id, client_id),
    )
    routers = query_all(
        "select r.*, ic.id internet_channel_id, ic.code internet_channel_code, vc.id assigned_vpn_config_id, vc.title assigned_vpn_config_title, "
        "vc.connection_url_masked assigned_vpn_config_masked, vc.config_version assigned_config_version, "
        "case when r.status in ('disabled', 'paused', 'blocked') then r.status when r.last_seen_at is not null and r.last_seen_at < now() - interval '5 minutes' then 'offline' else coalesce(r.status, 'unknown') end effective_status "
        "from routers r "
        "left join router_channel_bindings rcb on rcb.router_id = r.id and rcb.is_primary = true and rcb.status = 'active' "
        "left join internet_channels ic on ic.id = rcb.internet_channel_id "
        "left join vpn_configs vc on vc.id = ic.assigned_vpn_config_id "
        "where r.client_id = %s or r.site_id in (select id from sites where client_id = %s) order by r.created_at desc",
        (client_id, client_id),
    )
    provider_accounts = query_all(
        "select ssa.id, ssa.label, ssa.owner_type, ssa.owner_client_id, c.name owner_client_name, ssa.api_base_url, "
        "ssa.api_status, ssa.last_sync_at, ssa.renewal_responsible, ssa.payment_flow, ssa.notes, s.masked_value api_key_masked "
        "from stealthsurf_accounts ssa left join clients c on c.id = ssa.owner_client_id left join secrets s on s.id = ssa.api_key_secret_id "
        "where ssa.owner_client_id = %s or ssa.owner_type = 'my_account' order by ssa.owner_type desc, ssa.created_at desc",
        (client_id,),
    )
    access_profiles = query_all(
        "select vc.*, ic.code assigned_channel_code, ssa.label stealthsurf_account_label, ssa.owner_type provider_owner_type, ssa.owner_client_id provider_owner_client_id "
        "from vpn_configs vc "
        "left join internet_channels ic on ic.id = vc.assigned_internet_channel_id "
        "left join stealthsurf_accounts ssa on ssa.id = vc.stealthsurf_account_id "
        "where ic.client_id = %s or ic.site_id in (select id from sites where client_id = %s) or ssa.owner_client_id = %s or ssa.owner_type = 'my_account' "
        "order by vc.created_at desc",
        (client_id, client_id, client_id),
    )
    setup_links = query_all(
        "select id, client_id, site_id, internet_channel_id, router_id, router_name, status, expires_at, used_at, created_at, coalesce(max_uses, 1) max_uses, coalesce(used_count, 0) used_count "
        "from enrollment_tokens where client_id = %s or site_id in (select id from sites where client_id = %s) or router_id in (select id from routers where client_id = %s) order by created_at desc",
        (client_id, client_id, client_id),
    )
    return sanitize_value({"client": client, "contacts": client.get("contacts", []), "sites": sites, "channels": channels, "routers": routers, "provider_accounts": provider_accounts, "access_profiles": access_profiles, "setup_links": setup_links})


@app.post("/api/clients/{client_id}/routers")
def create_client_router(request: Request, client_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    site_payload = payload.get("site") if isinstance(payload.get("site"), dict) else {}
    channel_payload = payload.get("channel") if isinstance(payload.get("channel"), dict) else {}
    router_payload = payload.get("router") if isinstance(payload.get("router"), dict) else payload
    router_name = str(router_payload.get("name") or router_payload.get("router_name") or payload.get("name") or payload.get("router_name") or "OpenWrt").strip()
    if not router_name:
        raise HTTPException(status_code=400, detail="router_name_required")
    install_mode = payload.get("install_mode") or "execute"
    if install_mode not in {"dry_run", "execute"}:
        raise HTTPException(status_code=400, detail="invalid_install_mode")
    requested_profile_id = payload.get("access_profile_id") or payload.get("vpn_config_id")
    token = py_secrets.token_urlsafe(32)
    expires_at = now_utc() + timedelta(minutes=positive_int(payload.get("expires_in_minutes"), 15, minimum=1, maximum=1440))
    installer_channel = str(payload.get("installer_channel") or "stable")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("select * from clients where id = %s", (client_id,))
            client = cur.fetchone()
            if not client:
                raise HTTPException(status_code=404, detail="client_not_found")
            site_id = payload.get("site_id") or site_payload.get("id")
            if site_id:
                cur.execute("select * from sites where id = %s and client_id = %s", (site_id, client_id))
                site = cur.fetchone()
                if not site:
                    raise HTTPException(status_code=404, detail="site_not_found")
            else:
                site_data = allowed_fields(site_payload, SITE_FIELDS - {"client_id"})
                site_data["client_id"] = client_id
                site_data["name"] = str(payload.get("site_name") or site_payload.get("name") or site_payload.get("address_note") or "Основной объект").strip() or "Основной объект"
                site_data.setdefault("type", "office")
                site_data.setdefault("status", "active")
                site_columns = list(site_data.keys())
                cur.execute(
                    f"insert into sites({', '.join(site_columns)}) values ({', '.join(['%s'] * len(site_columns))}) returning *",
                    [site_data[column] for column in site_columns],
                )
                site = cur.fetchone()
                if not site:
                    raise HTTPException(status_code=500, detail="site_create_failed")
            if requested_profile_id:
                profile = lock_access_profile_for_channel(cur, str(requested_profile_id), None, require_secret=True)
            else:
                profile = select_free_access_profile(cur)
                if not profile:
                    raise HTTPException(status_code=409, detail="no_free_access_profile")
            channel_data = allowed_fields(channel_payload, CHANNEL_FIELDS - {"client_id", "site_id"})
            channel_data["client_id"] = client_id
            channel_data["site_id"] = site["id"]
            channel_code = str(payload.get("channel_code") or channel_payload.get("code") or "").strip()
            if channel_code:
                cur.execute("select id from internet_channels where code = %s limit 1", (channel_code,))
                if cur.fetchone():
                    channel_code = unique_channel_code(cur)
            else:
                channel_code = unique_channel_code(cur)
            channel_data["code"] = channel_code
            channel_label = str(payload.get("channel_label") or channel_payload.get("label") or payload.get("provider_name") or channel_payload.get("provider_name") or channel_code).strip() or channel_code
            channel_data["label"] = channel_label
            channel_data["name"] = channel_data.get("name") or channel_label
            provider_name = str(payload.get("provider_name") or channel_payload.get("provider_name") or "").strip()
            if provider_name:
                channel_data["provider_name"] = provider_name
            channel_data.setdefault("status", "active")
            channel_columns = list(channel_data.keys())
            cur.execute(
                f"insert into internet_channels({', '.join(channel_columns)}) values ({', '.join(['%s'] * len(channel_columns))}) returning *",
                [channel_data[column] for column in channel_columns],
            )
            channel = cur.fetchone()
            if not channel:
                raise HTTPException(status_code=500, detail="channel_create_failed")
            channel = assign_locked_access_profile_to_channel(cur, str(channel["id"]), str(profile["id"]))
            router_data = allowed_fields(router_payload, ROUTER_FIELDS - {"client_id", "site_id"})
            router_data["client_id"] = client_id
            router_data["site_id"] = site["id"]
            router_data["name"] = router_name
            router_data.setdefault("status", "waiting_config")
            router_data.setdefault("podkop_status", "unknown")
            router_columns = list(router_data.keys())
            cur.execute(
                f"insert into routers({', '.join(router_columns)}) values ({', '.join(['%s'] * len(router_columns))}) returning *",
                [router_data[column] for column in router_columns],
            )
            router = cur.fetchone()
            if not router:
                raise HTTPException(status_code=500, detail="router_create_failed")
            cur.execute(
                "insert into router_channel_bindings(router_id, internet_channel_id, is_primary, priority, status) values (%s, %s, true, 100, 'active')",
                (router["id"], channel["id"]),
            )
            cur.execute(
                "insert into enrollment_tokens(token_hash, client_id, site_id, internet_channel_id, router_id, router_name, status, expires_at, max_uses, used_count, created_by, notes) "
                "values (%s, %s, %s, %s, %s, %s, 'pending', %s, 1, 0, %s, %s) returning *",
                (hash_token(token), client_id, site["id"], channel["id"], router["id"], router["name"], expires_at, str(user["id"]), payload.get("notes")),
            )
            token_row = cur.fetchone()
            automation_policy = None
            if bool_from_payload(payload.get("auto_replacement_enabled"), True):
                automation_policy = ensure_active_policy_for_bound_channel(cur, str(channel["id"]))
        conn.commit()
    command = build_enrollment_command(token, install_mode, installer_channel)
    public_token = {key: value for key, value in (token_row or {}).items() if key != "token_hash"}
    audit_log(
        "client_router_created",
        "router",
        str(router["id"]),
        {"client_id": client_id, "site_id": str(site["id"]), "channel_id": str(channel["id"]), "access_profile_id": str(profile["id"]), "setup_link_id": str(token_row["id"] if token_row else ""), "automation_policy_id": str(automation_policy["id"] if automation_policy else "")},
        str(user["id"]),
        request.client.host if request.client else None,
    )
    return {
        "status": "ok",
        "client": client,
        "site": site,
        "channel": channel,
        "router": router,
        "access_profile": profile,
        "automation_policy": automation_policy,
        "setup_link": {**public_token, "token_shown_once": True, "command": command, "install_mode": install_mode, "channel": installer_channel},
    }


@app.get("/api/clients/{client_id}")
def get_client(client_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    row = query_one("select * from clients where id = %s", (client_id,))
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    row["contacts"] = query_all("select * from client_contacts where client_id = %s order by sort_order asc, created_at asc", (client_id,))
    return row


@app.patch("/api/clients/{client_id}")
def patch_client(client_id: str, payload: dict[str, Any] = Body(...), _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    data = normalize_client_data(allowed_fields(payload, CLIENT_FIELDS))
    row = update_row("clients", client_id, data) if data else get_client(client_id, _)
    if "contacts" in payload:
        row["contacts"] = replace_client_contacts(client_id, payload.get("contacts"))
    else:
        row["contacts"] = query_all("select * from client_contacts where client_id = %s order by sort_order asc, created_at asc", (client_id,))
    return row


@app.delete("/api/clients/{client_id}")
def delete_client(client_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("select * from clients where id = %s", (client_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="not_found")
            hard_delete_router_scope(cur, "client_id = %s or site_id in (select id from sites where client_id = %s)", (client_id, client_id))
            hard_delete_channel_scope(cur, "client_id = %s or site_id in (select id from sites where client_id = %s)", (client_id, client_id))
            cur.execute(
                "delete from enrollment_tokens where client_id = %s or site_id in (select id from sites where client_id = %s)",
                (client_id, client_id),
            )
            cur.execute("update stealthsurf_accounts set owner_client_id = null, updated_at = now() where owner_client_id = %s", (client_id,))
            cur.execute("delete from sites where client_id = %s", (client_id,))
            cur.execute("delete from clients where id = %s returning *", (client_id,))
            row = cur.fetchone()
        conn.commit()
    return row


@app.get("/api/sites")
def list_sites(_: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all(
        "select s.*, c.name client_name from sites s left join clients c on c.id = s.client_id order by s.created_at desc"
    )


@app.get("/api/clients/{client_id}/sites")
def list_client_sites(client_id: str, _: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all("select * from sites where client_id = %s order by created_at desc", (client_id,))


@app.post("/api/clients/{client_id}/sites")
def create_site(request: Request, client_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    data = allowed_fields(payload, SITE_FIELDS)
    data["client_id"] = client_id
    if not data.get("name"):
        raise HTTPException(status_code=400, detail="name_required")
    row = insert_row("sites", data)
    audit_log("site_created", "site", str(row["id"]), {"name": row["name"]}, str(user["id"]), request.client.host if request.client else None)
    return row


@app.get("/api/sites/{site_id}")
def get_site(site_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    row = query_one("select * from sites where id = %s", (site_id,))
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    return row


@app.patch("/api/sites/{site_id}")
def patch_site(site_id: str, payload: dict[str, Any] = Body(...), _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return update_row("sites", site_id, allowed_fields(payload, SITE_FIELDS - {"client_id"}))


@app.delete("/api/sites/{site_id}")
def delete_site(site_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("select * from sites where id = %s", (site_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="not_found")
            hard_delete_router_scope(cur, "site_id = %s", (site_id,))
            hard_delete_channel_scope(cur, "site_id = %s", (site_id,))
            cur.execute("delete from enrollment_tokens where site_id = %s", (site_id,))
            cur.execute("delete from sites where id = %s returning *", (site_id,))
            row = cur.fetchone()
        conn.commit()
    return row


@app.get("/api/internet-channels")
def list_channels(_: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all(
        "select ic.*, c.name client_name, s.name site_name, vc.title vpn_config_title, vc.connection_url_masked vpn_config_masked, "
        "cap.id automation_policy_id, coalesce(cap.enabled, false) automation_enabled, coalesce(cap.mode, 'dry_run') automation_mode, "
        "coalesce(cap.fail_threshold_seconds, 15) automation_fail_threshold_seconds, coalesce(cap.check_interval_seconds, 5) automation_check_interval_seconds, "
        "coalesce(cap.cooldown_seconds, 120) automation_cooldown_seconds, coalesce(cap.max_attempts_per_window, 3) automation_max_attempts_per_window, "
        "coalesce(cap.attempt_window_seconds, 900) automation_attempt_window_seconds, coalesce(cap.min_devices_down, 1) automation_min_devices_down, "
        "coalesce(cap.auto_refresh_allowed, false) automation_auto_refresh_allowed, coalesce(cap.auto_push_allowed, false) automation_auto_push_allowed, "
        "coalesce(cap.dry_run_only, true) automation_dry_run_only, coalesce(cap.global_automation_enabled, false) automation_global_enabled, "
        "coalesce(cap.kill_switch_enabled, true) automation_kill_switch_enabled, cap.allowed_client_ids automation_allowed_client_ids, "
        "cap.allowed_site_ids automation_allowed_site_ids, cap.allowed_router_ids automation_allowed_router_ids, cap.allowed_channel_ids automation_allowed_channel_ids, "
        "cap.allowed_profile_ids automation_allowed_profile_ids, cap.active_enabled_at automation_active_enabled_at, cap.last_active_action_id automation_last_active_action_id, "
        "cap.last_active_state automation_last_active_state, cap.last_provider_refresh_result automation_last_provider_refresh_result, "
        "cap.last_push_result automation_last_push_result, cap.last_rollback_result automation_last_rollback_result, "
        "(select count(*) from router_channel_bindings rcb join routers r on r.id = rcb.router_id where rcb.internet_channel_id = ic.id and rcb.status = 'active' and coalesce(r.status, 'active') not in ('disabled', 'blocked')) routers_count "
        "from internet_channels ic "
        "left join clients c on c.id = ic.client_id "
        "left join sites s on s.id = ic.site_id "
        "left join vpn_configs vc on vc.id = ic.assigned_vpn_config_id "
        "left join channel_automation_policies cap on cap.internet_channel_id = ic.id "
        "order by ic.created_at desc"
    )


@app.post("/api/internet-channels")
def create_channel(request: Request, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    data = allowed_fields(payload, CHANNEL_FIELDS)
    if data.get("site_id"):
        site = query_one("select id, client_id from sites where id = %s", (data["site_id"],))
        if not site:
            raise HTTPException(status_code=404, detail="site_not_found")
        if data.get("client_id") and str(data["client_id"]) != str(site["client_id"]):
            raise HTTPException(status_code=400, detail="site_client_mismatch")
        data["client_id"] = site["client_id"]
    elif not data.get("client_id"):
        raise HTTPException(status_code=400, detail="client_id_required")
    if not data.get("code"):
        data["code"] = f"wan-{py_secrets.token_hex(3)}"
    if not data.get("label"):
        data["label"] = data["code"]
    data["name"] = data.get("name") or data.get("label") or data["code"]
    row = insert_row("internet_channels", data)
    audit_log("internet_channel_created", "internet_channel", str(row["id"]), {"code": row["code"]}, str(user["id"]), request.client.host if request.client else None)
    return row


@app.get("/api/internet-channels/{channel_id}")
def get_channel(channel_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    row = query_one("select * from internet_channels where id = %s", (channel_id,))
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    return row


@app.patch("/api/internet-channels/{channel_id}")
def patch_channel(channel_id: str, payload: dict[str, Any] = Body(...), _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return update_row("internet_channels", channel_id, allowed_fields(payload, CHANNEL_FIELDS - {"client_id", "site_id"}))


@app.delete("/api/internet-channels/{channel_id}")
def delete_channel(channel_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("select * from internet_channels where id = %s", (channel_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="not_found")
            rows = hard_delete_channel_scope(cur, "id = %s", (channel_id,))
            row = rows[0] if rows else None
        conn.commit()
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    return row


@app.get("/api/internet-channels/{channel_id}/routers")
def channel_routers(channel_id: str, _: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all(
        "select r.*, rcb.wan_interface, rcb.is_primary, rcb.priority binding_priority "
        "from router_channel_bindings rcb join routers r on r.id = rcb.router_id "
        "where rcb.internet_channel_id = %s and rcb.status = 'active' and coalesce(r.status, 'active') not in ('disabled', 'blocked') order by rcb.priority asc, r.created_at desc",
        (channel_id,),
    )


@app.get("/api/internet-channels/{channel_id}/events")
def channel_events(channel_id: str, _: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all(
        "select * from audit_logs where entity_id = %s or metadata_json->>'internet_channel_id' = %s order by created_at desc limit 100",
        (channel_id, channel_id),
    )


@app.get("/api/internet-channels/{channel_id}/automation-policy")
def get_channel_automation_policy(channel_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return get_channel_policy(channel_id)


@app.patch("/api/internet-channels/{channel_id}/automation-policy")
def patch_channel_automation_policy(request: Request, channel_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return update_channel_policy(channel_id, payload, user, request)


def automation_status_for_channel(channel_id: str) -> dict[str, Any]:
    policy = get_channel_policy(channel_id)
    context = automation_context(None, channel_id)
    router_id = str(context.get("router_id") or "")
    profile_id = str(context.get("vpn_config_id") or context.get("assigned_vpn_config_id") or "")
    scope_key = automation_scope_key(router_id, channel_id, profile_id)
    dry_state = decision_attempt_state(policy, channel_id) if channel_id else {}
    active_state = active_attempt_state(policy, scope_key) if router_id and profile_id else {}
    lock = query_one("select * from automation_locks where scope_key = %s and released_at is null and expires_at > now()", (scope_key,))
    actions = query_all(
        "select * from automation_actions where internet_channel_id = %s order by created_at desc limit 20",
        (channel_id,),
    )
    return sanitize_value(
        {
            "policy": policy,
            "context": context,
            "scope_key": scope_key,
            "dry_run_counters": dry_state,
            "active_counters": active_state,
            "active_lock": lock,
            "recent_actions": actions,
        }
    )


@app.get("/api/internet-channels/{channel_id}/automation-status")
def get_channel_automation_status(channel_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return automation_status_for_channel(channel_id)


@app.post("/api/internet-channels/{channel_id}/simulate-watchdog")
def simulate_channel_watchdog(request: Request, channel_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    get_channel_policy(channel_id)
    router = query_one(
        "select r.* from router_channel_bindings rcb join routers r on r.id = rcb.router_id "
        "where rcb.internet_channel_id = %s and rcb.is_primary = true and rcb.status = 'active' order by rcb.priority asc limit 1",
        (channel_id,),
    )
    if not router:
        raise HTTPException(status_code=400, detail="device_not_bound_to_channel")
    scenario = payload.get("scenario") or payload.get("simulation") or "simulate_profile_path_failed"
    if scenario not in {"simulate_profile_path_failed", "simulate_wan_down", "simulate_success_recovered"}:
        raise HTTPException(status_code=400, detail="simulation_not_allowed")
    if scenario == "simulate_success_recovered":
        event_payload = {
            "health_status": "success_verified",
            "consecutive_failures": 0,
            "failed_seconds": 0,
            "direct_ip": str(router.get("direct_ip") or router.get("current_external_ip") or ""),
            "proxy_ip": str(router.get("proxy_ip") or ""),
            "backend_health": "ok",
            "sing_box_status": router.get("sing_box_status") or "running",
            "listener_2080": True,
            "applied_config_version": router.get("applied_config_version"),
        }
        record_watchdog_router_state(str(router["id"]), event_payload)
        incident = execute_one(
            "update incidents set status = 'resolved', resolved_at = now(), last_seen_at = now(), updated_at = now() "
            "where router_id = %s and internet_channel_id = %s and status in ('open', 'acknowledged') returning *",
            (router["id"], channel_id),
        )
        task = execute_one(
            "insert into commands(router_id, internet_channel_id, command_type, payload_json, status, result_status, result, started_at, finished_at, completed_at, updated_at) "
            "values (%s, %s, 'watchdog_recovery_simulation', %s::jsonb, 'completed', 'success_verified', %s::jsonb, now(), now(), now(), now()) returning *",
            (router["id"], channel_id, json.dumps({"scenario": scenario}), json.dumps(sanitize_value(event_payload))),
        )
        audit_log("watchdog_health_success", "router", str(router["id"]), {"internet_channel_id": channel_id, "source": "simulation"}, str(user["id"]), request.client.host if request.client else None)
        return {"status": "ok", "incident": sanitize_value(incident) if incident else None, "decision": None, "task": sanitize_value(task) if task else None}
    incident_type = "profile_path_failed" if scenario == "simulate_profile_path_failed" else "wan_down"
    event_payload = {
        "incident_type": incident_type,
        "health_status": incident_type,
        "consecutive_failures": positive_int(payload.get("consecutive_failures"), 3, minimum=1, maximum=100000),
        "failed_seconds": positive_int(payload.get("failed_seconds"), 30, minimum=1, maximum=31536000),
        "direct_ip": str(router.get("direct_ip") or router.get("current_external_ip") or "") if incident_type != "wan_down" else "",
        "proxy_ip": "",
        "backend_health": "ok" if incident_type == "profile_path_failed" else "unknown",
        "sing_box_status": router.get("sing_box_status") or "running",
        "listener_2080": incident_type == "profile_path_failed",
        "applied_config_version": router.get("applied_config_version"),
    }
    options = {key: payload[key] for key in ("simulate_prior_attempts", "simulate_last_attempt_seconds_ago", "ignore_cooldown") if key in payload}
    result = upsert_watchdog_incident(str(router["id"]), channel_id, event_payload, "simulation", options)
    audit_log("watchdog_health_failure", "router", str(router["id"]), {"internet_channel_id": channel_id, "health_status": incident_type, "source": "simulation"}, str(user["id"]), request.client.host if request.client else None)
    return result


@app.post("/api/internet-channels/{channel_id}/assign-vpn-config")
def assign_channel_config(request: Request, channel_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    config_id = payload.get("vpn_config_id")
    if not config_id:
        raise HTTPException(status_code=400, detail="vpn_config_id_required")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("select id from internet_channels where id = %s and coalesce(status, 'active') <> 'disabled'", (channel_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="channel_not_found")
            profile = lock_access_profile_for_channel(cur, str(config_id), channel_id)
            channel = assign_locked_access_profile_to_channel(cur, channel_id, str(profile["id"]))
            ensure_active_policy_for_bound_channel(cur, channel_id)
        conn.commit()
    audit_log("vpn_config_assigned", "internet_channel", channel_id, {"vpn_config_id": str(config_id)}, str(user["id"]), request.client.host if request.client else None)
    return channel


@app.post("/api/internet-channels/{channel_id}/unassign-vpn-config")
def unassign_channel_config(channel_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, str]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("select assigned_vpn_config_id from internet_channels where id = %s", (channel_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="channel_not_found")
            if row["assigned_vpn_config_id"]:
                cur.execute("update vpn_configs set assigned_internet_channel_id = null, status = 'free', updated_at = now() where id = %s", (row["assigned_vpn_config_id"],))
            cur.execute("update internet_channels set assigned_vpn_config_id = null, updated_at = now() where id = %s", (channel_id,))
        conn.commit()
    return {"status": "ok"}


@app.post("/api/internet-channels/{channel_id}/replace-vpn-config-and-push")
def replace_channel_config_and_push(request: Request, channel_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    config_id = payload.get("vpn_config_id") or payload.get("access_profile_id")
    if not payload.get("confirm"):
        raise HTTPException(status_code=400, detail="confirmation_required")
    if not config_id:
        raise HTTPException(status_code=400, detail="vpn_config_id_required")
    channel = assign_channel_config(request, channel_id, {"vpn_config_id": config_id}, user)
    channel_routers = query_all(
        "select r.* from router_channel_bindings rcb join routers r on r.id = rcb.router_id "
        "where rcb.internet_channel_id = %s and rcb.status = 'active' and coalesce(r.status, 'active') not in ('disabled', 'blocked') order by rcb.priority asc, r.created_at desc",
        (channel_id,),
    )
    queued: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for router in channel_routers:
        router_id = str(router["id"])
        readiness = router_profile_apply_readiness(router_id)
        if not readiness["enabled"]:
            skipped.append({"router_id": router_id, "router_name": router.get("name") or router.get("hostname"), "reasons": readiness["reasons"]})
            continue
        command = queue_router_profile_apply(router_id, "channel_profile_replace")
        queued.append({"router_id": router_id, "router_name": router.get("name") or router.get("hostname"), "command_id": str(command["id"]), "command_type": command.get("command_type")})
    audit_log("channel_profile_replaced_and_push_queued", "internet_channel", channel_id, {"vpn_config_id": str(config_id), "queued": len(queued), "skipped": len(skipped)}, str(user["id"]), request.client.host if request.client else None)
    return {"status": "ok", "channel": channel, "queued": queued, "skipped": skipped}


@app.get("/api/routers")
def list_routers(_: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all(
        "select r.*, c.name client_name, s.name site_name, ic.id internet_channel_id, ic.code internet_channel_code, "
        "vc.id assigned_vpn_config_id, vc.title assigned_vpn_config_title, vc.connection_url_masked assigned_vpn_config_masked, "
        "vc.config_version assigned_config_version, "
        "case "
        "when r.status in ('disabled', 'paused', 'blocked') then r.status "
        "when r.last_seen_at is not null and r.last_seen_at < now() - interval '5 minutes' then 'offline' "
        "else coalesce(r.status, 'unknown') end effective_status, "
        "case when r.last_seen_at is null then null else floor(extract(epoch from (now() - r.last_seen_at)))::integer end seconds_since_seen "
        "from routers r "
        "left join clients c on c.id = r.client_id "
        "left join sites s on s.id = r.site_id "
        "left join router_channel_bindings rcb on rcb.router_id = r.id and rcb.is_primary = true and rcb.status = 'active' "
        "left join internet_channels ic on ic.id = rcb.internet_channel_id and coalesce(ic.status, 'active') <> 'disabled' "
        "left join vpn_configs vc on vc.id = ic.assigned_vpn_config_id "
        "order by r.created_at desc"
    )


@app.post("/api/routers")
def create_router(request: Request, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    data = allowed_fields(payload, ROUTER_FIELDS)
    channel_id = payload.get("internet_channel_id")
    if channel_id:
        channel = query_one("select id, client_id, site_id from internet_channels where id = %s and coalesce(status, 'active') <> 'disabled'", (channel_id,))
        if not channel:
            raise HTTPException(status_code=404, detail="channel_not_found")
        data["client_id"] = data.get("client_id") or channel.get("client_id")
        data["site_id"] = data.get("site_id") or channel.get("site_id")
    if data.get("site_id"):
        site = query_one("select id, client_id from sites where id = %s", (data["site_id"],))
        if not site:
            raise HTTPException(status_code=404, detail="site_not_found")
        if data.get("client_id") and str(data["client_id"]) != str(site["client_id"]):
            raise HTTPException(status_code=400, detail="site_client_mismatch")
        data["client_id"] = data.get("client_id") or site["client_id"]
    if not data.get("client_id"):
        raise HTTPException(status_code=400, detail="client_id_required")
    data["name"] = data.get("name") or payload.get("router_name") or "OpenWrt"
    data["status"] = data.get("status") or "waiting_config"
    data["podkop_status"] = data.get("podkop_status") or "unknown"
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "insert into routers(client_id, site_id, name, model, board, architecture, openwrt_version, kernel_version, agent_version, status, podkop_status, current_external_ip, current_wan_interface, notes) "
                "values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning *",
                (
                    data.get("client_id"), data.get("site_id"), data.get("name"), data.get("model"), data.get("board"), data.get("architecture"),
                    data.get("openwrt_version"), data.get("kernel_version"), data.get("agent_version"), data.get("status"), data.get("podkop_status"),
                    data.get("current_external_ip"), data.get("current_wan_interface"), data.get("notes"),
                ),
            )
            router = cur.fetchone()
            if channel_id:
                cur.execute(
                    "insert into router_channel_bindings(router_id, internet_channel_id, is_primary, priority, status) "
                    "values (%s, %s, true, 100, 'active') on conflict (router_id, internet_channel_id) do update set is_primary = true, status = 'active', updated_at = now()",
                    (router["id"], channel_id),
                )
                ensure_active_policy_for_bound_channel(cur, str(channel_id))
        conn.commit()
    audit_log("router_created", "router", str(router["id"]), {"internet_channel_id": str(channel_id or "")}, str(user["id"]), request.client.host if request.client else None)
    return router


@app.get("/api/routers/{router_id}")
def get_router(router_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    row = query_one("select * from routers where id = %s", (router_id,))
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    return row


@app.patch("/api/routers/{router_id}")
def patch_router(router_id: str, payload: dict[str, Any] = Body(...), _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return update_row("routers", router_id, allowed_fields(payload, ROUTER_FIELDS - {"client_id", "site_id"}))


@app.delete("/api/routers/{router_id}")
def delete_router(router_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            rows = hard_delete_router_scope(cur, "id = %s", (router_id,))
            row = rows[0] if rows else None
        conn.commit()
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    return row


@app.post("/api/routers/{router_id}/setup-link")
def create_router_setup_link(request: Request, router_id: str, payload: dict[str, Any] = Body(default={}), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    router = query_one(
        "select r.id, r.client_id, r.site_id, r.name, r.hostname, rcb.internet_channel_id "
        "from routers r left join router_channel_bindings rcb on rcb.router_id = r.id and rcb.is_primary = true and rcb.status = 'active' "
        "where r.id = %s order by rcb.priority asc limit 1",
        (router_id,),
    )
    if not router:
        raise HTTPException(status_code=404, detail="router_not_found")
    body = {
        **payload,
        "router_id": router_id,
        "client_id": payload.get("client_id") or router.get("client_id"),
        "site_id": payload.get("site_id") or router.get("site_id"),
        "internet_channel_id": payload.get("internet_channel_id") or router.get("internet_channel_id"),
        "router_name": payload.get("router_name") or router.get("name") or router.get("hostname"),
        "expires_in_minutes": payload.get("expires_in_minutes") or 15,
        "install_mode": payload.get("install_mode") or "execute",
    }
    return create_enrollment_token(request, body, user)


@app.get("/api/routers/{router_id}/setup-link/status")
def router_setup_link_status(router_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    router = query_one("select id, status, last_seen_at from routers where id = %s", (router_id,))
    if not router:
        raise HTTPException(status_code=404, detail="router_not_found")
    token = query_one(
        "select id, status, expires_at, used_at, created_at from enrollment_tokens where router_id = %s order by created_at desc limit 1",
        (router_id,),
    )
    return {"router": router, "setup_link": token, "connected": bool(router.get("last_seen_at"))}


@app.post("/api/routers/{router_id}/setup-link/refresh")
def refresh_router_setup_link(request: Request, router_id: str, payload: dict[str, Any] = Body(default={}), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return create_router_setup_link(request, router_id, {**payload, "expires_in_minutes": payload.get("expires_in_minutes") or 15}, user)


@app.post("/api/routers/{router_id}/bind-channel")
def bind_router_channel(router_id: str, payload: dict[str, Any] = Body(...), _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    channel_id = payload.get("internet_channel_id")
    if not channel_id:
        raise HTTPException(status_code=400, detail="internet_channel_id_required")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "insert into router_channel_bindings(router_id, internet_channel_id, wan_interface, is_primary, priority, status) "
                "values (%s, %s, %s, %s, %s, 'active') "
                "on conflict (router_id, internet_channel_id) do update set wan_interface = excluded.wan_interface, "
                "is_primary = excluded.is_primary, priority = excluded.priority, status = 'active', updated_at = now() returning *",
                (router_id, channel_id, payload.get("wan_interface"), payload.get("is_primary", True), payload.get("priority", 100)),
            )
            row = cur.fetchone()
            ensure_active_policy_for_bound_channel(cur, str(channel_id))
        conn.commit()
    return row or {"status": "ok"}


@app.post("/api/routers/{router_id}/queue-command")
def queue_command(router_id: str, payload: dict[str, Any] = Body(...), _: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    command_type = payload.get("command_type")
    if command_type not in ALLOWED_COMMAND_TYPES:
        raise HTTPException(status_code=400, detail="command_type_not_allowed")
    if command_type not in GENERIC_QUEUE_COMMAND_TYPES:
        raise HTTPException(status_code=400, detail="command_requires_dedicated_endpoint")
    return create_router_command(router_id, command_type, payload.get("payload", {}), payload.get("internet_channel_id"))


@app.get("/api/routers/{router_id}/apply-readiness")
def get_apply_readiness(router_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return router_profile_apply_readiness(router_id)


@app.post("/api/routers/{router_id}/commands/run-healthcheck")
def request_router_healthcheck(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    context = get_router_apply_context(router_id)
    payload = {
        "podkop_url_field": context.get("podkop_url_field") or "podkop.main.proxy_string",
        "mixed_proxy_port": int(context.get("mixed_proxy_port") or 2080),
    }
    row = create_router_command(router_id, "run_healthcheck", payload, context.get("internet_channel_id"))
    audit_log("router_healthcheck_requested", "router", router_id, {"command_id": str(row["id"])}, str(user["id"]), request.client.host if request.client else None)
    return row


@app.post("/api/routers/{router_id}/commands/podkop-audit")
def request_podkop_audit(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    context = get_router_apply_context(router_id)
    row = create_router_command(router_id, "podkop_audit", {"mixed_proxy_port": int(context.get("mixed_proxy_port") or 2080)}, context.get("internet_channel_id"))
    audit_log("router_podkop_audit_requested", "router", router_id, {"command_id": str(row["id"])}, str(user["id"]), request.client.host if request.client else None)
    return row


@app.post("/api/routers/{router_id}/commands/audit")
def request_router_audit(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return request_podkop_audit(request, router_id, user)


@app.post("/api/routers/{router_id}/commands/restart-podkop")
def request_podkop_restart(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    context = get_router_apply_context(router_id)
    row = create_router_command(router_id, "restart_podkop", {"mixed_proxy_port": int(context.get("mixed_proxy_port") or 2080)}, context.get("internet_channel_id"))
    audit_log("router_podkop_restart_requested", "router", router_id, {"command_id": str(row["id"])}, str(user["id"]), request.client.host if request.client else None)
    return row


@app.post("/api/routers/{router_id}/commands/rollback-test")
def request_rollback_test(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    readiness = router_apply_readiness(router_id)
    if not readiness["enabled"]:
        raise HTTPException(status_code=400, detail={"reasons": readiness["reasons"]})
    context = get_router_apply_context(router_id)
    payload = {
        "podkop_url_field": context.get("podkop_url_field"),
        "mixed_proxy_port": int(context.get("mixed_proxy_port") or 2080),
        "use_current_url": True,
        "force_healthcheck_fail": True,
        "rollback_on_fail": True,
        "vpn_config_id": str(context.get("vpn_config_id")),
        "masked_vpn_url": context.get("connection_url_masked"),
    }
    row = create_router_command(router_id, "apply_connection_url_test_force_failure", payload, context.get("internet_channel_id"), context.get("config_version"))
    audit_log("apply_connection_url_requested", "router", router_id, {"mode": "rollback_test", "command_id": str(row["id"]), "config_version": context.get("config_version")}, str(user["id"]), request.client.host if request.client else None)
    audit_log("apply_connection_url_command_created", "router", router_id, {"mode": "rollback_test", "command_id": str(row["id"])}, str(user["id"]), request.client.host if request.client else None)
    return row


@app.post("/api/routers/{router_id}/commands/apply-current-config")
def request_apply_current_config(request: Request, router_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    if not payload.get("confirm"):
        raise HTTPException(status_code=400, detail="confirmation_required")
    readiness = router_profile_apply_readiness(router_id)
    if not readiness["enabled"]:
        raise HTTPException(status_code=400, detail={"reasons": readiness["reasons"], "readiness": readiness})
    row = queue_router_profile_apply(router_id, "manual_apply_current_config")
    audit_log("apply_connection_url_requested", "router", router_id, {"command_id": str(row["id"]), "command_type": row.get("command_type"), "mode": readiness.get("mode")}, str(user["id"]), request.client.host if request.client else None)
    return row


@app.get("/api/routers/{router_id}/commands")
def router_commands(router_id: str, _: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all("select * from commands where router_id = %s order by created_at desc limit 100", (router_id,))


@app.get("/api/routers/{router_id}/events")
def router_events(router_id: str, _: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all("select * from audit_logs where entity_id = %s order by created_at desc limit 100", (router_id,))


class CommandDeliveryError(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def fail_router_command_delivery(command_id: str, reason: str) -> None:
    execute(
        "update commands set status = 'failed', result_status = %s, error_message = %s, finished_at = now(), updated_at = now() where id = %s",
        (reason, reason, command_id),
    )


def build_router_command_response_lines(router_id: str, router: dict[str, Any], command: dict[str, Any]) -> list[str]:
    payload = command.get("payload_json") or {}
    command_type = command["command_type"]
    lines = [
        f"COMMAND={command_type}",
        f"COMMAND_ID={command['id']}",
        f"CONFIG_VERSION={command.get('config_version') or payload.get('config_version') or ''}",
        f"PODKOP_URL_FIELD={payload.get('podkop_url_field') or router.get('podkop_url_field') or 'podkop.main.proxy_string'}",
        f"MIXED_PROXY_PORT={payload.get('mixed_proxy_port') or router.get('mixed_proxy_port') or 2080}",
        f"ROLLBACK_ON_FAIL={1 if payload.get('rollback_on_fail', True) else 0}",
    ]
    if payload.get("force_healthcheck_fail"):
        lines.append("FORCE_HEALTHCHECK_FAIL=1")
    if payload.get("use_current_url"):
        lines.append("USE_CURRENT_URL=1")
    if payload.get("initial_provision") or command_type == "initial_provision_podkop_profile":
        lines.append("INITIAL_PROVISION=1")
    if command_type in {"apply_connection_url", "initial_provision_podkop_profile"}:
        secret_id = payload.get("url_secret_id")
        if not secret_id:
            raise CommandDeliveryError("url_secret_missing")
        context = get_router_apply_context(router_id)
        payload_profile_id = str(payload.get("vpn_config_id") or "")
        if payload_profile_id and str(context.get("vpn_config_id") or "") != payload_profile_id:
            raise CommandDeliveryError("vpn_config_scope_mismatch")
        if str(context.get("connection_url_secret_id") or "") != str(secret_id):
            raise CommandDeliveryError("url_secret_scope_mismatch")
        try:
            raw_url = get_secret(str(secret_id))
        except HTTPException as exc:
            raise CommandDeliveryError("url_secret_unavailable") from exc
        except Exception as exc:
            raise CommandDeliveryError("url_secret_unavailable") from exc
        if not is_allowed_vpn_url(raw_url):
            raise CommandDeliveryError("url_scheme_not_allowed")
        lines.append("URL_B64=" + base64.b64encode(raw_url.encode("utf-8")).decode("ascii"))
    return lines


@app.get("/api/router/next-command")
def router_next_command(request: Request) -> PlainTextResponse:
    router_id = request.query_params.get("router_id")
    token = router_token_from_request(request)
    router = require_router_auth(router_id, token)
    expire_stale_router_commands(str(router_id))
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("update routers set last_seen_at = now(), command_runner_last_seen_at = now(), updated_at = now() where id = %s", (router_id,))
            cur.execute(
                "select * from commands where router_id = %s and status = 'queued' and command_type = any(%s) "
                "order by created_at asc limit 1 for update skip locked",
                (router_id, list(ALLOWED_COMMAND_TYPES)),
            )
            command = cur.fetchone()
            if not command:
                conn.commit()
                return PlainTextResponse("COMMAND=none\n", media_type="text/plain")
            cur.execute("update commands set status = 'running', picked_up_at = now(), started_at = coalesce(started_at, now()), updated_at = now() where id = %s", (command["id"],))
        conn.commit()
    try:
        lines = build_router_command_response_lines(str(router_id), router, command)
    except CommandDeliveryError as exc:
        fail_router_command_delivery(str(command["id"]), exc.reason)
        audit_log("router_command_delivery_failed", "command", str(command["id"]), {"reason": exc.reason, "router_id": str(router_id)})
        return PlainTextResponse("COMMAND=none\n", media_type="text/plain")
    return PlainTextResponse("\n".join(lines) + "\n", media_type="text/plain")


@app.post("/api/enrollment-tokens")
def create_enrollment_token(request: Request, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    token = py_secrets.token_urlsafe(32)
    if payload.get("expires_in_minutes"):
        expires_at = now_utc() + timedelta(minutes=max(1, int(payload.get("expires_in_minutes") or 15)))
    else:
        expires_at = now_utc() + timedelta(hours=float(payload.get("expires_in_hours") or 24))
    router_name = payload.get("router_name") or payload.get("router_display_name") or payload.get("name")
    channel = payload.get("channel") or "stable"
    install_mode = payload.get("install_mode") or "dry_run"
    if install_mode not in {"dry_run", "execute"}:
        raise HTTPException(status_code=400, detail="invalid_install_mode")
    router_id = payload.get("router_id")
    if router_id:
        router = query_one("select id, client_id, site_id, name from routers where id = %s", (router_id,))
        if not router:
            raise HTTPException(status_code=404, detail="router_not_found")
        execute("update enrollment_tokens set status = 'revoked' where router_id = %s and status in ('pending', 'active')", (router_id,))
        router_name = router_name or router.get("name")
    row = execute_one(
        "insert into enrollment_tokens(token_hash, client_id, site_id, internet_channel_id, router_id, router_name, status, expires_at, max_uses, used_count, created_by, notes) "
        "values (%s, %s, %s, %s, %s, %s, 'pending', %s, 1, 0, %s, %s) returning *",
        (hash_token(token), payload.get("client_id"), payload.get("site_id"), payload.get("internet_channel_id"), router_id, router_name, expires_at, str(user["id"]), payload.get("notes")),
    )
    command = build_enrollment_command(token, install_mode, channel)
    audit_log(
        "enrollment_token_created",
        "enrollment_token",
        str(row["id"]),
        {"expires_at": expires_at.isoformat(), "max_uses": 1, "channel": channel, "install_mode": install_mode},
        str(user["id"]),
        request.client.host if request.client else None,
    )
    public_row = {key: value for key, value in row.items() if key != "token_hash"}
    return {
        **public_row,
        "token": token,
        "token_shown_once": True,
        "command": command,
        "channel": channel,
        "install_mode": install_mode,
        "links": system_links(user),
    }


@app.get("/api/enrollment-tokens")
def list_enrollment_tokens(_: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all(
        "select et.id, et.client_id, c.name client_name, et.site_id, s.name site_name, et.internet_channel_id, "
        "ic.code internet_channel_code, et.router_id, et.router_name, et.status, et.expires_at, et.used_at, "
        "coalesce(et.max_uses, 1) max_uses, coalesce(et.used_count, 0) used_count, et.created_at, et.notes "
        "from enrollment_tokens et "
        "left join clients c on c.id = et.client_id "
        "left join sites s on s.id = et.site_id "
        "left join internet_channels ic on ic.id = et.internet_channel_id "
        "order by et.created_at desc"
    )


@app.delete("/api/enrollment-tokens/{token_id}")
def revoke_enrollment_token(token_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, str]:
    row = execute_one("update enrollment_tokens set status = 'revoked' where id = %s returning id", (token_id,))
    if not row:
        raise HTTPException(status_code=404, detail="setup_link_not_found")
    return {"status": "ok"}


def installer_script(token: str) -> str:
    api_base = settings.public_api_url.rstrip("/")
    return f"""#!/bin/sh
set -u
API_BASE="{api_base}"
TOKEN="{token}"
echo "=== EdgeLink Device Enrollment ==="
if [ ! -f /etc/openwrt_release ]; then
  echo "This device does not look like OpenWrt. Stop."
  exit 1
fi
. /etc/openwrt_release 2>/dev/null || true
HOSTNAME="$(hostname 2>/dev/null || echo OpenWrt)"
BOARD_JSON="$(ubus call system board 2>/dev/null || echo '{{}}')"
MODEL="$(echo "$BOARD_JSON" | sed -n 's/.*"model"[[:space:]]*:[[:space:]]*"\\([^"]*\\)".*/\\1/p' | head -n 1)"
BOARD="$(echo "$BOARD_JSON" | sed -n 's/.*"board_name"[[:space:]]*:[[:space:]]*"\\([^"]*\\)".*/\\1/p' | head -n 1)"
KERNEL="$(uname -r 2>/dev/null || true)"
ARCH="$(uname -m 2>/dev/null || true)"
OPENWRT_VERSION="${{DISTRIB_RELEASE:-unknown}}"
OVERLAY_FREE_KB="$(df -k /overlay 2>/dev/null | awk 'NR==2 {{print $4}}')"
HAS_WGET=0; command -v wget >/dev/null 2>&1 && HAS_WGET=1
HAS_CURL=0; command -v curl >/dev/null 2>&1 && HAS_CURL=1
HAS_JQ=0; command -v jq >/dev/null 2>&1 && HAS_JQ=1
HAS_UCI=0; command -v uci >/dev/null 2>&1 && HAS_UCI=1
API_HOST="$(echo "$API_BASE" | sed 's#^[a-zA-Z][a-zA-Z0-9+.-]*://##; s#/.*##')"
HAS_PODKOP=0
PODKOP_STATUS="podkop_missing"
if uci show podkop >/dev/null 2>&1; then
  HAS_PODKOP=1
  if service podkop status >/dev/null 2>&1; then PODKOP_STATUS="podkop_running"; else PODKOP_STATUS="podkop_stopped"; fi
fi
EXTERNAL_IP="$(wget -qO- -T 15 https://api.ipify.org 2>/dev/null || true)"
DEFAULT_ROUTE="$(ip route 2>/dev/null | awk '/^default/ {{print; exit}}')"
WAN_INTERFACE="$(ip route 2>/dev/null | awk '/^default/ {{for(i=1;i<=NF;i++) if($i=="dev") print $(i+1); exit}}')"
nslookup "$API_HOST" >/dev/null 2>&1 && DNS_OK=true || DNS_OK=false
PAYLOAD="token=$TOKEN
hostname=$HOSTNAME
model=$MODEL
board=$BOARD
architecture=$ARCH
openwrt_version=$OPENWRT_VERSION
kernel_version=$KERNEL
external_ip=$EXTERNAL_IP
default_route=$DEFAULT_ROUTE
wan_interface=$WAN_INTERFACE
has_podkop=$HAS_PODKOP
podkop_status=$PODKOP_STATUS
has_wget=$HAS_WGET
has_curl=$HAS_CURL
has_jq=$HAS_JQ
has_uci=$HAS_UCI
overlay_free_kb=$OVERLAY_FREE_KB
dns_ok=$DNS_OK
timestamp=$(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || date)"
echo "Sending audit to $API_BASE"
RESP="$(wget -qO- -T 30 --header='Content-Type: text/plain' --post-data="$PAYLOAD" "$API_BASE/api/router/enroll" 2>/dev/null || true)"
if echo "$RESP" | grep -q '"status"[[:space:]]*:[[:space:]]*"ok"'; then
  echo "Backend accepted enrollment."
else
  echo "Backend enrollment failed or returned unexpected response."
  echo "$RESP" | sed 's/"agent_token":"[^"]*"/"agent_token":"***"/g'
fi
if [ "$HAS_PODKOP" = "0" ]; then
  echo "Device service is not ready yet. Enrollment was recorded for later configuration."
  exit 0
fi
echo "Enrollment finished. No access profile was applied by this installer."
"""


@app.get("/i/{token}")
def installer(token: str) -> PlainTextResponse:
    row = query_one(
        "select id from enrollment_tokens where token_hash = %s and status in ('pending', 'active') and expires_at > now() and coalesce(used_count, 0) < coalesce(max_uses, 1)",
        (hash_token(token),),
    )
    if not row:
        raise HTTPException(status_code=404, detail="invalid_or_expired_token")
    return PlainTextResponse(installer_script(token), media_type="text/x-shellscript")


@app.get("/install")
def install_placeholder() -> PlainTextResponse:
    return PlainTextResponse("Use /i/{token}. EdgeLink Device Enrollment does not apply access profiles.\n")


async def parse_router_payload(request: Request) -> dict[str, Any]:
    body = await request.body()
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            return json.loads(body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail="invalid_json_payload") from exc
    payload: dict[str, Any] = {}
    for line in body.decode("utf-8", errors="replace").splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        payload[key.strip()] = value.strip()
    return payload


@app.post("/api/router/enroll")
async def router_enroll(request: Request) -> dict[str, Any]:
    payload = await parse_router_payload(request)
    token = payload.get("enrollment_token") or payload.get("token")
    if not token:
        raise HTTPException(status_code=400, detail="enrollment_token_required")
    enforce_enrollment_failure_limit(token)
    token_row = query_one(
        "select * from enrollment_tokens where token_hash = %s and status in ('pending', 'active') "
        "and expires_at > now() and coalesce(used_count, 0) < coalesce(max_uses, 1)",
        (hash_token(token),),
    )
    if not token_row:
        record_enrollment_failure(token)
        audit_log("router_enrollment_rejected", "enrollment_token", None, {"reason": "invalid_or_expired_or_used"})
        raise HTTPException(status_code=401, detail="invalid_or_expired_token")
    podkop_status = payload.get("podkop_status") or ("podkop_installed" if str(payload.get("has_podkop")).lower() in {"1", "true", "yes"} else "podkop_missing")
    router_status = "podkop_missing" if podkop_status == "podkop_missing" else "waiting_config"
    router_token = py_secrets.token_urlsafe(32)
    data = {
        "client_id": token_row.get("client_id"),
        "site_id": token_row.get("site_id"),
        "name": token_row.get("router_name") or payload.get("hostname") or "OpenWrt",
        "model": payload.get("model"),
        "board": payload.get("board"),
        "architecture": payload.get("architecture"),
        "openwrt_version": payload.get("openwrt_version"),
        "kernel_version": payload.get("kernel_version"),
        "agent_version": "0.1.0",
        "agent_token_hash": hash_token(router_token),
        "status": router_status,
        "podkop_status": podkop_status,
        "current_external_ip": payload.get("external_ip") or None,
        "current_wan_interface": payload.get("wan_interface"),
        "podkop_url_field": "podkop.main.proxy_string",
        "mixed_proxy_port": 2080,
        "last_seen_at": now_utc(),
    }
    if token_row.get("router_id"):
        update_data = {k: v for k, v in data.items() if v is not None}
        columns = list(update_data.keys())
        assignments = ", ".join([f"{column} = %s" for column in columns])
        router = execute_one(
            f"update routers set {assignments}, updated_at = now() where id = %s returning *",
            [update_data[column] for column in columns] + [token_row["router_id"]],
        )
        if not router:
            record_enrollment_failure(token)
            audit_log("router_enrollment_rejected", "enrollment_token", str(token_row["id"]), {"reason": "router_not_found"})
            raise HTTPException(status_code=404, detail="router_not_found")
    else:
        router = insert_row("routers", {k: v for k, v in data.items() if v is not None})
    if token_row.get("internet_channel_id"):
        execute(
            "insert into router_channel_bindings(router_id, internet_channel_id, wan_interface, is_primary, priority, status) "
            "values (%s, %s, %s, true, 100, 'active') "
            "on conflict (router_id, internet_channel_id) do nothing",
            (router["id"], token_row["internet_channel_id"], payload.get("wan_interface")),
        )
        if payload.get("external_ip"):
            execute(
                "update internet_channels set current_external_ip = %s, last_seen_at = now(), updated_at = now() where id = %s",
                (payload.get("external_ip"), token_row["internet_channel_id"]),
            )
            execute(
                "insert into internet_channel_ip_history(internet_channel_id, external_ip, seen_by_router_id, source) "
                "values (%s, %s, %s, 'router_enroll')",
                (token_row["internet_channel_id"], payload.get("external_ip"), router["id"]),
            )
    execute(
        "update enrollment_tokens set status = 'used', used_count = coalesce(used_count, 0) + 1, used_at = now(), router_id = %s where id = %s",
        (router["id"], token_row["id"]),
    )
    execute(
        "update commands set status = 'failed', result_status = 'superseded_by_enrollment', error_message = 'superseded_by_enrollment', "
        "finished_at = now(), updated_at = now() where router_id = %s and status in ('queued', 'running')",
        (router["id"],),
    )
    initial_command = queue_initial_provision_if_ready(str(router["id"]))
    if token_row.get("internet_channel_id"):
        ensure_active_policy_for_bound_channel_id(str(token_row["internet_channel_id"]))
    audit_log("router_enrolled", "router", str(router["id"]), {"podkop_status": podkop_status, "internet_channel_id": str(token_row.get("internet_channel_id") or "")})
    return {
        "status": "ok",
        "router_id": router["id"],
        "router_token": router_token,
        "initial_provision_queued": bool(initial_command),
        "backend_urls": {
            "api_base": settings.public_api_url.rstrip("/"),
            "next_command": "/api/router/next-command",
            "command_result": "/api/router/command-result",
            "watchdog_policy": "/api/router/watchdog-policy",
            "incidents": "/api/router/incidents",
            "install_result": "/api/router/install-result",
        },
        "polling_interval": 8,
        "feature_flags": {
            "outbound_command_polling": True,
            "inbound_ssh_required": False,
            "watchdog_reports": True,
        },
        "podkop_status": podkop_status,
    }


@app.post("/api/router/install-result")
async def router_install_result(request: Request) -> dict[str, str]:
    payload = await parse_router_payload(request)
    router_id = payload.get("router_id")
    token = router_token_from_request(request, payload)
    router = require_router_auth(router_id, token)
    sanitized = sanitize_value({key: value for key, value in payload.items() if key not in {"router_token", "agent_token"}})
    health_status = payload.get("health_status") or payload.get("status")
    sing_box_status = payload.get("sing_box_status")
    podkop_status = payload.get("podkop_status")
    execute(
        "update routers set last_seen_at = now(), agent_version = coalesce(%s, agent_version), "
        "podkop_status = coalesce(%s, podkop_status), sing_box_status = coalesce(%s, sing_box_status), "
        "last_healthcheck_status = coalesce(%s, last_healthcheck_status), last_healthcheck_at = now(), "
        "podkop_url_field = coalesce(podkop_url_field, 'podkop.main.proxy_string'), mixed_proxy_port = coalesce(mixed_proxy_port, 2080), updated_at = now() "
        "where id = %s",
        (payload.get("agent_version"), podkop_status, sing_box_status, health_status, router["id"]),
    )
    audit_log("router_install_result", "router", str(router["id"]), sanitized)
    return {"status": "ok"}


@app.post("/api/router/enroll/audit")
def router_enroll_audit(payload: RouterAuditPayload) -> dict[str, Any]:
    return {
        "status": "accepted",
        "mode": "mock",
        "phase": settings.phase,
        "message": "Router audit payload accepted. No router changes are performed by the audit endpoint.",
        "received": payload.model_dump(),
    }


@app.post("/api/router/heartbeat")
def router_heartbeat(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    router_id = payload.get("router_id")
    agent_token = payload.get("agent_token")
    if not router_id or not agent_token:
        raise HTTPException(status_code=400, detail="router_id_and_agent_token_required")
    row = query_one("select id, agent_token_hash from routers where id = %s", (router_id,))
    if not row or row["agent_token_hash"] != hash_token(agent_token):
        raise HTTPException(status_code=401, detail="invalid_agent_token")
    podkop_status = payload.get("podkop_status")
    status_value = podkop_status or payload.get("vpn_status")
    if status_value:
        execute(
            "update routers set last_seen_at = now(), current_external_ip = coalesce(%s, current_external_ip), "
            "agent_version = coalesce(%s, agent_version), status = %s, podkop_status = coalesce(%s, podkop_status), "
            "updated_at = now() where id = %s",
            (payload.get("external_ip"), payload.get("agent_version"), status_value, podkop_status, router_id),
        )
    else:
        execute(
            "update routers set last_seen_at = now(), current_external_ip = coalesce(%s, current_external_ip), "
            "agent_version = coalesce(%s, agent_version), updated_at = now() where id = %s",
            (payload.get("external_ip"), payload.get("agent_version"), router_id),
        )
    commands = query_all(
        "select id, command_type, payload_json from commands where router_id = %s and status = 'queued' order by created_at asc limit 5",
        (router_id,),
    )
    return {"status": "ok", "commands": commands}


@app.get("/api/router/watchdog-policy")
def router_watchdog_policy(request: Request) -> PlainTextResponse:
    router_id = request.query_params.get("router_id")
    token = router_token_from_request(request)
    require_router_auth(router_id, token)
    policy = watchdog_policy_for_router(str(router_id))
    return PlainTextResponse(watchdog_policy_text(policy), media_type="text/plain")


@app.post("/api/router/incidents")
async def router_incident_report(request: Request) -> dict[str, Any]:
    payload = await parse_router_payload(request)
    router_id = payload.get("router_id")
    token = router_token_from_request(request, payload)
    router = require_router_auth(router_id, token)
    channel_id = payload.get("internet_channel_id") or (primary_channel_for_router(str(router_id)) or {}).get("internet_channel_id")
    policy = get_channel_policy(str(channel_id)) if channel_id else {**WATCHDOG_POLICY_DEFAULTS}
    status_value = normalize_health_status(payload.get("health_status") or payload.get("incident_type"))
    failed_seconds = positive_int(payload.get("failed_seconds"), 0, minimum=0, maximum=31536000)
    if status_value == "success_verified":
        result = upsert_watchdog_incident(str(router["id"]), str(channel_id) if channel_id else None, {**payload, "health_status": status_value, "failed_seconds": 0, "consecutive_failures": 0}, "watchdog")
        return result
    audit_log("watchdog_health_failure", "router", str(router["id"]), {"internet_channel_id": str(channel_id or ""), "health_status": status_value, "failed_seconds": failed_seconds})
    record_watchdog_router_state(str(router["id"]), {**payload, "health_status": status_value})
    if failed_seconds < int(policy.get("fail_threshold_seconds") or 15):
        return {"status": "ok", "incident": None, "decision": None, "task": None, "reason": "threshold_not_reached"}
    return upsert_watchdog_incident(str(router["id"]), str(channel_id) if channel_id else None, {**payload, "health_status": status_value, "incident_type": status_value}, "watchdog")


def handle_automation_command_result(command: dict[str, Any], router_id: str, status_value: str, payload: dict[str, Any], command_status: str) -> None:
    command_payload = command.get("payload_json") or {}
    action_id = command_payload.get("automation_action_id")
    if not action_id:
        return
    action = query_one("select * from automation_actions where id = %s", (action_id,))
    if not action:
        return
    if action.get("push_command_id") and str(action.get("push_command_id")) != str(command.get("id")):
        audit_log("automation_command_result_ignored", "automation_action", str(action_id), {"reason": "command_id_mismatch", "command_id": str(command.get("id"))})
        return
    if action.get("finished_at") or action.get("state") in CANARY_TERMINAL_STATES:
        audit_log("automation_command_result_ignored", "automation_action", str(action_id), {"reason": "action_already_terminal", "command_id": str(command.get("id")), "state": action.get("state")})
        return
    channel_id = str(action.get("internet_channel_id") or command.get("internet_channel_id") or "")
    profile_id = str(action.get("vpn_config_id") or command_payload.get("vpn_config_id") or "")
    scope_key = automation_scope_key(router_id, channel_id, profile_id)
    result = sanitize_value({key: value for key, value in payload.items() if key not in {"router_token", "agent_token"}})
    if status_value in APPLY_SUCCESS_STATUSES:
        execute("update automation_actions set push_result_json = %s::jsonb, push_finished_at = now(), updated_at = now() where id = %s", (json.dumps(result), action_id))
        execute("update channel_automation_policies set last_push_result = %s::jsonb, updated_at = now() where id = %s", (json.dumps(result), action.get("policy_id")))
        append_automation_state(str(action_id), "push_succeeded", {"command_id": str(command["id"]), "status": status_value})
        append_automation_state(str(action_id), "healthcheck_started", {"command_id": str(command["id"]), "health_status": payload.get("health_status") or status_value})
        append_automation_state(str(action_id), "success_verified", {"command_id": str(command["id"]), "health_status": payload.get("health_status") or status_value})
        notify_automation_event("automation_success_verified", action, "EdgeLink Manager\n\nАвтозамена VPN завершилась успешно. Роутер подтвердил новый профиль.", result)
        release_automation_lock(scope_key)
    elif status_value == "failed_rolled_back":
        execute("update automation_actions set push_result_json = %s::jsonb, rollback_result_json = %s::jsonb, push_finished_at = now(), updated_at = now() where id = %s", (json.dumps(result), json.dumps(result), action_id))
        execute("update channel_automation_policies set last_push_result = %s::jsonb, last_rollback_result = %s::jsonb, updated_at = now() where id = %s", (json.dumps(result), json.dumps(result), action.get("policy_id")))
        append_automation_state(str(action_id), "push_failed", {"command_id": str(command["id"]), "status": status_value})
        append_automation_state(str(action_id), "rollback_started", {"command_id": str(command["id"]), "status": status_value})
        append_automation_state(str(action_id), "rollback_succeeded", {"command_id": str(command["id"]), "status": status_value})
        notify_automation_event("automation_rollback_succeeded", action, "EdgeLink Manager\n\nАвтозамена VPN не прошла проверку, rollback выполнен успешно.", result)
        release_automation_lock(scope_key)
    elif status_value == "rollback_failed":
        execute("update automation_actions set push_result_json = %s::jsonb, rollback_result_json = %s::jsonb, push_finished_at = now(), updated_at = now() where id = %s", (json.dumps(result), json.dumps(result), action_id))
        execute(
            "update channel_automation_policies set kill_switch_enabled = true, global_automation_enabled = false, auto_refresh_allowed = false, auto_push_allowed = false, "
            "last_push_result = %s::jsonb, last_rollback_result = %s::jsonb, updated_at = now() where id = %s",
            (json.dumps(result), json.dumps(result), action.get("policy_id")),
        )
        append_automation_state(str(action_id), "push_failed", {"command_id": str(command["id"]), "status": status_value})
        append_automation_state(str(action_id), "rollback_started", {"command_id": str(command["id"]), "status": status_value})
        append_automation_state(str(action_id), "rollback_failed", {"command_id": str(command["id"]), "status": status_value})
        execute(
            "insert into incidents(router_id, internet_channel_id, incident_type, severity, status, title, details, updated_at) "
            "values (%s, %s, 'automation_rollback_failed', 'critical', 'open', 'Автоматический rollback не завершён', %s::jsonb, now())",
            (router_id, channel_id or None, json.dumps(sanitize_value({"automation_action_id": str(action_id), "command_id": str(command["id"]), "profile_id": profile_id}))),
        )
        audit_log("active_automation_kill_switch_enabled", "automation_action", str(action_id), {"reason": "rollback_failed", "command_id": str(command["id"])})
        notify_automation_event("automation_rollback_failed", action, "EdgeLink Manager\n\nКритично: автозамена VPN не прошла проверку, rollback не завершился. Стоп-кран включён.", result)
        release_automation_lock(scope_key)
    elif command_status == "failed":
        execute("update automation_actions set push_result_json = %s::jsonb, push_finished_at = now(), updated_at = now() where id = %s", (json.dumps(result), action_id))
        execute("update channel_automation_policies set last_push_result = %s::jsonb, updated_at = now() where id = %s", (json.dumps(result), action.get("policy_id")))
        append_automation_state(str(action_id), "push_failed", {"command_id": str(command["id"]), "status": status_value})
        if status_value == "healthcheck_failed":
            append_automation_state(str(action_id), "healthcheck_failed", {"command_id": str(command["id"]), "status": status_value})
        notify_automation_event("automation_push_failed", action, "EdgeLink Manager\n\nАвтозамена VPN: отправка/проверка нового профиля не прошла.\n\nStatus: " + str(status_value), result)
        release_automation_lock(scope_key)


@app.post("/api/router/command-result")
async def router_command_result(request: Request) -> dict[str, str]:
    payload = await parse_router_payload(request)
    router_id = payload.get("router_id")
    token = router_token_from_request(request, payload)
    require_router_auth(router_id, token)
    command_id = payload.get("command_id")
    status_value = payload.get("status")
    if not command_id:
        raise HTTPException(status_code=400, detail="command_id_required")
    if not status_value:
        raise HTTPException(status_code=400, detail="invalid_status")
    command = query_one("select * from commands where id = %s and router_id = %s", (command_id, router_id))
    if not command:
        raise HTTPException(status_code=404, detail="command_not_found")
    sanitized = sanitize_value({key: value for key, value in payload.items() if key not in {"router_token", "agent_token"}})
    if status_value in FINAL_SUCCESS_STATUSES:
        command_status = "success"
    elif status_value in FINAL_FAILURE_STATUSES:
        command_status = "failed"
    else:
        command_status = "running"
    direct_ip = payload.get("direct_ip") or None
    proxy_ip = payload.get("proxy_ip") or None
    backup_path = payload.get("backup_path") or None
    config_version = payload.get("config_version") or command.get("config_version")
    try:
        config_version_value = int(config_version) if config_version not in {None, ""} else None
    except (TypeError, ValueError):
        config_version_value = None
    result_vpn_config_id = (command.get("payload_json") or {}).get("vpn_config_id")
    apply_command = command["command_type"] in {"initial_provision_podkop_profile", "apply_connection_url", "apply_connection_url_test_force_failure"}
    final_command = command_status in {"success", "failed"}
    health_success = status_value in {"success_verified", "service_running_proxy_verified", "healthcheck_success"}
    real_apply_success = command["command_type"] in {"initial_provision_podkop_profile", "apply_connection_url"} and status_value in APPLY_SUCCESS_STATUSES
    execute(
        "update commands set status = %s, result_status = %s, result = %s::jsonb, error_message = %s, "
        "backup_path = coalesce(%s, backup_path), finished_at = case when %s in ('success','failed') then now() else finished_at end, updated_at = now() where id = %s",
        (command_status, status_value, json.dumps(sanitized), payload.get("error_message"), backup_path, command_status, command_id),
    )
    if command["command_type"] in {"run_healthcheck", "initial_provision_podkop_profile", "apply_connection_url", "apply_connection_url_test_force_failure", "podkop_audit", "restart_podkop"}:
        execute(
            "update routers set last_seen_at = now(), direct_ip = coalesce(%s::inet, direct_ip), proxy_ip = coalesce(%s::inet, proxy_ip), "
            "sing_box_status = coalesce(%s, sing_box_status), last_healthcheck_status = coalesce(%s, last_healthcheck_status), "
            "last_healthcheck_at = now(), last_backup_path = coalesce(%s, last_backup_path), "
            "last_apply_status = case when %s then %s else last_apply_status end, "
            "last_apply_at = case when %s then now() else last_apply_at end, "
            "applied_config_version = coalesce(%s, applied_config_version), "
            "applied_vpn_config_id = coalesce(%s::uuid, applied_vpn_config_id), "
            "podkop_url_field = case when %s then 'podkop.main.proxy_string' else podkop_url_field end, "
            "mixed_proxy_port = case when %s then 2080 else mixed_proxy_port end, "
            "status = case when %s then 'podkop_running' else status end, "
            "podkop_status = case when %s then 'podkop_running' else podkop_status end, "
            "updated_at = now() where id = %s",
            (
                direct_ip,
                proxy_ip,
                payload.get("sing_box_status"),
                payload.get("health_status") or status_value,
                backup_path,
                apply_command,
                status_value,
                apply_command and final_command,
                config_version_value if real_apply_success else None,
                result_vpn_config_id if real_apply_success else None,
                real_apply_success,
                real_apply_success,
                health_success,
                health_success,
                router_id,
            ),
        )
    if apply_command and final_command and command.get("internet_channel_id"):
        policy_push_result = {
            **sanitized,
            "status": status_value,
            "command_id": str(command_id),
            "config_version": config_version_value,
        }
        execute(
            "update channel_automation_policies set last_push_result = %s::jsonb, updated_at = now() where internet_channel_id = %s",
            (json.dumps(sanitize_value(policy_push_result)), command.get("internet_channel_id")),
        )
    event = payload.get("event")
    if not event:
        if command["command_type"] == "run_healthcheck":
            event = "router_healthcheck_success" if status_value in FINAL_SUCCESS_STATUSES else "router_healthcheck_failed"
        elif command["command_type"] in {"initial_provision_podkop_profile", "apply_connection_url", "apply_connection_url_test_force_failure"}:
            if status_value in APPLY_SUCCESS_STATUSES:
                event = "router_initial_provision_success" if command["command_type"] == "initial_provision_podkop_profile" else "router_apply_success"
            elif status_value == "failed_rolled_back":
                event = "router_rollback_success"
            elif status_value == "rollback_failed":
                event = "router_rollback_failed"
            elif status_value in FINAL_FAILURE_STATUSES:
                event = "router_initial_provision_failed" if command["command_type"] == "initial_provision_podkop_profile" else "router_apply_failed"
            else:
                event = "router_apply_started"
        elif command["command_type"] == "podkop_audit":
            event = "router_podkop_audit_success" if status_value in FINAL_SUCCESS_STATUSES else "router_podkop_audit_failed"
        else:
            event = "router_command_result"
    audit_log(event, "router", str(router_id), {"command_id": str(command_id), "status": status_value, "backup_path": backup_path, "health_status": payload.get("health_status")})
    handle_automation_command_result(command, str(router_id), str(status_value), payload, command_status)
    manual_refresh_profile_id = (command.get("payload_json") or {}).get("manual_refresh_profile_id")
    if manual_refresh_profile_id:
        if status_value in APPLY_SUCCESS_STATUSES:
            audit_log("manual_profile_refresh_push_success", "router", str(router_id), {"profile_id": manual_refresh_profile_id, "command_id": str(command_id), "config_version": config_version_value, "backup_path": backup_path, "health_status": payload.get("health_status")})
        elif status_value in {"failed_rolled_back", "rollback_failed"}:
            audit_log("manual_profile_refresh_push_failed_rollback_done", "router", str(router_id), {"profile_id": manual_refresh_profile_id, "command_id": str(command_id), "config_version": config_version_value, "backup_path": backup_path, "health_status": payload.get("health_status"), "result_status": status_value})
    return {"status": "ok"}


@app.get("/api/stealthsurf/accounts")
def list_stealthsurf_accounts(_: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all(
        "select ssa.id, ssa.label, ssa.owner_type, ssa.owner_client_id, c.name owner_client_name, ssa.api_base_url, "
        "ssa.api_status, ssa.last_sync_at, ssa.renewal_responsible, ssa.payment_flow, ssa.notes, ssa.created_at, s.masked_value api_key_masked "
        "from stealthsurf_accounts ssa "
        "left join clients c on c.id = ssa.owner_client_id "
        "left join secrets s on s.id = ssa.api_key_secret_id "
        "order by ssa.created_at desc"
    )


@app.post("/api/stealthsurf/accounts")
def create_stealthsurf_account(request: Request, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    api_key = payload.get("api_key")
    if not api_key:
        raise HTTPException(status_code=400, detail="api_key_required")
    secret_row = create_secret("stealthsurf_api_key", api_key)
    row = execute_one(
        "insert into stealthsurf_accounts(label, title, owner_type, owner_client_id, api_base_url, api_key_secret_id, "
        "renewal_responsible, payment_flow, notes) values (%s, %s, %s, %s, %s, %s, %s, %s, %s) returning *",
        (
            payload.get("label") or "StealthSurf",
            payload.get("label") or "StealthSurf",
            payload.get("owner_type") or "my_account",
            payload.get("owner_client_id"),
            payload.get("api_base_url") or "https://api.stealthsurf.net",
            secret_row["id"],
            payload.get("renewal_responsible") or "me",
            payload.get("payment_flow") or "client_pays_me",
            payload.get("notes"),
        ),
    )
    audit_log("stealthsurf_account_created", "stealthsurf_account", str(row["id"]), {"label": row["label"]}, str(user["id"]), request.client.host if request.client else None)
    return {**row, "api_key_masked": secret_row["masked_value"]}


@app.get("/api/stealthsurf/accounts/{account_id}")
def get_stealthsurf_account(account_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    row = query_one("select * from stealthsurf_accounts where id = %s", (account_id,))
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    row.pop("api_key_secret_id", None)
    return row


@app.patch("/api/stealthsurf/accounts/{account_id}")
def patch_stealthsurf_account(account_id: str, payload: dict[str, Any] = Body(...), _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    fields = {"label", "owner_type", "owner_client_id", "api_base_url", "renewal_responsible", "payment_flow", "notes"}
    data = allowed_fields(payload, fields)
    if "label" in data:
        data["title"] = data["label"]
    row = update_row("stealthsurf_accounts", account_id, data)
    if payload.get("api_key"):
        secret_id = row.get("api_key_secret_id")
        if secret_id:
            update_secret(str(secret_id), payload["api_key"])
        else:
            secret_row = create_secret("stealthsurf_api_key", payload["api_key"])
            row = update_row("stealthsurf_accounts", account_id, {"api_key_secret_id": secret_row["id"]})
    return row


@app.delete("/api/stealthsurf/accounts/{account_id}")
def delete_stealthsurf_account(account_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return update_row("stealthsurf_accounts", account_id, {"api_status": "disabled"})


def stealthsurf_headers(account: dict[str, Any]) -> dict[str, str]:
    api_key = get_secret(str(account["api_key_secret_id"]))
    return {"Authorization": f"Bearer {api_key}"}


def get_stealthsurf_account_raw(account_id: str) -> dict[str, Any]:
    account = query_one("select * from stealthsurf_accounts where id = %s", (account_id,))
    if not account:
        raise HTTPException(status_code=404, detail="not_found")
    if not account.get("api_key_secret_id"):
        raise HTTPException(status_code=400, detail="api_key_missing")
    return account


@app.post("/api/stealthsurf/accounts/{account_id}/test")
def test_stealthsurf_account(request: Request, account_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    account = get_stealthsurf_account_raw(account_id)
    try:
        with httpx.Client(timeout=20) as client:
            resp = client.get(f"{account['api_base_url'].rstrip('/')}/locations", headers=stealthsurf_headers(account))
        ok = resp.status_code == 200
        data = resp.json().get("data", []) if ok else []
        execute("update stealthsurf_accounts set api_status = %s, updated_at = now() where id = %s", ("ok" if ok else "error", account_id))
        audit_log("stealthsurf_account_tested", "stealthsurf_account", account_id, {"status_code": resp.status_code, "locations_count": len(data)}, str(user["id"]), request.client.host if request.client else None)
        return {"status": "ok" if ok else "error", "status_code": resp.status_code, "locations_count": len(data)}
    except Exception as exc:
        execute("update stealthsurf_accounts set api_status = 'error', updated_at = now() where id = %s", (account_id,))
        return {"status": "error", "error": exc.__class__.__name__}


@app.post("/api/stealthsurf/accounts/{account_id}/sync")
def sync_stealthsurf_account(request: Request, account_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    account = get_stealthsurf_account_raw(account_id)
    base = account["api_base_url"].rstrip("/")
    with httpx.Client(timeout=30) as client:
        locations_resp = client.get(f"{base}/locations", headers=stealthsurf_headers(account))
        configs_resp = client.get(f"{base}/configs", headers=stealthsurf_headers(account))
    if locations_resp.status_code != 200 or configs_resp.status_code != 200:
        execute("update stealthsurf_accounts set api_status = 'error', updated_at = now() where id = %s", (account_id,))
        raise HTTPException(status_code=502, detail="stealthsurf_sync_failed")
    locations = locations_resp.json().get("data", [])
    configs = configs_resp.json().get("data", [])
    changed_configs = 0
    with get_conn() as conn:
        with conn.cursor() as cur:
            for location in locations:
                cur.execute(
                    "insert into stealthsurf_locations(stealthsurf_location_id, code, title, caption, ping_ip, is_active, raw_json, last_synced_at) "
                    "values (%s, %s, %s, %s, %s, %s, %s::jsonb, now()) "
                    "on conflict (stealthsurf_location_id) do update set code = excluded.code, title = excluded.title, "
                    "caption = excluded.caption, ping_ip = excluded.ping_ip, is_active = excluded.is_active, raw_json = excluded.raw_json, last_synced_at = now()",
                    (str(location.get("id")), location.get("code"), location.get("title"), location.get("caption"), location.get("ping_ip"), location.get("is_active"), json.dumps(location)),
                )
            for config in configs:
                connection_url = config.get("connection_url") or ""
                existing = None
                cur.execute(
                    "select id, connection_url_secret_id from vpn_configs where stealthsurf_account_id = %s and stealthsurf_config_id = %s",
                    (account_id, str(config.get("id"))),
                )
                existing = cur.fetchone()
                url_changed = False
                if existing and existing.get("connection_url_secret_id"):
                    old_url = get_secret(str(existing["connection_url_secret_id"]))
                    url_changed = old_url != connection_url
                    if url_changed:
                        changed_configs += 1
                    secret_row = update_secret(str(existing["connection_url_secret_id"]), connection_url)
                    secret_id = existing["connection_url_secret_id"]
                else:
                    secret_row = create_secret("vpn_connection_url", connection_url)
                    secret_id = secret_row["id"]
                expires_at = datetime.fromtimestamp(config["expires_at"], UTC) if config.get("expires_at") else None
                cur.execute(
                    "insert into vpn_configs(stealthsurf_account_id, stealthsurf_config_id, external_config_id, source_type, title, protocol, "
                    "location_id, server_id, expires_at, is_online, auto_renewal, connection_url_secret_id, connection_url_masked, status, last_synced_at) "
                    "values (%s, %s, %s, 'stealthsurf_api', %s, %s, %s, %s, %s, %s, %s, %s, %s, 'free', now()) "
                    "on conflict (stealthsurf_account_id, stealthsurf_config_id) do update set title = excluded.title, protocol = excluded.protocol, "
                    "location_id = excluded.location_id, server_id = excluded.server_id, expires_at = excluded.expires_at, is_online = excluded.is_online, "
                    "auto_renewal = excluded.auto_renewal, connection_url_secret_id = excluded.connection_url_secret_id, "
                    "connection_url_masked = excluded.connection_url_masked, "
                    "config_version = case when %s then vpn_configs.config_version + 1 else vpn_configs.config_version end, "
                    "synced_external_change = case when %s then true else vpn_configs.synced_external_change end, "
                    "last_external_change_at = case when %s then now() else vpn_configs.last_external_change_at end, "
                    "last_synced_at = now(), updated_at = now()",
                    (
                        account_id,
                        str(config.get("id")),
                        str(config.get("id")),
                        config.get("title") or f"StealthSurf {config.get('id')}",
                        config.get("protocol"),
                        str(config.get("location_id")) if config.get("location_id") is not None else None,
                        str(config.get("server_id")) if config.get("server_id") is not None else None,
                        expires_at,
                        config.get("is_online"),
                        config.get("auto_renewal"),
                        secret_id,
                        secret_row["masked_value"],
                        url_changed,
                        url_changed,
                        url_changed,
                    ),
                )
            cur.execute("update stealthsurf_accounts set api_status = 'ok', last_sync_at = now(), updated_at = now() where id = %s", (account_id,))
        conn.commit()
    audit_log("stealthsurf_safe_sync_before_apply", "stealthsurf_account", account_id, {"locations_count": len(locations), "configs_count": len(configs), "changed_configs": changed_configs}, str(user["id"]), request.client.host if request.client else None)
    return {"status": "ok", "locations_count": len(locations), "configs_count": len(configs), "changed_configs": changed_configs, "mode": "safe_get_only"}


def extract_provider_config(data: Any, provider_config_id: str) -> dict[str, Any] | None:
    if isinstance(data, dict):
        if str(data.get("id") or data.get("config_id") or "") == provider_config_id or data.get("connection_url"):
            return data
        for key in ("data", "config", "profile", "result"):
            nested = extract_provider_config(data.get(key), provider_config_id)
            if nested:
                return nested
        for key in ("items", "configs", "profiles"):
            nested = extract_provider_config(data.get(key), provider_config_id)
            if nested:
                return nested
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and str(item.get("id") or item.get("config_id") or "") == provider_config_id:
                return item
    return None


def safe_provider_metadata(config: dict[str, Any], status_code: int) -> dict[str, Any]:
    return sanitize_value(
        {
            "provider_status_code": status_code,
            "provider_config_id": str(config.get("id") or config.get("config_id") or ""),
            "location_id": config.get("location_id"),
            "server_id": config.get("server_id"),
            "protocol": config.get("protocol"),
            "expires_at": config.get("expires_at"),
            "is_online": config.get("is_online"),
        }
    )


def provider_refresh_profile(profile: dict[str, Any]) -> tuple[dict[str, Any], int]:
    provider_config_id = str(profile.get("stealthsurf_config_id") or profile.get("external_config_id") or "")
    if not provider_config_id:
        raise HTTPException(status_code=400, detail="provider_profile_id_missing")
    account = get_stealthsurf_account_raw(str(profile["stealthsurf_account_id"]))
    base = account["api_base_url"].rstrip("/")
    payload: dict[str, Any] = {}
    location_id = int_or_none(profile.get("location_id"))
    server_id = int_or_none(profile.get("server_id"))
    if location_id is not None:
        payload["location_id"] = location_id
    if server_id is not None:
        payload["server_id"] = server_id
    if profile.get("protocol"):
        payload["protocol"] = profile.get("protocol")
    if not payload:
        raise HTTPException(status_code=400, detail="provider_refresh_payload_empty")
    with httpx.Client(timeout=30) as client:
        response = client.patch(f"{base}/configs/{provider_config_id}/settings", headers=stealthsurf_headers(account), json=payload)
        if response.status_code == 429:
            raise HTTPException(status_code=429, detail="provider_rate_limited")
        if response.status_code < 200 or response.status_code >= 300:
            raise HTTPException(status_code=502, detail="provider_refresh_failed")
        try:
            data = response.json()
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=502, detail="provider_refresh_invalid_json") from exc
        refreshed = extract_provider_config(data, provider_config_id)
        if not refreshed or not refreshed.get("connection_url"):
            configs_response = client.get(f"{base}/configs", headers=stealthsurf_headers(account))
            if configs_response.status_code == 429:
                raise HTTPException(status_code=429, detail="provider_rate_limited")
            if configs_response.status_code != 200:
                raise HTTPException(status_code=502, detail="provider_refresh_followup_failed")
            refreshed = extract_provider_config(configs_response.json().get("data", configs_response.json()), provider_config_id)
        if not refreshed or not refreshed.get("connection_url"):
            raise HTTPException(status_code=502, detail="provider_refresh_missing_connection_url")
        return refreshed, response.status_code


def get_access_profile_refresh_context(profile_id: str) -> dict[str, Any]:
    row = query_one(
        "select vc.*, ssa.label provider_label, ssa.api_base_url, (ssa.api_key_secret_id is not null) provider_key_present "
        "from vpn_configs vc left join stealthsurf_accounts ssa on ssa.id = vc.stealthsurf_account_id where vc.id = %s",
        (profile_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="access_profile_not_found")
    return row


def store_refreshed_access_profile(profile: dict[str, Any], refreshed: dict[str, Any], provider_status_code: int) -> dict[str, Any]:
    new_url = refreshed.get("connection_url") or ""
    if not is_allowed_vpn_url(new_url):
        raise HTTPException(status_code=502, detail="provider_refresh_url_scheme_not_allowed")
    secret_row = update_secret(str(profile["connection_url_secret_id"]), new_url) if profile.get("connection_url_secret_id") else create_secret("vpn_connection_url", new_url)
    old_version = int(profile.get("config_version") or 1)
    new_version = old_version + 1
    expires_at = datetime.fromtimestamp(refreshed["expires_at"], UTC) if refreshed.get("expires_at") else profile.get("expires_at")
    metadata = safe_provider_metadata(refreshed, provider_status_code)
    updated = execute_one(
        "update vpn_configs set connection_url_secret_id = %s, connection_url_masked = %s, "
        "protocol = coalesce(%s, protocol), location_id = coalesce(%s, location_id), server_id = coalesce(%s, server_id), "
        "expires_at = %s, is_online = coalesce(%s, is_online), config_version = %s, synced_external_change = false, "
        "last_external_change_at = now(), last_refreshed_at = now(), provider_refresh_status = 'success', "
        "provider_refresh_metadata = %s::jsonb, last_synced_at = now(), updated_at = now() where id = %s returning *",
        (
            secret_row["id"],
            secret_row["masked_value"],
            refreshed.get("protocol"),
            str(refreshed.get("location_id")) if refreshed.get("location_id") is not None else None,
            str(refreshed.get("server_id")) if refreshed.get("server_id") is not None else None,
            expires_at,
            refreshed.get("is_online"),
            new_version,
            json.dumps(metadata),
            profile["id"],
        ),
    )
    if not updated:
        raise HTTPException(status_code=500, detail="access_profile_update_failed")
    return updated


def assigned_channels_for_profile(profile_id: str) -> list[dict[str, Any]]:
    return query_all(
        "select ic.*, c.name client_name, s.name site_name, "
        "(select count(*) from router_channel_bindings rcb where rcb.internet_channel_id = ic.id and rcb.status = 'active') routers_count "
        "from internet_channels ic "
        "left join clients c on c.id = ic.client_id "
        "left join sites s on s.id = ic.site_id "
        "where ic.assigned_vpn_config_id = %s or ic.id = (select assigned_internet_channel_id from vpn_configs where id = %s) "
        "order by ic.created_at desc",
        (profile_id, profile_id),
    )


def router_bound_to_profile(router_id: str, profile_id: str) -> bool:
    row = query_one(
        "select 1 from routers r "
        "join router_channel_bindings rcb on rcb.router_id = r.id and rcb.is_primary = true and rcb.status = 'active' "
        "join internet_channels ic on ic.id = rcb.internet_channel_id "
        "where r.id = %s and ic.assigned_vpn_config_id = %s",
        (router_id, profile_id),
    )
    return bool(row)


@app.post("/api/access-profiles/{profile_id}/manual-refresh")
def manual_refresh_access_profile(request: Request, profile_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    if not payload.get("confirm"):
        raise HTTPException(status_code=400, detail="confirmation_required")
    mode = payload.get("mode") or "refresh_only"
    if mode not in {"refresh_only", "refresh_and_push"}:
        raise HTTPException(status_code=400, detail="mode_not_allowed")
    profile = get_access_profile_refresh_context(profile_id)
    if not profile.get("stealthsurf_account_id"):
        raise HTTPException(status_code=400, detail="provider_account_missing")
    if not profile.get("provider_key_present"):
        raise HTTPException(status_code=400, detail="provider_api_key_missing")
    channels = assigned_channels_for_profile(profile_id)
    if not channels:
        raise HTTPException(status_code=400, detail="access_profile_not_assigned")
    push_to_device_id = payload.get("push_to_device_id") or None
    if mode == "refresh_and_push":
        if not push_to_device_id:
            raise HTTPException(status_code=400, detail="push_to_device_required")
        if not router_bound_to_profile(str(push_to_device_id), profile_id):
            raise HTTPException(status_code=400, detail="device_not_bound_to_profile_channel")
        readiness = router_profile_apply_readiness(str(push_to_device_id))
        if not readiness["enabled"]:
            raise HTTPException(status_code=400, detail={"reasons": readiness["reasons"], "readiness": readiness})
        audit_log("manual_profile_refresh_and_push_requested", "vpn_config", profile_id, {"mode": mode, "router_id": str(push_to_device_id), "old_config_version": profile.get("config_version"), "masked_url": profile.get("connection_url_masked")}, str(user["id"]), request.client.host if request.client else None)
    else:
        audit_log("manual_profile_refresh_requested", "vpn_config", profile_id, {"mode": mode, "old_config_version": profile.get("config_version"), "masked_url": profile.get("connection_url_masked")}, str(user["id"]), request.client.host if request.client else None)
    audit_log("manual_profile_refresh_provider_call_started", "vpn_config", profile_id, {"provider_config_id": profile.get("stealthsurf_config_id") or profile.get("external_config_id")}, str(user["id"]), request.client.host if request.client else None)
    try:
        refreshed, provider_status_code = provider_refresh_profile(profile)
        old_version = int(profile.get("config_version") or 1)
        updated = store_refreshed_access_profile(profile, refreshed, provider_status_code)
        audit_log("manual_profile_refresh_success", "vpn_config", profile_id, {"old_config_version": old_version, "new_config_version": updated.get("config_version"), "masked_url": updated.get("connection_url_masked"), "provider_status_code": provider_status_code}, str(user["id"]), request.client.host if request.client else None)
    except HTTPException as exc:
        execute("update vpn_configs set provider_refresh_status = %s, provider_refresh_metadata = %s::jsonb, updated_at = now() where id = %s", (str(exc.detail), json.dumps({"error": str(exc.detail)}), profile_id))
        audit_log("manual_profile_refresh_failed", "vpn_config", profile_id, {"reason": str(exc.detail), "old_config_version": profile.get("config_version"), "masked_url": profile.get("connection_url_masked")}, str(user["id"]), request.client.host if request.client else None)
        raise
    command = None
    if mode == "refresh_and_push" and push_to_device_id:
        audit_log("manual_profile_refresh_push_started", "router", str(push_to_device_id), {"profile_id": profile_id, "config_version": updated.get("config_version"), "masked_url": updated.get("connection_url_masked")}, str(user["id"]), request.client.host if request.client else None)
        command = queue_router_profile_apply(str(push_to_device_id), "manual_profile_refresh")
        payload_json = command.get("payload_json") if isinstance(command.get("payload_json"), dict) else {}
        command["payload_json"] = {**payload_json, "manual_refresh_profile_id": str(profile_id)}
        execute("update commands set payload_json = %s::jsonb, updated_at = now() where id = %s", (json.dumps(command["payload_json"]), command["id"]))
    return {
        "status": "ok",
        "mode": mode,
        "profile_id": profile_id,
        "old_config_version": int(profile.get("config_version") or 1),
        "new_config_version": updated.get("config_version"),
        "connection_url_masked": updated.get("connection_url_masked"),
        "assigned_channels_count": len(channels),
        "push_command": sanitize_value(command) if command else None,
    }


@app.get("/api/stealthsurf/accounts/{account_id}/configs")
def list_account_configs(account_id: str, _: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all("select * from vpn_configs where stealthsurf_account_id = %s order by created_at desc", (account_id,))


@app.get("/api/stealthsurf/locations")
def list_stealthsurf_locations(_: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all("select * from stealthsurf_locations order by title nulls last, code nulls last")


@app.get("/api/vpn-configs")
def list_vpn_configs(_: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all(
        "select vc.*, ic.code assigned_channel_code, ssa.label stealthsurf_account_label "
        "from vpn_configs vc "
        "left join internet_channels ic on ic.id = vc.assigned_internet_channel_id and coalesce(ic.status, 'active') <> 'disabled' "
        "left join stealthsurf_accounts ssa on ssa.id = vc.stealthsurf_account_id "
        "order by vc.created_at desc"
    )


@app.get("/api/notifications/telegram/status")
def get_telegram_notification_status(_: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    status_data = telegram_status()
    recent = query_all("select event_type, entity_type, entity_id, status, sent_at, error_message, created_at from notification_events where channel = 'telegram' order by created_at desc limit 10")
    return {**status_data, "recent_events": recent}


@app.post("/api/notifications/telegram/test")
def test_telegram_notification(request: Request, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    result = send_telegram_message("EdgeLink Manager\n\nТестовое уведомление: Telegram настроен.")
    audit_log("telegram_test_notification_sent", "notification", "telegram", {"status": result["status"]}, str(user["id"]), request.client.host if request.client else None)
    return {"status": "sent", **telegram_status()}


@app.post("/api/notifications/telegram/check-expirations")
def check_telegram_expiration_notifications(request: Request, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    if not telegram_status()["configured"]:
        raise HTTPException(status_code=400, detail="telegram_not_configured")
    rows = query_all(
        "select vc.id, vc.title, vc.stealthsurf_config_id, vc.expires_at, ssa.label provider_label, ic.code channel_code, c.name client_name, "
        "coalesce(string_agg(distinct coalesce(r.name, r.hostname), ', '), '') router_names "
        "from vpn_configs vc "
        "left join stealthsurf_accounts ssa on ssa.id = vc.stealthsurf_account_id "
        "left join internet_channels ic on ic.id = coalesce(vc.assigned_internet_channel_id, (select id from internet_channels where assigned_vpn_config_id = vc.id limit 1)) "
        "left join clients c on c.id = ic.client_id "
        "left join router_channel_bindings rcb on rcb.internet_channel_id = ic.id and rcb.status = 'active' "
        "left join routers r on r.id = rcb.router_id "
        "where vc.expires_at is not null and vc.expires_at <= now() + interval '3 days' and coalesce(vc.status, 'free') <> 'disabled' "
        "group by vc.id, ssa.label, ic.code, c.name order by vc.expires_at asc"
    )
    sent: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for row in rows:
        expires_at = row.get("expires_at")
        if not expires_at:
            continue
        days_left = int((expires_at.date() - now_utc().date()).days)
        if days_left not in {3, 2, 1, 0} and days_left >= 0:
            continue
        notification_key = f"telegram:vpn_config_expiry:{row['id']}:{expires_at.date().isoformat()}:{days_left}"
        existing = query_one("select id, status from notification_events where notification_key = %s", (notification_key,))
        if existing:
            skipped.append({"profile_id": str(row["id"]), "reason": "already_recorded", "days_left": days_left})
            continue
        text = format_expiry_notification(row, days_left)
        event = execute_one(
            "insert into notification_events(event_type, entity_type, entity_id, notification_key, channel, status, payload_json) "
            "values ('vpn_config_expiry', 'vpn_config', %s, %s, 'telegram', 'queued', %s::jsonb) returning *",
            (str(row["id"]), notification_key, json.dumps(sanitize_value({"days_left": days_left, "expires_at": expires_at.isoformat(), "profile_title": row.get("title")}))),
        )
        try:
            send_telegram_message(text)
            execute("update notification_events set status = 'sent', sent_at = now(), updated_at = now() where id = %s", (event["id"],))
            sent.append({"profile_id": str(row["id"]), "days_left": days_left})
        except HTTPException as exc:
            execute("update notification_events set status = 'failed', error_message = %s, updated_at = now() where id = %s", (str(exc.detail), event["id"]))
            raise
    audit_log("telegram_expiration_notifications_checked", "notification", "telegram", {"sent": len(sent), "skipped": len(skipped)}, str(user["id"]), request.client.host if request.client else None)
    return {"status": "ok", "sent": sent, "skipped": skipped}


@app.post("/api/vpn-configs/manual")
def create_manual_vpn_config(payload: dict[str, Any] = Body(...), _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    raw_url = payload.get("connection_url")
    if not raw_url:
        raise HTTPException(status_code=400, detail="connection_url_required")
    secret_row = create_secret("vpn_connection_url", raw_url)
    row = execute_one(
        "insert into vpn_configs(source_type, title, protocol, connection_url_secret_id, connection_url_masked, status) "
        "values ('manual_link', %s, %s, %s, %s, 'free') returning *",
        (payload.get("title") or "Manual VPN config", payload.get("protocol"), secret_row["id"], secret_row["masked_value"]),
    )
    return row or {"status": "created"}


@app.get("/api/vpn-configs/{config_id}")
def get_vpn_config(config_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    row = query_one("select * from vpn_configs where id = %s", (config_id,))
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    return row


@app.patch("/api/vpn-configs/{config_id}")
def patch_vpn_config(config_id: str, payload: dict[str, Any] = Body(...), _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    data = allowed_fields(payload, VPN_CONFIG_FIELDS)
    row = update_row("vpn_configs", config_id, data)
    if payload.get("connection_url"):
        secret_id = row.get("connection_url_secret_id")
        if secret_id:
            secret_row = update_secret(str(secret_id), payload["connection_url"])
        else:
            secret_row = create_secret("vpn_connection_url", payload["connection_url"])
        row = update_row("vpn_configs", config_id, {"connection_url_secret_id": secret_row["id"], "connection_url_masked": secret_row["masked_value"]})
    return row


@app.post("/api/vpn-configs/{config_id}/assign-channel")
def assign_vpn_config(request: Request, config_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    channel_id = payload.get("internet_channel_id")
    if not channel_id:
        raise HTTPException(status_code=400, detail="internet_channel_id_required")
    return assign_channel_config(request, channel_id, {"vpn_config_id": config_id}, user)


@app.post("/api/vpn-configs/{config_id}/unassign-channel")
def unassign_vpn_config(config_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, str]:
    row = query_one("select assigned_internet_channel_id from vpn_configs where id = %s", (config_id,))
    if not row:
        raise HTTPException(status_code=404, detail="not_found")
    if row.get("assigned_internet_channel_id"):
        unassign_channel_config(str(row["assigned_internet_channel_id"]), _)
    return {"status": "ok"}


@app.delete("/api/vpn-configs/{config_id}")
def delete_vpn_config(config_id: str, _: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("update internet_channels set assigned_vpn_config_id = null, updated_at = now() where assigned_vpn_config_id = %s", (config_id,))
            cur.execute(
                "update vpn_configs set assigned_internet_channel_id = null, status = 'disabled', updated_at = now() where id = %s returning *",
                (config_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="not_found")
        conn.commit()
    return row


@app.post("/api/vpn-configs/{config_id}/reveal")
def reveal_vpn_config(request: Request, config_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, str]:
    row = query_one("select connection_url_secret_id, connection_url_masked from vpn_configs where id = %s", (config_id,))
    if not row or not row.get("connection_url_secret_id"):
        raise HTTPException(status_code=404, detail="secret_not_found")
    audit_log("secret_reveal_blocked", "vpn_config", config_id, {"masked": row.get("connection_url_masked"), "reason": "phase3d_no_raw_url_output"}, str(user["id"]), request.client.host if request.client else None)
    raise HTTPException(status_code=403, detail="raw_url_reveal_disabled_phase3d")


@app.get("/api/backups")
def list_backups(_: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all("select * from backups order by created_at desc limit 100")


@app.get("/api/backups/settings")
def get_backup_settings(_: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return backup_settings_response()


@app.patch("/api/backups/settings")
def patch_backup_settings(payload: dict[str, Any] = Body(...), _: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return update_backup_settings(payload)


def command_exists(command: str) -> bool:
    return subprocess.run(["sh", "-lc", f"command -v {command} >/dev/null 2>&1"], check=False).returncode == 0


def parse_rclone_about(raw: str | None) -> dict[str, str | None]:
    result = {"total": None, "used": None, "free": None, "trashed": None, "other": None}
    if not raw:
        return result
    for line in raw.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        normalized = key.strip().lower()
        if normalized in result:
            result[normalized] = value.strip()
    return result


def configured_backup_repository() -> str:
    repository = (settings.backup_restic_repository or "").strip()
    if repository:
        return repository
    remote = (settings.backup_rclone_remote or "").strip()
    if not remote:
        return ""
    if not remote.endswith(":"):
        remote = f"{remote}:"
    path = (settings.backup_restic_path or "control-panel-backups").strip().strip("/") or "control-panel-backups"
    return f"rclone:{remote}{path}"


def configured_backup_remote(repository: str) -> str:
    remote = (settings.backup_rclone_remote or "").strip()
    if remote:
        return remote if remote.endswith(":") else f"{remote}:"
    if repository.startswith("rclone:"):
        tail = repository.removeprefix("rclone:")
        if ":" in tail:
            return f"{tail.split(':', 1)[0]}:"
    return ""


def rclone_repository_path(repository: str) -> str | None:
    if not repository.startswith("rclone:"):
        return None
    tail = repository.removeprefix("rclone:")
    if ":" not in tail:
        return None
    remote_name, path = tail.split(":", 1)
    if not remote_name or not path:
        return None
    return f"{remote_name}:{path.strip('/')}"


def backup_probe_command(args: list[str], timeout_seconds: int, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout_seconds, env=env)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, "", f"{args[0]} timed out")
    except OSError as exc:
        return subprocess.CompletedProcess(args, 127, "", f"{args[0]} failed: {exc.__class__.__name__}")


def backup_settings_response() -> dict[str, Any]:
    return {
        "display_name": get_setting("backup.display_name") or "EdgeLink Manager backup",
        "schedule_enabled": get_bool_setting("backup.schedule_enabled", True),
        "daily_time_utc": get_setting("backup.daily_time_utc") or "03:20",
        "retention_keep_daily": get_int_setting("backup.retention_keep_daily", 7),
        "retention_keep_weekly": get_int_setting("backup.retention_keep_weekly", 4),
        "retention_keep_monthly": get_int_setting("backup.retention_keep_monthly", 3),
        "storage_mode": "restic+rclone",
        "timer_source": "systemd_host_timer",
        "backup_script": "scripts/backup-now.sh",
        "restore_test_script": "scripts/backup-restore-test.sh",
        "restore_script": "scripts/restore-server.sh",
    }


def update_backup_settings(payload: dict[str, Any]) -> dict[str, Any]:
    fields = {
        "display_name": "backup.display_name",
        "schedule_enabled": "backup.schedule_enabled",
        "daily_time_utc": "backup.daily_time_utc",
        "retention_keep_daily": "backup.retention_keep_daily",
        "retention_keep_weekly": "backup.retention_keep_weekly",
        "retention_keep_monthly": "backup.retention_keep_monthly",
    }
    for field, key in fields.items():
        if field not in payload:
            continue
        value = payload[field]
        if field.startswith("retention_keep"):
            value = max(1, min(365, int_or_none(value) or 1))
        if field == "schedule_enabled":
            value = "true" if bool(value) else "false"
        if field == "daily_time_utc":
            value = str(value or "03:20")[:5]
            if not re.match(r"^\d{2}:\d{2}$", value):
                raise HTTPException(status_code=400, detail="invalid_daily_time_utc")
        set_setting(key, str(value))
    return backup_settings_response()


def restic_env() -> dict[str, str]:
    if not settings.restic_password:
        raise HTTPException(status_code=400, detail="restic_password_missing")
    return {**os.environ, "RESTIC_PASSWORD": settings.restic_password}


def run_checked(args: list[str], timeout_seconds: int, env: dict[str, str] | None = None, stdout_path: Path | None = None) -> subprocess.CompletedProcess[str]:
    try:
        if stdout_path:
            with stdout_path.open("w", encoding="utf-8") as handle:
                return subprocess.run(args, stdout=handle, stderr=subprocess.PIPE, text=True, timeout=timeout_seconds, env=env, check=False)
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout_seconds, env=env, check=False)
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(status_code=500, detail=f"command_timeout:{args[0]}") from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"command_failed:{args[0]}") from exc


def database_url_for_db(database_name: str) -> str:
    parsed = urlsplit(settings.database_url)
    return urlunsplit((parsed.scheme, parsed.netloc, f"/{database_name}", parsed.query, parsed.fragment))


def admin_database_url() -> str:
    return database_url_for_db("postgres")


def copy_if_exists(source: Path, destination: Path) -> None:
    if not source.exists():
        return
    if source.is_dir():
        shutil.copytree(source, destination, dirs_exist_ok=True)
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def write_json_status(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sanitize_value(payload), ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(path, 0o600)


def parse_restic_snapshot_id(output: str) -> str:
    match = re.search(r"snapshot\s+([0-9a-f]+)\s+saved", output or "")
    return match.group(1) if match else ""


def ensure_restic_repository(repository: str, env: dict[str, str]) -> None:
    unlock = run_checked(["restic", "-r", repository, "unlock"], 120, env=env)
    if unlock.returncode not in {0, 1}:
        raise HTTPException(status_code=500, detail="restic_unlock_failed")
    snapshots = run_checked(["restic", "-r", repository, "snapshots"], 180, env=env)
    if snapshots.returncode == 0:
        return
    init = run_checked(["restic", "-r", repository, "init"], 180, env=env)
    if init.returncode != 0:
        raise HTTPException(status_code=500, detail="restic_init_failed")


def directory_size(path: Path) -> int:
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_panel_backup(name: str | None = None) -> dict[str, Any]:
    repository = configured_backup_repository()
    if not repository:
        raise HTTPException(status_code=400, detail="backup_repository_missing")
    if not command_exists("pg_dump"):
        raise HTTPException(status_code=500, detail="pg_dump_missing")
    env = restic_env()
    stamp = now_utc().strftime("%Y%m%dT%H%M%SZ")
    backup_name = (name or backup_settings_response()["display_name"] or "EdgeLink Manager backup").strip()[:120]
    workdir = Path("/app/runtime/panel-backups/work") / stamp
    postgres_dump = workdir / "postgres.sql"
    backup_id = ""
    try:
        workdir.mkdir(parents=True, exist_ok=False)
        os.chmod(workdir, 0o700)
        row = execute_one(
            "insert into backups(backup_type, destination, remote_path, status, file_name, started_at, created_at) "
            "values ('full', %s, %s, 'running', %s, now(), now()) returning id",
            (repository, repository, backup_name),
        )
        backup_id = str((row or {}).get("id") or "")
        dump = run_checked(["pg_dump", "--dbname", settings.database_url, "--file", str(postgres_dump)], 300)
        if dump.returncode != 0:
            raise HTTPException(status_code=500, detail="pg_dump_failed")
        project_dir = workdir / "project"
        copy_if_exists(Path("/app/project/.env"), project_dir / ".env")
        copy_if_exists(Path("/app/project/deploy"), project_dir / "deploy")
        copy_if_exists(Path("/app/project/docs"), project_dir / "docs")
        copy_if_exists(Path("/app/project/scripts"), project_dir / "scripts")
        copy_if_exists(Path("/app/migrations"), project_dir / "migrations")
        copy_if_exists(Path("/run/app-secrets/app_master_key"), workdir / "secrets" / "app_master_key")
        (workdir / "metadata.txt").write_text(
            f"timestamp={stamp}\napp_version={settings.app_version}\nbackup_name={backup_name}\ninstall_base_url={settings.install_base_url.rstrip('/')}\n",
            encoding="utf-8",
        )
        (workdir / "checksums.txt").write_text(f"{sha256_file(postgres_dump)}  postgres.sql\n", encoding="utf-8")
        ensure_restic_repository(repository, env)
        backup = run_checked(["restic", "-r", repository, "backup", str(workdir), "--tag", "edgelink", "--tag", "panel"], 600, env=env)
        if backup.returncode != 0:
            raise HTTPException(status_code=500, detail="restic_backup_failed")
        snapshot_id = parse_restic_snapshot_id((backup.stdout or "") + "\n" + (backup.stderr or ""))
        checksum = sha256_file(postgres_dump)
        size = directory_size(workdir)
        execute(
            "update backups set status = 'success', checksum = %s, size_bytes = %s, finished_at = now(), file_name = %s where id = %s",
            (checksum, size, snapshot_id or backup_name, backup_id),
        )
        return {"status": "success", "backup_id": backup_id, "snapshot_id": snapshot_id, "name": backup_name, "size_bytes": size}
    except HTTPException as exc:
        if backup_id:
            execute("update backups set status = 'failed', error_message = %s, finished_at = now() where id = %s", (str(exc.detail), backup_id))
        raise
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def run_panel_restore_test() -> dict[str, Any]:
    repository = configured_backup_repository()
    if not repository:
        raise HTTPException(status_code=400, detail="backup_repository_missing")
    if not command_exists("psql"):
        raise HTTPException(status_code=500, detail="psql_missing")
    env = restic_env()
    stamp = now_utc().strftime("%Y%m%dT%H%M%SZ")
    restore_dir = Path("/app/runtime/backup-restore-tests") / stamp
    temp_db = f"restore_test_{stamp.lower()}"
    status_path = Path("/app/runtime/backup-restore-test-status.json")
    payload: dict[str, Any] = {"status": "failed", "reason": "unknown", "checked_at": now_utc().isoformat(), "restore_dir": str(restore_dir)}
    temp_created = False
    try:
        ensure_restic_repository(repository, env)
        restore_dir.mkdir(parents=True, exist_ok=False)
        os.chmod(restore_dir, 0o700)
        restore = run_checked(["restic", "-r", repository, "restore", "latest", "--target", str(restore_dir)], 600, env=env)
        if restore.returncode != 0:
            raise HTTPException(status_code=500, detail="restic_restore_failed")
        postgres_dump = next(restore_dir.rglob("postgres.sql"), None)
        env_file = next(restore_dir.rglob("project/.env"), None)
        master_key = next(restore_dir.rglob("secrets/app_master_key"), None)
        compose_file = next(restore_dir.rglob("project/deploy/docker-compose.yml"), None)
        metadata = next(restore_dir.rglob("metadata.txt"), None)
        checks = {
            "postgres_dump": bool(postgres_dump),
            "env_file": bool(env_file),
            "app_master_key": bool(master_key),
            "compose_file": bool(compose_file),
            "metadata": bool(metadata),
            "temp_db_restore": False,
        }
        if not all(value for key, value in checks.items() if key != "temp_db_restore"):
            payload.update({"status": "file_level_failed", "reason": "required_file_missing", "checks": checks})
            write_json_status(status_path, payload)
            return payload
        with psycopg.connect(admin_database_url(), autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute(sql.SQL("create database {}").format(sql.Identifier(temp_db)))
                temp_created = True
        psql = run_checked(["psql", "--dbname", database_url_for_db(temp_db), "--file", str(postgres_dump)], 300)
        if psql.returncode != 0:
            raise HTTPException(status_code=500, detail="temp_db_restore_failed")
        with psycopg.connect(database_url_for_db(temp_db)) as conn:
            with conn.cursor() as cur:
                cur.execute("select count(*) clients from clients")
                clients_count = cur.fetchone()[0]
                cur.execute("select count(*) users from users")
                users_count = cur.fetchone()[0]
        checks["temp_db_restore"] = True
        payload.update({"status": "success", "reason": "restore_test_completed", "checks": checks, "counts": {"clients": clients_count, "users": users_count}})
        write_json_status(status_path, payload)
        return payload
    except HTTPException as exc:
        payload.update({"status": "failed", "reason": str(exc.detail)})
        write_json_status(status_path, payload)
        raise
    finally:
        if temp_created:
            try:
                with psycopg.connect(admin_database_url(), autocommit=True) as conn:
                    with conn.cursor() as cur:
                        cur.execute(sql.SQL("drop database if exists {}").format(sql.Identifier(temp_db)))
            except Exception:
                pass


@app.get("/api/backups/status")
def backup_status(_: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    rclone_installed = command_exists("rclone")
    restic_installed = command_exists("restic")
    repository = configured_backup_repository()
    backup_remote = configured_backup_remote(repository)
    repository_path = rclone_repository_path(repository)
    remote_required = repository.startswith("rclone:")
    listremotes = backup_probe_command(["rclone", "listremotes"], 10) if rclone_installed else None
    remotes = listremotes.stdout.splitlines() if listremotes and listremotes.returncode == 0 else []
    backup_remote_configured = (not remote_required and bool(repository)) or (bool(backup_remote) and backup_remote in remotes)
    about = None
    quota = parse_rclone_about(None)
    restic_repository_initialized = False
    restic_error = None
    restic_broken_repository = False
    last_snapshot = None
    if backup_remote_configured:
        proc = backup_probe_command(["rclone", "about", backup_remote], 20)
        about = proc.stdout if proc.returncode == 0 else proc.stderr
        quota = parse_rclone_about(about)
        if repository_path:
            config_check = backup_probe_command(["rclone", "lsf", f"{repository_path}/config"], 20)
            dir_check = backup_probe_command(["rclone", "lsf", repository_path], 20)
            restic_broken_repository = dir_check.returncode == 0 and config_check.returncode != 0
    remote_ready = (not remote_required) or backup_remote_configured
    if restic_installed and repository and remote_ready and settings.restic_password:
        env = {**os.environ, "RESTIC_PASSWORD": settings.restic_password}
        proc = backup_probe_command(["restic", "-r", repository, "snapshots", "--json"], 120, env=env)
        restic_repository_initialized = proc.returncode == 0
        if proc.returncode == 0:
            try:
                snapshots = json.loads(proc.stdout or "[]")
                if snapshots:
                    last_snapshot = snapshots[-1]
            except json.JSONDecodeError:
                restic_repository_initialized = False
                restic_error = "restic snapshots json parse failed"
        else:
            restic_error = (proc.stderr or proc.stdout).strip().splitlines()[-1] if (proc.stderr or proc.stdout).strip() else "restic_snapshots_failed"
    last_backup = query_one("select * from backups order by created_at desc limit 1")
    timer_status = read_backup_timer_status()
    restore_test = read_restore_test_status()
    prerequisites_ready = restic_installed and bool(repository) and remote_ready and bool(settings.restic_password) and (not remote_required or rclone_installed)
    if not prerequisites_ready:
        status_value = "backup_destination_not_configured"
    elif restic_broken_repository and not restic_repository_initialized:
        status_value = "broken_repository"
    elif not restic_repository_initialized:
        status_value = "backup_repository_not_initialized"
    elif last_backup and last_backup.get("status") == "failed":
        status_value = "last_backup_failed"
    else:
        status_value = "ready"
    return {
        "rclone_installed": rclone_installed,
        "restic_installed": restic_installed,
        "backup_remote": backup_remote,
        "backup_remote_configured": backup_remote_configured,
        "gdrive_remote_configured": backup_remote_configured,
        "restic_password_present": bool(settings.restic_password),
        "restic_repository_initialized": restic_repository_initialized,
        "restic_broken_repository": restic_broken_repository,
        "restic_error": restic_error,
        "repository": repository,
        "quota": quota,
        "quota_total": quota.get("total"),
        "quota_free": quota.get("free"),
        "remote_about": about,
        "last_snapshot": last_snapshot,
        "last_snapshot_id": last_snapshot.get("short_id") if last_snapshot else None,
        "last_snapshot_time": last_snapshot.get("time") if last_snapshot else None,
        "last_backup": last_backup,
        "timer": timer_status,
        "restore_test": restore_test,
        "restore_test_status": restore_test.get("status"),
        "restore_test_checked_at": restore_test.get("checked_at"),
        "daily_timer_enabled": timer_status.get("enabled"),
        "daily_timer_next_run": timer_status.get("next_run"),
        "daily_timer_last_run": timer_status.get("last_run"),
        "daily_timer_status": timer_status.get("status"),
        "status": status_value,
    }


@app.post("/api/backups/run")
def backup_run(payload: dict[str, Any] | None = Body(default=None), _: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return create_panel_backup((payload or {}).get("name"))


@app.post("/api/backups/test-restore")
def backup_test_restore(_: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return run_panel_restore_test()


@app.get("/api/audit-logs")
def list_audit_logs(_: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all("select * from audit_logs order by created_at desc limit 200")


@app.get("/api/access-profiles")
def list_access_profiles(user: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return list_vpn_configs(user)


@app.post("/api/access-profiles/manual")
def create_manual_access_profile(payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return create_manual_vpn_config(payload, user)


@app.post("/api/access-profiles/{config_id}/assign-channel")
def assign_access_profile(request: Request, config_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return assign_vpn_config(request, config_id, payload, user)


@app.patch("/api/access-profiles/{config_id}")
def patch_access_profile(config_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return patch_vpn_config(config_id, payload, user)


@app.delete("/api/access-profiles/{config_id}")
def delete_access_profile(config_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return delete_vpn_config(config_id, user)


@app.get("/api/providers/accounts")
def list_provider_accounts(user: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return list_stealthsurf_accounts(user)


@app.post("/api/providers/accounts")
def create_provider_account(request: Request, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return create_stealthsurf_account(request, payload, user)


@app.patch("/api/providers/accounts/{account_id}")
def patch_provider_account(account_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return patch_stealthsurf_account(account_id, payload, user)


@app.delete("/api/providers/accounts/{account_id}")
def delete_provider_account(account_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return delete_stealthsurf_account(account_id, user)


@app.post("/api/providers/accounts/{account_id}/test")
def test_provider_account(request: Request, account_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return test_stealthsurf_account(request, account_id, user)


@app.post("/api/providers/accounts/{account_id}/sync")
def sync_provider_account(request: Request, account_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return sync_stealthsurf_account(request, account_id, user)


@app.get("/api/providers/locations")
def list_provider_locations(user: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return list_stealthsurf_locations(user)


@app.get("/api/devices")
def list_devices(user: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return list_routers(user)


@app.patch("/api/devices/{router_id}")
def patch_device(router_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return patch_router(router_id, payload, user)


@app.delete("/api/devices/{router_id}")
def delete_device(router_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return delete_router(router_id, user)


@app.get("/api/devices/{router_id}/apply-readiness")
def get_device_apply_readiness(router_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return get_apply_readiness(router_id, user)


@app.post("/api/devices/{router_id}/commands/run-healthcheck")
def request_device_healthcheck(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return request_router_healthcheck(request, router_id, user)


@app.post("/api/devices/{router_id}/commands/podkop-audit")
def request_device_audit(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return request_podkop_audit(request, router_id, user)


@app.post("/api/devices/{router_id}/commands/audit")
def request_device_neutral_audit(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return request_podkop_audit(request, router_id, user)


@app.post("/api/devices/{router_id}/commands/rollback-test")
def request_device_rollback_test(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return request_rollback_test(request, router_id, user)


@app.post("/api/devices/{router_id}/commands/apply-current-config")
def request_device_apply(request: Request, router_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return request_apply_current_config(request, router_id, payload, user)


@app.post("/api/devices")
def create_neutral_device(request: Request, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return create_router(request, payload, user)


@app.get("/api/channels")
def list_neutral_channels(user: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return list_channels(user)


@app.post("/api/channels")
def create_neutral_channel(request: Request, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return create_channel(request, payload, user)


@app.patch("/api/channels/{channel_id}")
def patch_neutral_channel(channel_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return patch_channel(channel_id, payload, user)


@app.delete("/api/channels/{channel_id}")
def delete_neutral_channel(channel_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return delete_channel(channel_id, user)


@app.post("/api/channels/{channel_id}/assign-access-profile")
def assign_channel_access_profile(request: Request, channel_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    profile_id = payload.get("access_profile_id") or payload.get("vpn_config_id")
    return assign_channel_config(request, channel_id, {"vpn_config_id": profile_id}, user)


@app.post("/api/channels/{channel_id}/replace-access-profile-and-push")
def replace_channel_access_profile_and_push(request: Request, channel_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return replace_channel_config_and_push(request, channel_id, payload, user)


@app.get("/api/channels/{channel_id}/automation-policy")
def get_neutral_channel_automation_policy(channel_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return get_channel_automation_policy(channel_id, user)


@app.patch("/api/channels/{channel_id}/automation-policy")
def patch_neutral_channel_automation_policy(request: Request, channel_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return patch_channel_automation_policy(request, channel_id, payload, user)


@app.get("/api/channels/{channel_id}/automation-status")
def get_neutral_channel_automation_status(channel_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return get_channel_automation_status(channel_id, user)


@app.post("/api/channels/{channel_id}/simulate-watchdog")
def simulate_neutral_channel_watchdog(request: Request, channel_id: str, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return simulate_channel_watchdog(request, channel_id, payload, user)


@app.get("/api/setup-links")
def list_setup_links(user: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return list_enrollment_tokens(user)


@app.post("/api/setup-links")
def create_setup_link(request: Request, payload: dict[str, Any] = Body(...), user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    return create_enrollment_token(request, payload, user)


@app.delete("/api/setup-links/{token_id}")
def delete_setup_link(token_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, str]:
    return revoke_enrollment_token(token_id, user)


@app.get("/api/tasks")
def list_tasks(_: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all(
        "select cmd.*, r.name router_name, ic.code internet_channel_code, c.name client_name "
        "from commands cmd "
        "left join routers r on r.id = cmd.router_id "
        "left join internet_channels ic on ic.id = cmd.internet_channel_id "
        "left join clients c on c.id = ic.client_id "
        "where cmd.deleted_at is null "
        "order by cmd.created_at desc limit 200"
    )


@app.delete("/api/tasks/{task_id}")
def delete_task(request: Request, task_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    current = query_one("select id, status from commands where id = %s and deleted_at is null", (task_id,))
    if not current:
        raise HTTPException(status_code=404, detail="task_not_found")
    if current["status"] == "queued":
        row = execute_one(
            "update commands set status = 'cancelled', result_status = 'cancelled_by_user', "
            "error_message = coalesce(error_message, 'cancelled_by_user'), finished_at = coalesce(finished_at, now()), "
            "completed_at = coalesce(completed_at, now()), deleted_at = now(), updated_at = now() where id = %s returning *",
            (task_id,),
        )
    else:
        row = execute_one("update commands set deleted_at = now(), updated_at = now() where id = %s returning *", (task_id,))
    audit_log("task_deleted", "command", task_id, {"previous_status": current["status"], "queued_cancelled": current["status"] == "queued"}, str(user["id"]), request.client.host if request.client else None)
    return row or {"status": "ok"}


@app.get("/api/incidents")
def list_incidents(_: dict[str, Any] = Depends(require_user)) -> list[dict[str, Any]]:
    return query_all(
        "select i.*, r.name router_name, ic.code internet_channel_code, c.name client_name from incidents i "
        "left join routers r on r.id = i.router_id "
        "left join internet_channels ic on ic.id = coalesce(i.internet_channel_id, (select rcb.internet_channel_id from router_channel_bindings rcb where rcb.router_id = i.router_id and rcb.is_primary = true limit 1)) "
        "left join clients c on c.id = ic.client_id "
        "order by i.created_at desc limit 200"
    )


@app.post("/api/incidents/{incident_id}/acknowledge")
def acknowledge_incident(request: Request, incident_id: str, user: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    row = execute_one("update incidents set status = 'acknowledged', acknowledged_at = now(), updated_at = now() where id = %s returning *", (incident_id,))
    if not row:
        raise HTTPException(status_code=404, detail="incident_not_found")
    audit_log("incident_acknowledged", "incident", incident_id, {}, str(user["id"]), request.client.host if request.client else None)
    return row


@app.post("/api/incidents/{incident_id}/resolve")
def resolve_incident(request: Request, incident_id: str, payload: dict[str, Any] = Body(default={}), user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    current = query_one("select severity, incident_type from incidents where id = %s", (incident_id,))
    if not current:
        raise HTTPException(status_code=404, detail="incident_not_found")
    if current.get("severity") == "critical" and payload.get("confirm") != ACTIVE_AUTOMATION_CONFIRMATION:
        raise HTTPException(status_code=400, detail="critical_incident_confirmation_required")
    row = execute_one("update incidents set status = 'resolved', resolved_at = now(), updated_at = now() where id = %s returning *", (incident_id,))
    if not row:
        raise HTTPException(status_code=404, detail="incident_not_found")
    audit_log("incident_resolved", "incident", incident_id, {"reason": sanitize_value(payload.get("reason") or "manual_admin"), "incident_type": current.get("incident_type"), "severity": current.get("severity")}, str(user["id"]), request.client.host if request.client else None)
    return row


@app.post("/api/incidents/{incident_id}/ignore")
def ignore_incident(request: Request, incident_id: str, payload: dict[str, Any] = Body(default={}), user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    current = query_one("select severity, incident_type from incidents where id = %s", (incident_id,))
    if not current:
        raise HTTPException(status_code=404, detail="incident_not_found")
    if current.get("severity") == "critical" and payload.get("confirm") != ACTIVE_AUTOMATION_CONFIRMATION:
        raise HTTPException(status_code=400, detail="critical_incident_confirmation_required")
    row = execute_one("update incidents set status = 'ignored', ignored_at = now(), updated_at = now() where id = %s returning *", (incident_id,))
    if not row:
        raise HTTPException(status_code=404, detail="incident_not_found")
    audit_log("incident_ignored", "incident", incident_id, {"reason": sanitize_value(payload.get("reason") or "manual_admin"), "incident_type": current.get("incident_type"), "severity": current.get("severity")}, str(user["id"]), request.client.host if request.client else None)
    return row


@app.post("/api/mock/devices")
def create_mock_device(request: Request, payload: dict[str, Any] = Body(default={}), user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    name = payload.get("name") or f"Тестовое устройство {py_secrets.token_hex(3)}"
    channel_id = payload.get("internet_channel_id")
    channel = query_one("select id, client_id, site_id from internet_channels where id = %s", (channel_id,)) if channel_id else None
    row = execute_one(
        "insert into routers(name, client_id, site_id, model, board, architecture, agent_version, status, podkop_status, is_mock, mock_state, "
        "podkop_url_field, mixed_proxy_port, last_seen_at, notes) "
        "values (%s, %s, %s, 'Mock Device', 'mock', 'mock', 'mock-0.1', 'podkop_running', 'podkop_running', true, 'normal', "
        "'podkop.main.proxy_string', 2080, now(), 'Mock device for UI/backend development') returning *",
        (name, channel.get("client_id") if channel else None, channel.get("site_id") if channel else None),
    )
    if channel:
        execute(
            "insert into router_channel_bindings(router_id, internet_channel_id, is_primary, priority, status) "
            "values (%s, %s, true, 10, 'active') on conflict (router_id, internet_channel_id) do update set is_primary = true, status = 'active', updated_at = now()",
            (row["id"], channel["id"]),
        )
    audit_log("mock_device_created", "router", str(row["id"]), {"name": name, "internet_channel_id": str(channel["id"]) if channel else None}, str(user["id"]), request.client.host if request.client else None)
    return row


def update_mock_device(router_id: str, state: str, fields: dict[str, Any], audit_action: str, user: dict[str, Any], request: Request) -> dict[str, Any]:
    row = query_one("select * from routers where id = %s and is_mock = true", (router_id,))
    if not row:
        raise HTTPException(status_code=404, detail="mock_device_not_found")
    fields["mock_state"] = state
    fields["last_seen_at"] = now_utc()
    updated = update_row("routers", router_id, fields)
    audit_log(audit_action, "router", router_id, sanitize_value(fields), str(user["id"]), request.client.host if request.client else None)
    return updated


def mock_channel_id(router_id: str) -> str | None:
    row = query_one("select internet_channel_id from router_channel_bindings where router_id = %s and is_primary = true order by priority asc limit 1", (router_id,))
    return row["internet_channel_id"] if row else None


def create_mock_task(router_id: str, internet_channel_id: str | None, command_type: str, result_status: str, payload: dict[str, Any]) -> dict[str, Any]:
    row = execute_one(
        "insert into commands(router_id, internet_channel_id, command_type, payload_json, status, result_status, started_at, completed_at, updated_at) "
        "values (%s, %s, %s, %s::jsonb, 'completed', %s, now(), now(), now()) returning *",
        (router_id, internet_channel_id, command_type, json.dumps(sanitize_value(payload)), result_status),
    )
    if not row:
        raise HTTPException(status_code=500, detail="mock_task_create_failed")
    return row


@app.post("/api/mock/devices/{router_id}/health/success")
def mock_health_success(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return update_mock_device(router_id, "normal", {"status": "podkop_running", "podkop_status": "podkop_running", "last_healthcheck_status": "success_verified", "sing_box_status": "running", "direct_ip": "203.0.113.10", "proxy_ip": "198.51.100.20", "last_healthcheck_at": now_utc()}, "mock_device_health_success", user, request)


@app.post("/api/mock/devices/{router_id}/health/fail")
def mock_health_fail(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    return update_mock_device(router_id, "link_down", {"status": "offline", "last_healthcheck_status": "link_down", "proxy_ip": None, "last_healthcheck_at": now_utc()}, "mock_device_health_fail", user, request)


@app.post("/api/mock/devices/{router_id}/apply/success")
def mock_apply_success(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    context = get_router_apply_context(router_id)
    channel_id = context.get("internet_channel_id") or mock_channel_id(router_id)
    task = create_mock_task(router_id, channel_id, "mock_apply_profile", "success_verified", {"mode": "mock"})
    updated = update_mock_device(
        router_id,
        "applied",
        {
            "last_apply_status": "success_verified",
            "last_apply_at": now_utc(),
            "last_healthcheck_status": "success_verified",
            "last_healthcheck_at": now_utc(),
            "applied_config_version": context.get("config_version") or 1,
            "applied_vpn_config_id": context.get("vpn_config_id"),
            "last_backup_path": "/mock/backups/apply-success",
        },
        "mock_device_apply_success",
        user,
        request,
    )
    return {"device": updated, "task": task}


@app.post("/api/mock/devices/{router_id}/rollback/success")
def mock_rollback_success(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    channel_id = mock_channel_id(router_id)
    task = create_mock_task(router_id, channel_id, "mock_rollback", "failed_rolled_back", {"mode": "mock"})
    updated = update_mock_device(router_id, "rolled_back", {"last_apply_status": "failed_rolled_back", "last_apply_at": now_utc(), "last_backup_path": "/mock/backups/rollback-success"}, "mock_device_rollback_success", user, request)
    return {"device": updated, "task": task}


@app.post("/api/mock/devices/{router_id}/incident/link-down")
def mock_incident_link_down(request: Request, router_id: str, user: dict[str, Any] = Depends(require_admin)) -> dict[str, Any]:
    update_mock_device(router_id, "incident_link_down", {"status": "offline", "last_healthcheck_status": "link_down", "last_healthcheck_at": now_utc()}, "mock_device_incident_link_down", user, request)
    channel_id = mock_channel_id(router_id)
    incident = execute_one(
        "insert into incidents(router_id, internet_channel_id, incident_type, severity, status, title, details, updated_at) "
        "values (%s, %s, 'link_health', 'warning', 'open', 'Связь с устройством потеряна', %s::jsonb, now()) returning *",
        (router_id, channel_id, json.dumps({"source": "mock"})),
    )
    audit_log("mock_device_incident_created", "incident", str(incident["id"]), {"router_id": router_id}, str(user["id"]), request.client.host if request.client else None)
    return incident
