from datetime import UTC, datetime
from typing import Any

import psycopg
import redis
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "vpn-control-panel"
    app_version: str = "0.1.0-phase1"
    phase: str = "1"
    database_url: str
    redis_url: str
    cors_origins: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()


def parse_cors_origins(raw: str) -> list[str]:
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app = FastAPI(title="VPN Control Panel", version=settings.app_version)

app.add_middleware(
    CORSMiddleware,
    allow_origins=parse_cors_origins(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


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
    except Exception as exc:  # pragma: no cover - used for operational diagnostics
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
    except Exception as exc:  # pragma: no cover - used for operational diagnostics
        return "error", exc.__class__.__name__


@app.get("/health")
def health() -> JSONResponse:
    database, database_error = check_database()
    redis_status, redis_error = check_redis()
    healthy = database == "ok" and redis_status == "ok"
    body: dict[str, Any] = {
        "status": "ok" if healthy else "error",
        "service": settings.app_name,
        "phase": settings.phase,
        "database": database,
        "redis": redis_status,
    }
    if database_error:
        body["database_error"] = database_error
    if redis_error:
        body["redis_error"] = redis_error
    return JSONResponse(
        status_code=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=body,
    )


@app.get("/version")
def version() -> dict[str, str]:
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "phase": settings.phase,
    }


@app.get("/api/system/status")
def system_status(request: Request) -> dict[str, Any]:
    database, _ = check_database()
    redis_status, _ = check_redis()
    return {
        "service": settings.app_name,
        "phase": settings.phase,
        "version": settings.app_version,
        "timestamp": datetime.now(UTC).isoformat(),
        "database": database,
        "redis": redis_status,
        "client_host": request.client.host if request.client else None,
    }


@app.get("/install")
def install_placeholder() -> PlainTextResponse:
    return PlainTextResponse(
        "OpenWrt installer endpoint placeholder. Phase 1 does not install Podkop or modify routers.\n"
    )


@app.post("/api/router/enroll/audit")
def router_enroll_audit(payload: RouterAuditPayload) -> dict[str, Any]:
    return {
        "status": "accepted",
        "mode": "mock",
        "phase": settings.phase,
        "message": "Router audit payload accepted. No router changes are performed in Phase 1.",
        "received": payload.model_dump(),
    }
