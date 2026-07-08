import os
import json
import subprocess
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.cli as cli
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


def test_hard_delete_helpers_use_delete_not_soft_status():
    class Cursor:
        def __init__(self):
            self.statements = []

        def execute(self, sql, params=()):
            self.statements.append(sql.lower())

        def fetchall(self):
            return [{"id": "00000000-0000-0000-0000-000000000001"}]

    cursor = Cursor()
    main.hard_delete_router_scope(cursor, "id = %s", ("00000000-0000-0000-0000-000000000001",))
    main.hard_delete_channel_scope(cursor, "id = %s", ("00000000-0000-0000-0000-000000000002",))
    sql = " ".join(cursor.statements)
    assert "delete from routers" in sql
    assert "delete from internet_channels" in sql
    assert "update routers set status" not in sql
    assert "update internet_channels set assigned_vpn_config_id = null, status = 'disabled'" not in sql


def test_build_enrollment_command_is_single_openwrt_line(monkeypatch):
    monkeypatch.setattr(main.settings, "install_base_url", "https://install.example")
    monkeypatch.setattr(main.settings, "public_api_url", "https://api.example")
    command = main.build_enrollment_command("token-value", "execute", "stable")
    assert "\n" not in command
    assert command.startswith("wget -O /tmp/edgelink-install.sh https://install.example/openwrt.sh && sh /tmp/edgelink-install.sh")
    assert "--panel-url https://api.example" in command
    assert "--enrollment-token token-value" in command
    assert "--execute" in command


def test_password_policy():
    assert "min_length_8" in validate_password_strength("Aa!")
    assert "need_special_character" in validate_password_strength("Password1")
    assert "need_lower_latin" in validate_password_strength("PASSWORD!")
    assert "need_upper_latin" in validate_password_strength("password!")
    assert "latin_ascii_only" in validate_password_strength("ПарольAa!")
    assert validate_password_strength("Password!") == []


def test_cli_reset_parser():
    args = build_parser().parse_args(["reset-admin-password", "--email", "admin@example.com", "--from-env"])
    assert args.email == "admin@example.com"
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
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["ok"] is True
    assert response.json()["status"] == "ok"
    assert response.json()["smtp_configured"] is False
    assert "admin reset" in response.json()["message"]


def test_login_invalid_credentials_json_contract(monkeypatch):
    monkeypatch.setattr(main, "query_one", lambda _sql, _params=(): None)
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: None)
    response = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "wrong"})
    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/json")
    assert response.json() == {"ok": False, "error": "invalid_credentials", "message": "Неверный логин или пароль"}


def test_login_success_json_contract_sets_cookie(monkeypatch):
    user_id = "00000000-0000-0000-0000-000000000001"
    monkeypatch.setattr(main, "query_one", lambda _sql, _params=(): {"id": user_id, "email": "admin@example.com", "role": "admin", "status": "active", "password_hash": "hash"})
    monkeypatch.setattr(main, "verify_password", lambda _raw, _hashed: True)
    monkeypatch.setattr(main, "execute", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: None)
    response = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "LongEnough123!"})
    body = response.json()
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert body["ok"] is True
    assert body["status"] == "ok"
    assert body["access_token"]
    assert body["user"] == {"id": user_id, "email": "admin@example.com", "role": "admin"}
    assert main.settings.session_cookie_name in response.headers["set-cookie"]


def test_auth_malformed_json_uses_json_contract():
    response = client.post("/api/auth/login", data="{", headers={"Content-Type": "application/json"})
    assert response.status_code == 400
    assert response.headers["content-type"].startswith("application/json")
    assert response.json() == {"ok": False, "error": "invalid_request", "message": "Некорректный запрос"}


def test_password_reset_confirm_error_contract():
    response = client.post("/api/auth/password-reset/confirm", json={"token": "bad", "new_password": "LongEnough123!", "repeat_password": "Mismatch123!"})
    assert response.status_code == 400
    assert response.headers["content-type"].startswith("application/json")
    assert response.json() == {"ok": False, "error": "password_repeat_mismatch", "message": "Пароли не совпадают"}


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


def test_change_email_request_sends_six_digit_code(monkeypatch):
    user_id = "00000000-0000-0000-0000-000000000001"
    app.dependency_overrides[main.require_user] = lambda: {"id": user_id, "email": "admin@example.com", "role": "admin"}
    sent = {}
    executed = []
    monkeypatch.setattr(main, "query_one", lambda _sql, _params=(): {"id": user_id, "email": "admin@example.com", "password_hash": "hash"})
    monkeypatch.setattr(main, "verify_password", lambda _raw, _hashed: True)
    monkeypatch.setattr(main, "smtp_configured", lambda: True)
    monkeypatch.setattr(main.py_secrets, "randbelow", lambda _limit: 12345)
    monkeypatch.setattr(main, "execute", lambda sql, params=(): executed.append((sql, tuple(params))))
    monkeypatch.setattr(main, "send_email", lambda to_email, subject, body: sent.update({"to": to_email, "subject": subject, "body": body}))
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: None)
    try:
        response = client.post("/api/account/change-email/request", json={"current_password": "LongEnough123!", "new_email": "new@example.com"})
    finally:
        app.dependency_overrides.clear()
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "code_sent"
    assert body["new_email"] == "new@example.com"
    assert sent["to"] == "new@example.com"
    assert "012345" in sent["body"]
    assert "change-email?token" not in sent["body"]
    assert any(main.email_change_code_hash(user_id, "012345") in params for _sql, params in executed)


def test_change_email_confirm_uses_authenticated_six_digit_code(monkeypatch):
    user_id = "00000000-0000-0000-0000-000000000001"
    token_id = "00000000-0000-0000-0000-000000000002"
    app.dependency_overrides[main.require_user] = lambda: {"id": user_id, "email": "admin@example.com", "role": "admin"}
    executed = []

    def fake_query_one(sql, params=()):
        assert "email_change_tokens" in sql
        assert tuple(params) == (user_id, main.email_change_code_hash(user_id, "123456"))
        return {"id": token_id, "user_id": user_id, "new_email": "new@example.com"}

    monkeypatch.setattr(main, "query_one", fake_query_one)
    monkeypatch.setattr(main, "execute", lambda sql, params=(): executed.append((sql, tuple(params))))
    monkeypatch.setattr(main, "invalidate_user_sessions", lambda changed_user_id: executed.append(("invalidate", (changed_user_id,))))
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: None)
    try:
        response = client.post("/api/account/change-email/confirm", json={"code": "123456"})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert ("invalidate", (user_id,)) in executed
    assert any("update users set email" in sql for sql, _params in executed)


def test_public_export_dry_run():
    root = Path(__file__).resolve().parents[3]
    result = subprocess.run([str(root / "scripts/public-export.sh"), "--dry-run"], cwd=root, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "scan_status=passed" in result.stdout
    exported_app = Path("/tmp/edgelink-manager-public-export/apps/frontend/src/App.jsx").read_text(encoding="utf-8")
    assert "String.fromCharCode" not in exported_app
    assert "ulukman" not in exported_app.lower()
    assert "@gmail.com" not in exported_app.lower()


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
    assert exc.value.detail == "phase5b_dangerous_automation_confirmation_required"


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


def phase5b_policy(**overrides):
    client_id = "00000000-0000-0000-0000-000000000301"
    site_id = "00000000-0000-0000-0000-000000000302"
    router_id = "00000000-0000-0000-0000-000000000303"
    channel_id = "00000000-0000-0000-0000-000000000304"
    profile_id = "00000000-0000-0000-0000-000000000305"
    policy = {
        **main.WATCHDOG_POLICY_DEFAULTS,
        "id": "00000000-0000-0000-0000-000000000306",
        "internet_channel_id": channel_id,
        "enabled": True,
        "mode": "active",
        "global_automation_enabled": True,
        "kill_switch_enabled": False,
        "auto_refresh_allowed": True,
        "auto_push_allowed": False,
        "dry_run_only": False,
        "active_enabled_at": main.now_utc(),
        "allowed_client_ids": [client_id],
        "allowed_site_ids": [site_id],
        "allowed_router_ids": [router_id],
        "allowed_channel_ids": [channel_id],
        "allowed_profile_ids": [profile_id],
    }
    policy.update(overrides)
    context = {
        "client_id": client_id,
        "site_id": site_id,
        "router_id": router_id,
        "internet_channel_id": channel_id,
        "assigned_vpn_config_id": profile_id,
        "vpn_config_id": profile_id,
        "stealthsurf_account_id": "00000000-0000-0000-0000-000000000307",
        "provider_key_secret_id": "00000000-0000-0000-0000-000000000308",
    }
    return policy, context


def install_phase5b_eval(monkeypatch, policy, context, active_state=None):
    monkeypatch.setattr(main, "get_channel_policy", lambda _channel_id, create=True: policy)
    monkeypatch.setattr(main, "automation_context", lambda _router_id, _channel_id, _profile_id=None: context)
    monkeypatch.setattr(main, "active_devices_down_count", lambda *_args: 1)
    monkeypatch.setattr(main, "decision_attempt_state", lambda *_args, **_kwargs: {"attempts_used": 0, "attempts_remaining": 3, "cooldown_active": False, "attempt_limit_active": False})
    monkeypatch.setattr(
        main,
        "active_attempt_state",
        lambda *_args, **_kwargs: active_state or {"attempts_used": 0, "attempts_remaining": 3, "cooldown_active": False, "attempt_limit_active": False, "active_enabled_at": policy.get("active_enabled_at")},
    )


def test_phase5b_policy_allows_active_only_with_confirmation():
    current = {**main.WATCHDOG_POLICY_DEFAULTS, "internet_channel_id": "00000000-0000-0000-0000-000000000401"}
    data = main.policy_update_from_payload(
        current,
        {
            "enabled": True,
            "mode": "active",
            "global_automation_enabled": True,
            "auto_refresh_allowed": True,
            "dry_run_only": False,
            "kill_switch_enabled": False,
            "confirm_dangerous_change": main.ACTIVE_AUTOMATION_CONFIRMATION,
        },
    )
    assert data["mode"] == "active"
    assert data["auto_refresh_allowed"] is True
    assert data["dry_run_only"] is False


def test_phase5b_kill_switch_blocks_active_refresh(monkeypatch):
    policy, context = phase5b_policy(kill_switch_enabled=True)
    install_phase5b_eval(monkeypatch, policy, context)
    decision = main.evaluate_auto_refresh_decision({"incident_type": "profile_path_failed", "internet_channel_id": context["internet_channel_id"], "router_id": context["router_id"]})
    assert decision["decision_mode"] == "active"
    assert decision["would_refresh"] is True
    assert decision["active_eligible"] is False
    assert decision["state"] == "blocked_by_kill_switch"
    assert decision["actual_refresh_executed"] is False


def test_phase5b_allowlist_mismatch_blocks_active_refresh(monkeypatch):
    policy, context = phase5b_policy(allowed_router_ids=["00000000-0000-0000-0000-000000000999"])
    install_phase5b_eval(monkeypatch, policy, context)
    decision = main.evaluate_auto_refresh_decision({"incident_type": "profile_path_failed", "internet_channel_id": context["internet_channel_id"], "router_id": context["router_id"]})
    assert decision["active_eligible"] is False
    assert decision["state"] == "blocked_by_allowlist"
    assert "allowed_router_ids" in decision["allowlist_mismatches"]


def test_phase5b_provider_refresh_allowed_while_auto_push_blocked(monkeypatch):
    policy, context = phase5b_policy(auto_push_allowed=False)
    install_phase5b_eval(monkeypatch, policy, context)
    decision = main.evaluate_auto_refresh_decision({"incident_type": "profile_path_failed", "internet_channel_id": context["internet_channel_id"], "router_id": context["router_id"]})
    assert decision["active_eligible"] is True
    assert decision["provider_refresh_allowed"] is True
    assert decision["auto_push_eligible"] is False
    assert decision["auto_push_gate_reasons"] == ["auto_push_not_allowed"]


def test_phase5b_refresh_without_push_not_marked_success_verified(monkeypatch):
    action = {"id": "00000000-0000-0000-0000-000000000601", "actual_refresh_executed": False, "actual_push_executed": False}
    states = []
    executes = []

    monkeypatch.setattr(main, "create_automation_action", lambda *_args, **_kwargs: action)
    monkeypatch.setattr(main, "append_automation_state", lambda _action_id, state, metadata=None: states.append(state) or {**action, "state": state})
    monkeypatch.setattr(main, "acquire_automation_lock", lambda *_args, **_kwargs: {"id": "lock"})
    monkeypatch.setattr(main, "release_automation_lock", lambda _scope_key: None)
    monkeypatch.setattr(main, "execute", lambda sql, params=(): executes.append((sql, params)))
    monkeypatch.setattr(main, "get_access_profile_refresh_context", lambda _profile_id: {"id": "00000000-0000-0000-0000-000000000305", "config_version": 2, "connection_url_secret_id": "00000000-0000-0000-0000-000000000602"})
    monkeypatch.setattr(main, "provider_refresh_profile", lambda _profile: ({"connection_url": "vless" + "://" + "new-redacted-test", "id": "provider", "protocol": "profile"}, 200))
    monkeypatch.setattr(main, "store_refreshed_access_profile", lambda _profile, _refreshed, _status: {"config_version": 3, "connection_url_masked": "vless://*** len=25", "connection_url_secret_id": "00000000-0000-0000-0000-000000000602"})
    monkeypatch.setattr(main, "query_one", lambda _sql, _params=(): {**action, "state": states[-1] if states else "observed_failure"})
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "create_router_command", lambda *args, **kwargs: pytest.fail("router command should not be created when auto-push is blocked"))

    decision = {
        "decision_mode": "active",
        "would_refresh": True,
        "is_simulation": False,
        "active_eligible": True,
        "auto_push_eligible": False,
        "auto_push_gate_reasons": ["auto_push_not_allowed"],
        "selected_device_id": "00000000-0000-0000-0000-000000000303",
        "selected_channel_id": "00000000-0000-0000-0000-000000000304",
        "selected_profile_id": "00000000-0000-0000-0000-000000000305",
        "policy_id": "00000000-0000-0000-0000-000000000306",
        "scope_key": "router=00000000-0000-0000-0000-000000000303|channel=00000000-0000-0000-0000-000000000304|profile=00000000-0000-0000-0000-000000000305",
    }
    result = main.execute_active_auto_refresh({"id": "00000000-0000-0000-0000-000000000603"}, decision, {"id": "00000000-0000-0000-0000-000000000604"}, "watchdog")
    assert result["state"] == "blocked_by_policy"
    assert "refresh_succeeded" in states
    assert "blocked_by_policy" in states
    assert "success_verified" not in states
    assert any(params and "blocked_by_policy" in str(params) for _sql, params in executes)


def test_phase5b_dry_run_attempts_do_not_count_as_active(monkeypatch):
    policy, context = phase5b_policy()
    active_state = {"attempts_used": 0, "attempts_remaining": 3, "cooldown_active": False, "attempt_limit_active": False, "active_enabled_at": policy.get("active_enabled_at")}
    install_phase5b_eval(monkeypatch, policy, context, active_state)
    decision = main.evaluate_auto_refresh_decision({"incident_type": "profile_path_failed", "internet_channel_id": context["internet_channel_id"], "router_id": context["router_id"]})
    assert decision["active_attempts_used"] == 0
    assert decision["active_eligible"] is True


def test_phase5b_ineligible_health_status_blocks_active_refresh(monkeypatch):
    policy, context = phase5b_policy()
    install_phase5b_eval(monkeypatch, policy, context)
    decision = main.evaluate_auto_refresh_decision({"incident_type": "wan_down", "internet_channel_id": context["internet_channel_id"], "router_id": context["router_id"]})
    assert decision["would_refresh"] is False
    assert decision["state"] == "blocked_by_ineligible_health_status"
    assert decision["actual_refresh_executed"] is False


def test_watchdog_success_resolves_open_health_incidents_without_commands(monkeypatch):
    router_id = "00000000-0000-0000-0000-000000000303"
    channel_id = "00000000-0000-0000-0000-000000000304"
    incident_id = "00000000-0000-0000-0000-000000000321"
    executed = []
    audits = []

    def fake_query_all(sql, params=()):
        assert "automation_actions" not in sql
        assert "commands" not in sql
        assert params[0] == router_id
        assert params[1] == channel_id
        assert "profile_path_failed" in params[2]
        assert "automation_rollback_failed" not in params[2]
        return [{"id": incident_id, "incident_type": "profile_path_failed", "severity": "warning", "status": "resolved"}]

    monkeypatch.setattr(main, "query_all", fake_query_all)
    monkeypatch.setattr(main, "execute", lambda sql, params=(): executed.append((sql, params)))
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: audits.append((args, kwargs)))

    result = main.upsert_watchdog_incident(router_id, channel_id, {"health_status": "success_verified", "sing_box_status": "running"}, "watchdog")

    assert result["resolved_incident_count"] == 1
    assert any(args[0] == "incident_resolved_by_watchdog_success" and args[2] == incident_id for args, _kwargs in audits)
    assert any(args[0] == "watchdog_health_success" and args[3]["resolved_incident_count"] == 1 for args, _kwargs in audits)
    assert any("update routers" in sql for sql, _params in executed)
    assert not any("insert into commands" in sql or "automation_actions" in sql for sql, _params in executed)


def recovery_apply_context(**overrides):
    profile_id = "00000000-0000-0000-0000-000000000305"
    context = {
        "id": "00000000-0000-0000-0000-000000000303",
        "name": "test-router",
        "status": "podkop_running",
        "podkop_status": "podkop_running",
        "podkop_url_field": "podkop.main.proxy_string",
        "mixed_proxy_port": 2080,
        "last_healthcheck_status": "profile_path_failed",
        "sing_box_status": "running",
        "direct_ip": "198.51.100.10",
        "agent_token_hash": "hash",
        "last_seen_at": main.now_utc(),
        "internet_channel_id": "00000000-0000-0000-0000-000000000304",
        "internet_channel_code": "test-channel",
        "assigned_vpn_config_id": profile_id,
        "vpn_config_id": profile_id,
        "connection_url_secret_id": "00000000-0000-0000-0000-000000000602",
        "connection_url_masked": "vless://*** len=25",
        "config_version": 4,
        "applied_config_version": 3,
    }
    context.update(overrides)
    return context


def install_recovery_readiness(monkeypatch, context=None, event=None, queued=0, critical=0, stuck_locks=0):
    context = context or recovery_apply_context()
    event = event or {"backend_health": "ok", "listener_2080": True, "sing_box_status": "running", "direct_ip": "198.51.100.10"}
    monkeypatch.setattr(main, "get_router_apply_context", lambda _router_id: context)
    monkeypatch.setattr(main, "latest_profile_path_failure_event", lambda *_args: event)
    monkeypatch.setattr(main, "count_router_commands_in_progress", lambda _router_id: queued)
    monkeypatch.setattr(main, "count_open_critical_incidents", lambda *_args: critical)
    monkeypatch.setattr(main, "count_stuck_automation_locks", lambda: stuck_locks)
    monkeypatch.setattr(main, "backup_status", lambda _user: {"status": "ready", "last_snapshot_id": "snapshot"})
    return context


def test_recovery_apply_allows_profile_path_failure_with_healthy_substrate(monkeypatch):
    install_recovery_readiness(monkeypatch)
    result = main.router_recovery_apply_readiness(
        "00000000-0000-0000-0000-000000000303",
        "00000000-0000-0000-0000-000000000305",
        4,
    )
    assert result["enabled"] is True
    assert result["mode"] == "recovery_apply"
    assert result["reasons"] == []


@pytest.mark.parametrize(
    "context_overrides,event_overrides,extra_kwargs,expected_reason",
    [
        ({"sing_box_status": "down"}, {"sing_box_status": "down"}, {}, "sing_box_down"),
        ({}, {"listener_2080": False}, {}, "mixed_listener_missing"),
        ({}, {"backend_health": "down"}, {}, "backend_unreachable"),
        ({}, {"direct_ip": ""}, {}, "wan_down"),
        ({"last_seen_at": datetime(2026, 1, 1, tzinfo=UTC)}, {}, {}, "vpn_agent_down"),
        ({}, {}, {"queued": 1}, "command_queue_dirty"),
        ({}, {}, {"critical": 1}, "critical_incident_open"),
        ({"applied_config_version": 4}, {}, {}, "pending_version_missing"),
        ({"vpn_config_id": "00000000-0000-0000-0000-000000000999"}, {}, {}, "pending_version_scope_mismatch"),
    ],
)
def test_recovery_apply_blocks_unsafe_profile_path_failure_states(monkeypatch, context_overrides, event_overrides, extra_kwargs, expected_reason):
    event = {"backend_health": "ok", "listener_2080": True, "sing_box_status": "running", "direct_ip": "198.51.100.10"}
    event.update(event_overrides)
    install_recovery_readiness(monkeypatch, recovery_apply_context(**context_overrides), event, **extra_kwargs)
    result = main.router_recovery_apply_readiness(
        "00000000-0000-0000-0000-000000000303",
        "00000000-0000-0000-0000-000000000305",
        4,
    )
    assert result["enabled"] is False
    assert expected_reason in result["reasons"]


def test_normal_apply_readiness_still_requires_success_verified(monkeypatch):
    install_recovery_readiness(monkeypatch)
    result = main.router_apply_readiness("00000000-0000-0000-0000-000000000303")
    assert result["enabled"] is False
    assert "last_healthcheck_not_proxy_verified" in result["reasons"]


def test_pending_recovery_apply_queues_one_command_without_provider_or_new_version(monkeypatch):
    policy, context = phase5b_policy()
    full_context = {**context, **recovery_apply_context()}
    commands = []

    monkeypatch.setattr(main, "exact_canary_scope_context", lambda *_args: (full_context, []))
    monkeypatch.setattr(main, "canary_secret_storage_readiness", lambda _context: {"ready": True})
    monkeypatch.setattr(main, "router_recovery_apply_readiness", lambda *_args, **_kwargs: {"enabled": True, "reasons": [], "mode": "recovery_apply"})
    monkeypatch.setattr(main, "get_router_apply_context", lambda _router_id: full_context)
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "provider_refresh_profile", lambda *_args, **_kwargs: pytest.fail("provider refresh must not run"))
    monkeypatch.setattr(main, "store_refreshed_access_profile", lambda *_args, **_kwargs: pytest.fail("new profile version must not be created"))

    def fake_create_router_command(router_id, command_type, payload, channel_id=None, config_version=None):
        commands.append((router_id, command_type, payload, channel_id, config_version))
        return {"id": "00000000-0000-0000-0000-000000000701", "command_type": command_type, "status": "queued", "config_version": config_version}

    monkeypatch.setattr(main, "create_router_command", fake_create_router_command)
    result = main.queue_pending_recovery_apply(
        context["client_id"],
        context["site_id"],
        context["router_id"],
        context["internet_channel_id"],
        context["vpn_config_id"],
        context["stealthsurf_account_id"],
        4,
    )
    assert result["status"] == "queued"
    assert len(commands) == 1
    assert commands[0][1] == "apply_connection_url"
    assert commands[0][2]["config_version"] == 4
    assert commands[0][2]["recovery_remediation_profile_id"] == context["vpn_config_id"]


def test_phase5b_cli_parser_danger_flag():
    args = build_parser().parse_args([
        "automation-configure-active",
        "--channel-id",
        "00000000-0000-0000-0000-000000000304",
        f"--{main.ACTIVE_AUTOMATION_CONFIRMATION}",
    ])
    assert args.i_understand_this_can_change_customer_access is True


def test_phase5b_cli_dangerous_action_without_confirmation_rejected():
    args = build_parser().parse_args(["automation-configure-active", "--channel-id", "00000000-0000-0000-0000-000000000304"])
    with pytest.raises(SystemExit) as exc:
        cli.automation_configure_active(args)
    assert exc.value.code == 2


def test_phase5b_cli_confirmation_alone_keeps_kill_switch(monkeypatch):
    captured = {}

    def fake_update_channel_policy(channel_id, payload, user, request):
        captured.update({"channel_id": channel_id, "payload": payload})
        return {"id": "policy", **payload}

    monkeypatch.setattr(cli, "update_channel_policy", fake_update_channel_policy)
    args = build_parser().parse_args([
        "automation-configure-active",
        "--channel-id",
        "00000000-0000-0000-0000-000000000304",
        f"--{main.ACTIVE_AUTOMATION_CONFIRMATION}",
    ])
    cli.automation_configure_active(args)
    assert captured["payload"]["kill_switch_enabled"] is True


def test_phase5b_cli_kill_switch_disable_requires_separate_flag(monkeypatch):
    monkeypatch.setattr(cli, "get_channel_policy", lambda _channel_id: {"id": "policy"})
    args = build_parser().parse_args([
        "automation-kill-switch",
        "--channel-id",
        "00000000-0000-0000-0000-000000000304",
        "--off",
        f"--{main.ACTIVE_AUTOMATION_CONFIRMATION}",
    ])
    with pytest.raises(SystemExit) as exc:
        cli.automation_kill_switch(args)
    assert exc.value.code == 2


def test_phase5b_cli_kill_switch_disable_with_both_flags(monkeypatch):
    updates = []
    monkeypatch.setattr(cli, "get_channel_policy", lambda _channel_id: {"id": "policy"})
    monkeypatch.setattr(cli, "execute", lambda sql, params=(): updates.append((sql, params)))
    monkeypatch.setattr(cli, "audit_log", lambda *args, **kwargs: None)
    args = build_parser().parse_args([
        "automation-kill-switch",
        "--channel-id",
        "00000000-0000-0000-0000-000000000304",
        "--off",
        "--disable-kill-switch",
        f"--{main.ACTIVE_AUTOMATION_CONFIRMATION}",
    ])
    cli.automation_kill_switch(args)
    assert updates[0][1][0] is False


def test_phase5b_cli_safe_stop_and_read_only_parse():
    stop = build_parser().parse_args(["automation-kill-switch", "--channel-id", "00000000-0000-0000-0000-000000000304", "--on"])
    show = build_parser().parse_args(["automation-show", "--channel-id", "00000000-0000-0000-0000-000000000304"])
    assert stop.off is False
    assert stop.on is True
    assert show.command == "automation-show"


CANARY_ARGS = [
    "--client-id",
    "00000000-0000-0000-0000-000000000301",
    "--site-id",
    "00000000-0000-0000-0000-000000000302",
    "--router-id",
    "00000000-0000-0000-0000-000000000303",
    "--channel-id",
    "00000000-0000-0000-0000-000000000304",
    "--profile-id",
    "00000000-0000-0000-0000-000000000305",
    "--provider-credential-id",
    "00000000-0000-0000-0000-000000000306",
]


def canary_context():
    return {
        "client_id": "00000000-0000-0000-0000-000000000301",
        "site_id": "00000000-0000-0000-0000-000000000302",
        "router_id": "00000000-0000-0000-0000-000000000303",
        "internet_channel_id": "00000000-0000-0000-0000-000000000304",
        "vpn_config_id": "00000000-0000-0000-0000-000000000305",
        "provider_credential_id": "00000000-0000-0000-0000-000000000306",
        "provider_key_secret_id": "00000000-0000-0000-0000-000000000307",
        "connection_url_secret_id": "00000000-0000-0000-0000-000000000308",
        "stealthsurf_config_id": "221961",
        "location_id": "1",
        "config_version": 2,
    }


def canary_ready_preflight():
    context = canary_context()
    return {
        "status": "ready",
        "ready": True,
        "reasons": [],
        "scope_key": main.automation_scope_key(context["router_id"], context["internet_channel_id"], context["vpn_config_id"]),
        "context": context,
        "policy": {"id": "00000000-0000-0000-0000-000000000309", **main.WATCHDOG_POLICY_DEFAULTS},
        "backup": {"id": "00000000-0000-0000-0000-000000000310", "status": "success", "file_name": "d9453ace"},
        "secret_storage": {"ready": True, "provider_credential_decrypt_probe": "pass", "access_url_decrypt_probe": "pass", "encryption_self_check": "pass"},
        "router_readiness": {"enabled": True, "reasons": []},
        "provider_patch_cap": 1,
        "router_apply_cap": 1,
    }


def test_phase5c0_canary_parser_safe_default():
    args = build_parser().parse_args(["automation-canary-run", *CANARY_ARGS])
    assert args.command == "automation-canary-run"
    assert args.dry_run is False
    assert args.execute_active is False
    assert args.i_understand_this_can_change_customer_access is False


def test_phase5c0_canary_execute_requires_confirmation():
    args = build_parser().parse_args(["automation-canary-run", *CANARY_ARGS, "--execute-active"])
    with pytest.raises(SystemExit) as exc:
        cli.automation_canary_run(args)
    assert exc.value.code == 2


def test_phase5c0_canary_preflight_missing_backup_blocks(monkeypatch):
    monkeypatch.setattr(main, "exact_canary_scope_context", lambda *_args: (canary_context(), []))
    monkeypatch.setattr(main, "get_channel_policy", lambda *_args, **_kwargs: {"id": "policy", **main.WATCHDOG_POLICY_DEFAULTS})
    monkeypatch.setattr(main, "latest_successful_backup", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(main, "canary_secret_storage_readiness", lambda _context: {"ready": True})
    monkeypatch.setattr(main, "router_apply_readiness", lambda *_args, **_kwargs: {"enabled": True, "reasons": []})
    monkeypatch.setattr(main, "active_lock_for_scope", lambda _scope_key: None)
    monkeypatch.setattr(main, "running_action_for_scope", lambda _scope_key: None)

    result = main.controlled_canary_preflight(*[CANARY_ARGS[index] for index in range(1, len(CANARY_ARGS), 2)])
    assert result["status"] == "blocked"
    assert "fresh_successful_backup_missing" in result["reasons"]


def test_phase5c0_canary_dry_run_does_not_mutate(monkeypatch):
    monkeypatch.setattr(main, "controlled_canary_preflight", lambda *_args, **_kwargs: canary_ready_preflight())
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "open_canary_guardrails", lambda *_args, **_kwargs: pytest.fail("dry-run must not open active guardrails"))
    monkeypatch.setattr(main, "execute_active_auto_refresh", lambda *_args, **_kwargs: pytest.fail("dry-run must not execute active refresh"))
    monkeypatch.setattr(main, "restore_safe_canary_guardrails", lambda *_args, **_kwargs: pytest.fail("dry-run must not alter guardrails"))

    result = main.controlled_canary_run(*[CANARY_ARGS[index] for index in range(1, len(CANARY_ARGS), 2)], preflight_only=False, dry_run=True)
    assert result["status"] == "ready"
    assert result["destructive_executed"] is False


def test_phase5c0_canary_active_path_caps_and_restores(monkeypatch):
    opened = []
    restored = []
    decisions = []
    monkeypatch.setattr(main, "controlled_canary_preflight", lambda *_args, **_kwargs: canary_ready_preflight())
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "open_canary_guardrails", lambda context: opened.append(context) or {"id": "00000000-0000-0000-0000-000000000309"})
    monkeypatch.setattr(main, "restore_safe_canary_guardrails", lambda channel_id: restored.append(channel_id))
    monkeypatch.setattr(main, "execute_active_auto_refresh", lambda _incident, decision, _decision_row, _source: decisions.append(decision) or {"id": "00000000-0000-0000-0000-000000000311", "state": "success_verified"})

    result = main.controlled_canary_run(*[CANARY_ARGS[index] for index in range(1, len(CANARY_ARGS), 2)], preflight_only=False, dry_run=False, confirmed=True, wait_seconds=1)
    assert result["status"] == "success"
    assert opened
    assert restored == ["00000000-0000-0000-0000-000000000304"]
    assert decisions[0]["provider_patch_cap"] == 1
    assert decisions[0]["router_apply_cap"] == 1


def test_phase5c0_canary_exception_restores_and_releases(monkeypatch):
    restored = []
    released = []
    monkeypatch.setattr(main, "controlled_canary_preflight", lambda *_args, **_kwargs: canary_ready_preflight())
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "open_canary_guardrails", lambda _context: {"id": "00000000-0000-0000-0000-000000000309"})
    monkeypatch.setattr(main, "execute_active_auto_refresh", lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("boom")))
    monkeypatch.setattr(main, "restore_safe_canary_guardrails", lambda channel_id: restored.append(channel_id))
    monkeypatch.setattr(main, "release_automation_lock", lambda scope_key: released.append(scope_key))

    with pytest.raises(RuntimeError):
        main.controlled_canary_run(*[CANARY_ARGS[index] for index in range(1, len(CANARY_ARGS), 2)], preflight_only=False, dry_run=False, confirmed=True, wait_seconds=1)
    assert restored == ["00000000-0000-0000-0000-000000000304"]
    assert released == ["router=00000000-0000-0000-0000-000000000303|channel=00000000-0000-0000-0000-000000000304|profile=00000000-0000-0000-0000-000000000305"]


def install_canary_preflight_dependencies(monkeypatch, secret_ready=True):
    monkeypatch.setattr(main, "exact_canary_scope_context", lambda *_args: (canary_context(), []))
    monkeypatch.setattr(main, "get_channel_policy", lambda *_args, **_kwargs: {"id": "policy", **main.WATCHDOG_POLICY_DEFAULTS})
    monkeypatch.setattr(main, "latest_successful_backup", lambda *_args, **_kwargs: {"id": "backup", "status": "success", "file_name": "snapshot"})
    monkeypatch.setattr(main, "canary_secret_storage_readiness", lambda _context: {"ready": secret_ready, "reason": None if secret_ready else "secret_storage_unavailable"})
    monkeypatch.setattr(main, "router_apply_readiness", lambda *_args, **_kwargs: {"enabled": True, "reasons": []})
    monkeypatch.setattr(main, "active_lock_for_scope", lambda _scope_key: None)
    monkeypatch.setattr(main, "running_action_for_scope", lambda _scope_key: None)
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: None)


def test_phase5c1_secret_readiness_initializes_before_decrypt(monkeypatch):
    calls = []
    monkeypatch.setattr(main, "initialize_secret_storage", lambda require_existing_key=True: calls.append("init") or {"ready": True})
    monkeypatch.setattr(main, "get_secret", lambda secret_id: calls.append(f"get:{secret_id}") or ("vless" + "://current" if secret_id.endswith("308") else "provider-key"))
    monkeypatch.setattr(main, "encrypt_secret", lambda raw: calls.append("encrypt") or f"encrypted:{raw}")
    monkeypatch.setattr(main, "decrypt_secret", lambda encrypted: calls.append("decrypt") or encrypted.removeprefix("encrypted:"))

    result = main.canary_secret_storage_readiness(canary_context())
    assert result["ready"] is True
    assert result["provider_credential_decrypt_probe"] == "pass"
    assert result["access_url_decrypt_probe"] == "pass"
    assert result["encryption_self_check"] == "pass"
    assert calls[0] == "init"
    assert calls.index("get:00000000-0000-0000-0000-000000000307") < calls.index("get:00000000-0000-0000-0000-000000000308")


def test_phase5c1_secret_storage_unavailable_blocks_before_active_window(monkeypatch):
    install_canary_preflight_dependencies(monkeypatch, secret_ready=False)
    monkeypatch.setattr(main, "open_canary_guardrails", lambda *_args, **_kwargs: pytest.fail("active window must not open without secret storage"))
    monkeypatch.setattr(main, "execute_active_auto_refresh", lambda *_args, **_kwargs: pytest.fail("provider refresh must not run without secret storage"))
    monkeypatch.setattr(main, "create_router_command", lambda *_args, **_kwargs: pytest.fail("router apply must not be queued without secret storage"))

    with pytest.raises(main.HTTPException) as exc:
        main.controlled_canary_run(*[CANARY_ARGS[index] for index in range(1, len(CANARY_ARGS), 2)], preflight_only=False, dry_run=False, confirmed=True)
    assert exc.value.status_code == 400
    assert "secret_storage_unavailable" in exc.value.detail["reasons"]


def test_phase5c1_missing_master_key_blocks_preflight(monkeypatch):
    monkeypatch.setattr(main, "initialize_secret_storage", lambda *_args, **_kwargs: (_ for _ in ()).throw(main.HTTPException(status_code=503, detail="secret_storage_unavailable")))
    result = main.canary_secret_storage_readiness(canary_context())
    assert result["ready"] is False
    assert result["reason"] == "secret_storage_unavailable"
    assert result["provider_credential_decrypt_probe"] == "not_run"


def test_phase5c1_invalid_master_key_blocks_preflight(monkeypatch):
    monkeypatch.setattr(main, "initialize_secret_storage", lambda *_args, **_kwargs: (_ for _ in ()).throw(main.HTTPException(status_code=503, detail="secret_storage_recovery_mode")))
    result = main.canary_secret_storage_readiness(canary_context())
    assert result["ready"] is False
    assert result["reason"] == "secret_storage_recovery_mode"
    assert result["provider_credential_decrypt_probe"] == "not_run"


def test_phase5c1_provider_credential_decrypt_failure_blocks_patch_and_apply(monkeypatch):
    monkeypatch.setattr(main, "initialize_secret_storage", lambda *_args, **_kwargs: {"ready": True})
    monkeypatch.setattr(main, "get_secret", lambda _secret_id: (_ for _ in ()).throw(main.HTTPException(status_code=503, detail="secret_decrypt_failed")))
    result = main.canary_secret_storage_readiness(canary_context())
    assert result["ready"] is False
    assert result["reason"] == "credential_decrypt_failed"
    assert result["access_url_decrypt_probe"] == "not_run"


def test_phase5c1_access_url_decrypt_failure_blocks_patch_and_apply(monkeypatch):
    def fake_get_secret(secret_id):
        if secret_id.endswith("307"):
            return "provider-key"
        raise main.HTTPException(status_code=503, detail="secret_decrypt_failed")

    monkeypatch.setattr(main, "initialize_secret_storage", lambda *_args, **_kwargs: {"ready": True})
    monkeypatch.setattr(main, "get_secret", fake_get_secret)
    result = main.canary_secret_storage_readiness(canary_context())
    assert result["ready"] is False
    assert result["provider_credential_decrypt_probe"] == "pass"
    assert result["reason"] == "access_url_decrypt_failed"


def test_phase5c1_access_url_encrypt_self_check_blocks_patch_and_apply(monkeypatch):
    monkeypatch.setattr(main, "initialize_secret_storage", lambda *_args, **_kwargs: {"ready": True})
    monkeypatch.setattr(main, "get_secret", lambda secret_id: "vless" + "://current" if secret_id.endswith("308") else "provider-key")
    monkeypatch.setattr(main, "encrypt_secret", lambda _raw: (_ for _ in ()).throw(main.HTTPException(status_code=503, detail="secret_storage_unavailable")))
    result = main.canary_secret_storage_readiness(canary_context())
    assert result["ready"] is False
    assert result["provider_credential_decrypt_probe"] == "pass"
    assert result["access_url_decrypt_probe"] == "pass"
    assert result["reason"] == "access_url_encrypt_failed"


def test_phase5c1_valid_secret_readiness_has_no_recovery_mode(monkeypatch):
    monkeypatch.setattr(main, "initialize_secret_storage", lambda *_args, **_kwargs: {"ready": True})
    monkeypatch.setattr(main, "get_secret", lambda secret_id: "vless" + "://current" if secret_id.endswith("308") else "provider-key")
    monkeypatch.setattr(main, "encrypt_secret", lambda raw: f"encrypted:{raw}")
    monkeypatch.setattr(main, "decrypt_secret", lambda encrypted: encrypted.removeprefix("encrypted:"))
    result = main.canary_secret_storage_readiness(canary_context())
    assert result["ready"] is True
    assert result["reason"] is None
    assert "secret_storage_recovery_mode" not in str(result)


def test_phase5c1_preflight_verifies_active_secret_storage_without_mutation(monkeypatch):
    install_canary_preflight_dependencies(monkeypatch, secret_ready=True)
    monkeypatch.setattr(main, "open_canary_guardrails", lambda *_args, **_kwargs: pytest.fail("preflight must not open active window"))
    monkeypatch.setattr(main, "execute_active_auto_refresh", lambda *_args, **_kwargs: pytest.fail("preflight must not execute provider refresh"))

    result = main.controlled_canary_preflight(*[CANARY_ARGS[index] for index in range(1, len(CANARY_ARGS), 2)])
    assert result["status"] == "ready"
    assert result["secret_storage"]["ready"] is True
    assert result["active_lock"] is None
    assert result["running_action"] is None


def normal_apply_context(**overrides):
    context = {
        "id": "00000000-0000-0000-0000-000000000401",
        "name": "device",
        "status": "podkop_running",
        "podkop_status": "podkop_running",
        "podkop_url_field": "podkop.main.proxy_string",
        "mixed_proxy_port": 2080,
        "internet_channel_id": "00000000-0000-0000-0000-000000000402",
        "internet_channel_code": "channel",
        "assigned_vpn_config_id": "00000000-0000-0000-0000-000000000403",
        "vpn_config_id": "00000000-0000-0000-0000-000000000403",
        "connection_url_secret_id": "00000000-0000-0000-0000-000000000404",
        "connection_url_masked": "vless://*** len=18",
        "config_version": 4,
        "last_healthcheck_status": "success_verified",
        "sing_box_status": "running",
        "agent_token_hash": "hash",
        "last_seen_at": main.now_utc(),
    }
    context.update(overrides)
    return context


def install_normal_apply_dependencies(monkeypatch, context=None, command_count=0, critical_count=0, stuck_locks=0):
    monkeypatch.setattr(main, "get_router_apply_context", lambda _router_id: context or normal_apply_context())
    monkeypatch.setattr(main, "backup_readiness_reasons", lambda _include_backup: ([], None))
    monkeypatch.setattr(main, "count_router_commands_in_progress", lambda _router_id: command_count)
    monkeypatch.setattr(main, "count_open_critical_incidents", lambda *_args: critical_count)
    monkeypatch.setattr(main, "count_stuck_automation_locks", lambda: stuck_locks)


def test_generic_queue_rejects_mutating_command(monkeypatch):
    app.dependency_overrides[main.require_admin] = lambda: {"id": "00000000-0000-0000-0000-000000000001", "email": "admin@example.com", "role": "admin"}
    monkeypatch.setattr(main, "create_router_command", lambda *_args, **_kwargs: pytest.fail("mutating generic queue must not create a command"))
    try:
        response = client.post(
            "/api/routers/00000000-0000-0000-0000-000000000401/queue-command",
            json={"command_type": "apply_connection_url", "payload": {"url_secret_id": "00000000-0000-0000-0000-000000000404"}},
        )
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 400
    assert response.json()["detail"] == "command_requires_dedicated_endpoint"


def test_normal_apply_readiness_blocks_stale_agent(monkeypatch):
    install_normal_apply_dependencies(monkeypatch, normal_apply_context(last_seen_at=datetime(2026, 1, 1, tzinfo=UTC)))
    result = main.router_apply_readiness("00000000-0000-0000-0000-000000000401", include_backup=False)
    assert result["enabled"] is False
    assert "vpn_agent_down" in result["reasons"]


def test_normal_apply_readiness_blocks_dirty_queue(monkeypatch):
    install_normal_apply_dependencies(monkeypatch, command_count=1)
    result = main.router_apply_readiness("00000000-0000-0000-0000-000000000401", include_backup=False)
    assert result["enabled"] is False
    assert "command_queue_dirty" in result["reasons"]


def test_normal_apply_readiness_blocks_critical_incident(monkeypatch):
    install_normal_apply_dependencies(monkeypatch, critical_count=1)
    result = main.router_apply_readiness("00000000-0000-0000-0000-000000000401", include_backup=False)
    assert result["enabled"] is False
    assert "critical_incident_open" in result["reasons"]


def test_command_delivery_blocks_url_secret_scope_mismatch(monkeypatch):
    monkeypatch.setattr(main, "get_router_apply_context", lambda _router_id: normal_apply_context(connection_url_secret_id="00000000-0000-0000-0000-000000000499"))
    monkeypatch.setattr(main, "get_secret", lambda _secret_id: pytest.fail("scope mismatch must block before decrypt"))
    command = {
        "id": "00000000-0000-0000-0000-000000000405",
        "command_type": "apply_connection_url",
        "payload_json": {"url_secret_id": "00000000-0000-0000-0000-000000000404", "vpn_config_id": "00000000-0000-0000-0000-000000000403"},
        "config_version": 4,
    }
    with pytest.raises(main.CommandDeliveryError) as exc:
        main.build_router_command_response_lines("00000000-0000-0000-0000-000000000401", normal_apply_context(), command)
    assert exc.value.reason == "url_secret_scope_mismatch"


def test_command_delivery_failure_marks_terminal(monkeypatch):
    calls = []
    monkeypatch.setattr(main, "execute", lambda sql, params=(): calls.append((sql, params)))
    main.fail_router_command_delivery("00000000-0000-0000-0000-000000000405", "url_secret_unavailable")
    assert calls
    assert "status = 'failed'" in calls[0][0]
    assert "finished_at = now()" in calls[0][0]
    assert calls[0][1][0] == "url_secret_unavailable"


def test_late_automation_command_result_ignored_for_terminal_action(monkeypatch):
    audits = []
    monkeypatch.setattr(
        main,
        "query_one",
        lambda _sql, _params=(): {
            "id": "00000000-0000-0000-0000-000000000501",
            "state": "push_failed",
            "finished_at": main.now_utc(),
            "push_command_id": "00000000-0000-0000-0000-000000000502",
            "internet_channel_id": "00000000-0000-0000-0000-000000000503",
            "vpn_config_id": "00000000-0000-0000-0000-000000000504",
        },
    )
    monkeypatch.setattr(main, "audit_log", lambda *args, **_kwargs: audits.append(args))
    monkeypatch.setattr(main, "append_automation_state", lambda *_args, **_kwargs: pytest.fail("terminal actions must not be rewritten"))
    main.handle_automation_command_result(
        {"id": "00000000-0000-0000-0000-000000000502", "internet_channel_id": "00000000-0000-0000-0000-000000000503", "payload_json": {"automation_action_id": "00000000-0000-0000-0000-000000000501"}},
        "00000000-0000-0000-0000-000000000401",
        "success_verified",
        {"status": "success_verified"},
        "success",
    )
    assert audits[0][0] == "automation_command_result_ignored"


def test_heartbeat_without_operational_status_preserves_router_status(monkeypatch):
    calls = []
    monkeypatch.setattr(main, "query_one", lambda _sql, _params=(): {"id": "router", "agent_token_hash": main.hash_token("token")})
    monkeypatch.setattr(main, "execute", lambda sql, params=(): calls.append((sql, params)))
    monkeypatch.setattr(main, "query_all", lambda _sql, _params=(): [])
    result = main.router_heartbeat({"router_id": "router", "agent_token": "token", "agent_version": "test"})
    assert result == {"status": "ok", "commands": []}
    assert "status = %s" not in calls[0][0]


def test_backup_probe_timeout_returns_failed_process(monkeypatch):
    def raise_timeout(*_args, **_kwargs):
        raise subprocess.TimeoutExpired(cmd=["rclone"], timeout=1)

    monkeypatch.setattr(main.subprocess, "run", raise_timeout)
    result = main.backup_probe_command(["rclone", "listremotes"], 1)
    assert result.returncode == 124
    assert "timed out" in result.stderr


def test_backup_repository_derives_from_configurable_remote(monkeypatch):
    monkeypatch.setattr(main.settings, "backup_restic_repository", "")
    monkeypatch.setattr(main.settings, "backup_rclone_remote", "example-remote:")
    monkeypatch.setattr(main.settings, "backup_restic_path", "edgelink-backups")
    repository = main.configured_backup_repository()
    assert repository == "rclone:example-remote:edgelink-backups"
    assert main.configured_backup_remote(repository) == "example-remote:"
    assert main.rclone_repository_path(repository) == "example-remote:edgelink-backups"


def test_critical_incident_resolution_requires_confirmation(monkeypatch):
    app.dependency_overrides[main.require_admin] = lambda: {"id": "00000000-0000-0000-0000-000000000001", "email": "admin@example.com", "role": "admin"}
    monkeypatch.setattr(main, "query_one", lambda _sql, _params=(): {"severity": "critical", "incident_type": "automation_rollback_failed"})
    monkeypatch.setattr(main, "execute_one", lambda *_args, **_kwargs: pytest.fail("critical incident must not close without confirmation"))
    try:
        response = client.post("/api/incidents/00000000-0000-0000-0000-000000000601/resolve", json={"reason": "test"})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 400
    assert response.json()["detail"] == "critical_incident_confirmation_required"


def test_cli_manual_refresh_push_preflights_before_provider_mutation(monkeypatch):
    monkeypatch.setattr(cli, "get_access_profile_refresh_context", lambda _profile_id: {"id": "00000000-0000-0000-0000-000000000403"})
    monkeypatch.setattr(cli, "router_bound_to_profile", lambda *_args: False)
    monkeypatch.setattr(cli, "provider_refresh_profile", lambda *_args: pytest.fail("provider refresh must not run before push preflight passes"))
    args = build_parser().parse_args([
        "automation-manual-refresh",
        "--profile-id",
        "00000000-0000-0000-0000-000000000403",
        "--push-to-router-id",
        "00000000-0000-0000-0000-000000000401",
        "--i-understand-this-can-change-customer-access",
    ])
    with pytest.raises(SystemExit) as exc:
        cli.automation_manual_refresh(args)
    assert exc.value.code == 1


def test_router_command_result_uses_authorization_header_and_strips_body_tokens(monkeypatch):
    router_id = "00000000-0000-0000-0000-000000000801"
    command_id = "00000000-0000-0000-0000-000000000802"
    token = "valid-router-token"
    executed = []
    audits = []
    handled = []

    def fake_query_one(sql, params=()):
        if "from routers" in sql:
            return {"id": router_id, "agent_token_hash": main.hash_token(token)}
        if "from commands" in sql:
            return {"id": command_id, "router_id": router_id, "command_type": "run_healthcheck", "payload_json": {}, "config_version": None}
        return None

    monkeypatch.setattr(main, "query_one", fake_query_one)
    monkeypatch.setattr(main, "execute", lambda sql, params=(): executed.append((sql, params)))
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: audits.append((args, kwargs)))
    monkeypatch.setattr(main, "handle_automation_command_result", lambda command, router, status, payload, command_status: handled.append(payload))

    response = client.post(
        "/api/router/command-result",
        data=(
            f"router_id={router_id}\n"
            f"command_id={command_id}\n"
            "status=success_verified\n"
            "event=router_healthcheck_success\n"
            "health_status=success_verified\n"
            "router_token=bad\n"
            "agent_token=bad2\n"
        ),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "text/plain"},
    )

    assert response.status_code == 200
    command_update = next((params for sql, params in executed if "update commands set" in sql), None)
    assert command_update is not None
    stored_result = json.loads(command_update[2])
    assert "router_token" not in stored_result
    assert "agent_token" not in stored_result
    assert "bad" not in json.dumps(stored_result)
    assert "bad2" not in json.dumps(stored_result)
    assert all("bad" not in str(item) and "bad2" not in str(item) for item in audits)
    assert handled


def test_router_incident_uses_authorization_header_and_strips_body_tokens(monkeypatch):
    router_id = "00000000-0000-0000-0000-000000000811"
    channel_id = "00000000-0000-0000-0000-000000000812"
    incident_id = "00000000-0000-0000-0000-000000000813"
    token = "valid-router-token"
    executed = []
    inserted = []
    audits = []

    def fake_query_one(sql, params=()):
        if "from routers" in sql:
            return {"id": router_id, "agent_token_hash": main.hash_token(token)}
        if "from incidents" in sql:
            return None
        return None

    def fake_execute_one(sql, params=()):
        inserted.append((sql, params))
        return {"id": incident_id, "router_id": router_id, "internet_channel_id": channel_id, "incident_type": "profile_path_failed", "details": json.loads(params[4])}

    monkeypatch.setattr(main, "query_one", fake_query_one)
    monkeypatch.setattr(main, "execute", lambda sql, params=(): executed.append((sql, params)))
    monkeypatch.setattr(main, "execute_one", fake_execute_one)
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: audits.append((args, kwargs)))
    monkeypatch.setattr(main, "get_channel_policy", lambda _channel_id, create=True: {**main.WATCHDOG_POLICY_DEFAULTS, "enabled": True, "mode": "dry_run", "fail_threshold_seconds": 30})
    monkeypatch.setattr(main, "evaluate_auto_refresh_decision", lambda incident, options=None: {"decision_mode": "dry_run", "actual_refresh_executed": False, "actual_push_executed": False})
    monkeypatch.setattr(main, "record_decision", lambda incident, decision, source: {"id": "decision"})
    monkeypatch.setattr(main, "execute_active_auto_refresh", lambda incident, decision, decision_row, source: None)
    monkeypatch.setattr(main, "create_incident_task", lambda incident, decision, source: None)

    response = client.post(
        "/api/router/incidents",
        data=(
            f"router_id={router_id}\n"
            f"internet_channel_id={channel_id}\n"
            "incident_type=profile_path_failed\n"
            "health_status=profile_path_failed\n"
            "failed_seconds=60\n"
            "consecutive_failures=3\n"
            "router_token=bad\n"
            "agent_token=bad2\n"
        ),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "text/plain"},
    )

    assert response.status_code == 200
    assert inserted
    details_json = inserted[0][1][4]
    last_event_json = inserted[0][1][6]
    router_state_params = "\n".join(str(params) for _sql, params in executed)
    assert "router_token" not in details_json
    assert "agent_token" not in details_json
    assert "router_token" not in last_event_json
    assert "agent_token" not in last_event_json
    assert "bad" not in details_json + last_event_json + router_state_params
    assert "bad2" not in details_json + last_event_json + router_state_params
    assert all("bad" not in str(item) and "bad2" not in str(item) for item in audits)


def test_create_enrollment_token_hashes_token_and_returns_plaintext_once(monkeypatch):
    app.dependency_overrides[main.require_user] = lambda: {"id": "00000000-0000-0000-0000-000000000901", "email": "admin@example.com", "role": "admin"}
    captured = {}
    audits = []

    def fake_execute_one(sql, params=()):
        captured["sql"] = sql
        captured["params"] = params
        return {
            "id": "00000000-0000-0000-0000-000000000902",
            "token_hash": params[0],
            "client_id": params[1],
            "site_id": params[2],
            "internet_channel_id": params[3],
            "router_name": params[4],
            "status": "pending",
            "expires_at": params[5],
            "max_uses": 1,
            "used_count": 0,
            "created_by": params[6],
            "notes": params[7],
        }

    monkeypatch.setattr(main.py_secrets, "token_urlsafe", lambda size: "sample-enrollment-token")
    monkeypatch.setattr(main, "execute_one", fake_execute_one)
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: audits.append((args, kwargs)))

    try:
        response = client.post(
            "/api/enrollment-tokens",
            json={"client_id": None, "site_id": None, "router_name": "Lab Router", "channel": "stable", "expires_in_hours": 2},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["token"] == "sample-enrollment-token"
    assert body["token_shown_once"] is True
    assert body["status"] == "pending"
    assert body["max_uses"] == 1
    assert "token_hash" not in body
    assert "--enrollment-token sample-enrollment-token" in body["command"]
    assert captured["params"][0] == main.hash_token("sample-enrollment-token")
    assert "sample-enrollment-token" not in json.dumps(audits, default=str)


def test_list_enrollment_tokens_does_not_return_plaintext_or_hash(monkeypatch):
    app.dependency_overrides[main.require_user] = lambda: {"id": "00000000-0000-0000-0000-000000000901", "email": "admin@example.com", "role": "admin"}
    monkeypatch.setattr(
        main,
        "query_all",
        lambda _sql: [
            {
                "id": "00000000-0000-0000-0000-000000000902",
                "router_name": "Lab Router",
                "status": "pending",
                "max_uses": 1,
                "used_count": 0,
            }
        ],
    )
    try:
        response = client.get("/api/enrollment-tokens")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    body = response.json()[0]
    assert "token" not in body
    assert "token_hash" not in body
    assert body["max_uses"] == 1


def test_router_enroll_rejects_invalid_or_used_token_without_logging_token(monkeypatch):
    audits = []
    queries = []
    failures = []
    monkeypatch.setattr(main, "query_one", lambda sql, params=(): queries.append((sql, params)) or None)
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: audits.append((args, kwargs)))
    monkeypatch.setattr(main, "execute", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(main, "enforce_enrollment_failure_limit", lambda token: None)
    monkeypatch.setattr(main, "record_enrollment_failure", lambda token: failures.append(token))

    response = client.post("/api/router/enroll", data="enrollment_token=bad-sample-token\nhostname=OpenWrt\n", headers={"Content-Type": "text/plain"})

    assert response.status_code == 401
    assert "status in ('pending', 'active')" in queries[0][0]
    assert "used_count" in queries[0][0]
    assert "expires_at > now()" in queries[0][0]
    assert failures == ["bad-sample-token"]
    assert "bad-sample-token" not in json.dumps(audits, default=str)


def test_enrollment_failure_rate_limit_uses_token_hash(monkeypatch):
    keys = []

    class FakeRedis:
        def get(self, key):
            keys.append(key)
            return "10"

    monkeypatch.setattr(main.redis, "from_url", lambda *args, **kwargs: FakeRedis())

    with pytest.raises(main.HTTPException) as exc:
        main.enforce_enrollment_failure_limit("bad-sample-token", limit=10)

    assert exc.value.status_code == 429
    assert keys
    assert keys[0].startswith("enrollment-fail:")
    assert "bad-sample-token" not in keys[0]


def test_router_enroll_returns_router_token_and_uses_outbound_cgnat_model(monkeypatch):
    router_id = "00000000-0000-0000-0000-000000000911"
    channel_id = "00000000-0000-0000-0000-000000000912"
    inserted = []
    executed = []
    audits = []

    monkeypatch.setattr(main.py_secrets, "token_urlsafe", lambda size: "sample-router-token")
    monkeypatch.setattr(main, "enforce_enrollment_failure_limit", lambda token: None)
    monkeypatch.setattr(main, "record_enrollment_failure", lambda token: pytest.fail("valid enrollment must not record a failure"))
    monkeypatch.setattr(
        main,
        "query_one",
        lambda _sql, _params=(): {
            "id": "00000000-0000-0000-0000-000000000913",
            "token_hash": main.hash_token("sample-enrollment-token"),
            "client_id": "00000000-0000-0000-0000-000000000914",
            "site_id": "00000000-0000-0000-0000-000000000915",
            "internet_channel_id": channel_id,
            "router_name": "Store Router",
            "status": "pending",
            "max_uses": 1,
            "used_count": 0,
        },
    )
    monkeypatch.setattr(main, "insert_row", lambda table, data: inserted.append((table, data)) or {"id": router_id, **data})
    monkeypatch.setattr(main, "execute", lambda sql, params=(): executed.append((sql, params)))
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: audits.append((args, kwargs)))

    response = client.post(
        "/api/router/enroll",
        data=(
            "enrollment_token=sample-enrollment-token\n"
            "hostname=OpenWrt\n"
            "has_podkop=1\n"
            "podkop_status=podkop_running\n"
            "architecture=aarch64_cortex-a53\n"
        ),
        headers={"Content-Type": "text/plain"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["router_id"] == router_id
    assert body["router_token"] == "sample-router-token"
    assert "agent_token" not in body
    assert body["polling_interval"] == 20
    assert body["feature_flags"]["outbound_command_polling"] is True
    assert body["feature_flags"]["inbound_ssh_required"] is False
    router_data = inserted[0][1]
    assert router_data["name"] == "Store Router"
    assert router_data["agent_token_hash"] == main.hash_token("sample-router-token")
    assert "management_ip" not in router_data
    assert not any("ssh" in key.lower() for key in router_data)
    assert any("used_count = coalesce" in sql for sql, _params in executed)
    assert "sample-router-token" not in json.dumps(audits, default=str)
    assert "sample-enrollment-token" not in json.dumps(audits, default=str)


def test_router_install_result_uses_authorization_header_and_strips_tokens(monkeypatch):
    router_id = "00000000-0000-0000-0000-000000000921"
    token = "valid-router-token"
    executed = []
    audits = []
    monkeypatch.setattr(main, "query_one", lambda _sql, _params=(): {"id": router_id, "agent_token_hash": main.hash_token(token)})
    monkeypatch.setattr(main, "execute", lambda sql, params=(): executed.append((sql, params)))
    monkeypatch.setattr(main, "audit_log", lambda *args, **kwargs: audits.append((args, kwargs)))

    response = client.post(
        "/api/router/install-result",
        data=(
            f"router_id={router_id}\n"
            "status=success_verified\n"
            "health_status=success_verified\n"
            "sing_box_status=running\n"
            "router_token=bad\n"
            "agent_token=bad2\n"
        ),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "text/plain"},
    )

    assert response.status_code == 200
    assert executed
    audit_json = json.dumps(audits, default=str)
    assert "router_token" not in audit_json
    assert "agent_token" not in audit_json
    assert "bad" not in audit_json
    assert "bad2" not in audit_json
