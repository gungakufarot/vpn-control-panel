import os
import subprocess
import uuid
from datetime import UTC, datetime
from pathlib import Path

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


def test_audit_sanitizer_serializes_uuid():
    item_id = uuid.UUID("00000000-0000-0000-0000-000000000001")
    assert sanitize_value({"item_id": item_id}) == {"item_id": str(item_id)}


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


def test_authenticated_system_status(monkeypatch):
    app.dependency_overrides[main.require_user] = lambda: {"id": "00000000-0000-0000-0000-000000000001", "email": "admin@example.com", "role": "admin"}
    monkeypatch.setattr(main, "check_database", lambda: ("ok", None))
    monkeypatch.setattr(main, "check_redis", lambda: ("ok", None))
    monkeypatch.setattr(main, "query_one", lambda _sql, _params=(): {"clients": 0, "sites": 0, "internet_channels": 0, "routers": 0, "vpn_configs": 0})
    try:
        response = client.get("/api/system/status")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()["service"] == "edgelink-manager"


def test_password_change_requires_current_password(monkeypatch):
    app.dependency_overrides[main.require_user] = lambda: {"id": "00000000-0000-0000-0000-000000000001", "email": "admin@example.com", "role": "admin"}
    monkeypatch.setattr(main, "query_one", lambda _sql, _params=(): {"id": "00000000-0000-0000-0000-000000000001", "password_hash": "hash"})
    monkeypatch.setattr(main, "verify_password", lambda _raw, _hashed: False)
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: None)
    try:
        response = client.post("/api/account/change-password", json={"current_password": "", "new_password": "LongEnough123!", "repeat_password": "LongEnough123!"})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 400
    assert response.json()["detail"] == "current_password_invalid"


def test_change_email_request_smtp_disabled_deterministic(monkeypatch):
    app.dependency_overrides[main.require_user] = lambda: {"id": "00000000-0000-0000-0000-000000000001", "email": "admin@example.com", "role": "admin"}
    monkeypatch.setattr(main, "query_one", lambda _sql, _params=(): {"id": "00000000-0000-0000-0000-000000000001", "email": "admin@example.com", "password_hash": "hash"})
    monkeypatch.setattr(main, "verify_password", lambda _raw, _hashed: True)
    monkeypatch.setattr(main, "smtp_configured", lambda: False)
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: None)
    try:
        response = client.post("/api/account/change-email/request", json={"current_password": "LongEnough123!", "new_email": "new@example.com"})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()["status"] == "smtp_not_configured"


def test_public_export_dry_run():
    root = Path(__file__).resolve().parents[3]
    result = subprocess.run([str(root / "scripts/public-export.sh"), "--dry-run"], cwd=root, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "scan_status=passed" in result.stdout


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


def test_phase5a_health_status_aliases():
    assert main.normalize_health_status("vpn_proxy_failed") == "profile_path_failed"
    assert main.normalize_health_status("proxy_listener_missing") == "mixed_listener_missing"
    assert main.normalize_health_status("success_verified") == "success_verified"


def test_phase5a_policy_blocks_actual_automation():
    current = {**main.WATCHDOG_POLICY_DEFAULTS, "internet_channel_id": "00000000-0000-0000-0000-000000000001"}
    with pytest.raises(main.HTTPException) as exc:
        main.policy_update_from_payload(current, {"enabled": True, "auto_refresh_allowed": True})
    assert exc.value.detail == "phase5a_actual_automation_disabled"


def test_phase5a_dry_run_decision_would_refresh_but_does_not_execute(monkeypatch):
    channel_id = "00000000-0000-0000-0000-000000000101"
    router_id = "00000000-0000-0000-0000-000000000102"
    profile_id = "00000000-0000-0000-0000-000000000103"
    policy = {**main.WATCHDOG_POLICY_DEFAULTS, "internet_channel_id": channel_id, "enabled": True}

    def fake_query_one(sql, _params=()):
        if "assigned_vpn_config_id" in sql:
            return {"assigned_vpn_config_id": profile_id}
        if "count(distinct router_id)" in sql:
            return {"devices_down": 1}
        return None

    monkeypatch.setattr(main, "get_channel_policy", lambda _channel_id, create=True: policy)
    monkeypatch.setattr(main, "query_one", fake_query_one)
    monkeypatch.setattr(main, "query_all", lambda _sql, _params=(): [])
    decision = main.evaluate_auto_refresh_decision({"id": "i1", "incident_type": "profile_path_failed", "internet_channel_id": channel_id, "router_id": router_id})
    assert decision["would_refresh"] is True
    assert decision["blocked_by_policy"] is True
    assert decision["reason"] == "dry_run_only"
    assert decision["actual_refresh_executed"] is False
    assert decision["actual_push_executed"] is False


def test_phase5a_decision_simulates_cooldown_and_attempt_limit(monkeypatch):
    channel_id = "00000000-0000-0000-0000-000000000201"
    router_id = "00000000-0000-0000-0000-000000000202"
    profile_id = "00000000-0000-0000-0000-000000000203"
    policy = {**main.WATCHDOG_POLICY_DEFAULTS, "internet_channel_id": channel_id, "enabled": True}

    def fake_query_one(sql, _params=()):
        if "assigned_vpn_config_id" in sql:
            return {"assigned_vpn_config_id": profile_id}
        if "count(distinct router_id)" in sql:
            return {"devices_down": 1}
        return None

    monkeypatch.setattr(main, "get_channel_policy", lambda _channel_id, create=True: policy)
    monkeypatch.setattr(main, "query_one", fake_query_one)
    monkeypatch.setattr(main, "query_all", lambda _sql, _params=(): [{"created_at": main.now_utc()}])
    cooldown = main.evaluate_auto_refresh_decision({"id": "i2", "incident_type": "profile_path_failed", "internet_channel_id": channel_id, "router_id": router_id})
    assert cooldown["cooldown_active"] is True
    assert cooldown["would_refresh"] is False
    assert cooldown["reason"] == "dry_run_would_be_blocked_by_cooldown"

    monkeypatch.setattr(main, "query_all", lambda _sql, _params=(): [])
    limited = main.evaluate_auto_refresh_decision(
        {"id": "i3", "incident_type": "profile_path_failed", "internet_channel_id": channel_id, "router_id": router_id},
        {"ignore_cooldown": True, "simulate_prior_attempts": 3},
    )
    assert limited["attempt_limit_active"] is True
    assert limited["would_refresh"] is False
    assert limited["reason"] == "dry_run_would_be_blocked_by_attempt_limit"
