import os
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.main import app, mask_secret, sanitize_value, validate_password_strength
from app.cli import build_parser


client = TestClient(app)


def admin_session():
    email = os.environ.get("ADMIN_EMAIL")
    password = os.environ.get("ADMIN_PASSWORD")
    if not email or not password:
        pytest.skip("ADMIN_EMAIL/ADMIN_PASSWORD not configured")
    session = TestClient(app)
    response = session.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return session


def test_public_health_minimal_response():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_public_version_neutral_name():
    response = client.get("/version")
    assert response.status_code == 200
    assert response.json()["name"] == "edgelink-manager"


def test_secret_masking_for_access_url():
    masked = mask_secret("vless" + "://" + "example-secret")
    assert masked.startswith("vless://*** len=")
    assert "example-secret" not in masked


def test_password_policy():
    assert "min_length_12" in validate_password_strength("Short1!")
    assert validate_password_strength("LongEnough123!") == []


def test_cli_reset_parser():
    args = build_parser().parse_args(["reset-admin-password", "--email", "ulukm132@gmail.com", "--from-env"])
    assert args.email == "ulukm132@gmail.com"
    assert args.from_env is True


def test_audit_sanitizer_serializes_datetime():
    value = sanitize_value({"checked_at": datetime(2026, 6, 23, tzinfo=UTC)})
    assert value == {"checked_at": "2026-06-23T00:00:00+00:00"}


def test_login_with_admin_credentials():
    admin_session()


def test_change_email_request_smtp_disabled():
    session = admin_session()
    response = session.post(
        "/api/account/change-email/request",
        json={"current_password": os.environ["ADMIN_PASSWORD"], "new_email": "noreply@example.com"},
    )
    assert response.status_code == 200
    assert response.json()["status"] in {"smtp_not_configured", "confirmation_sent"}


def test_password_reset_request_smtp_disabled_generic_ok(monkeypatch):
    monkeypatch.setattr(main, "query_one", lambda _sql, _params=(): None)
    monkeypatch.setattr(main, "smtp_configured", lambda: False)
    response = client.post("/api/auth/password-reset/request", json={"email": "unknown@example.com"})
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_neutral_api_aliases():
    session = admin_session()
    for path in ["/api/access-profiles", "/api/providers/accounts", "/api/devices", "/api/channels", "/api/setup-links"]:
        response = session.get(path)
        assert response.status_code == 200


def test_mock_device_lifecycle():
    session = admin_session()
    created = session.post("/api/mock/devices", json={"name": "pytest mock device"})
    assert created.status_code == 200
    device_id = created.json()["id"]
    for suffix in ["health/success", "health/fail", "apply/success", "rollback/success", "incident/link-down"]:
        response = session.post(f"/api/mock/devices/{device_id}/{suffix}", json={})
        assert response.status_code == 200
