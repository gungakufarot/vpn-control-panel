from __future__ import annotations

import argparse
import getpass
import json
import os
import sys

from fastapi import HTTPException

from app.main import (
    ACTIVE_AUTOMATION_CONFIRMATION,
    CANARY_BACKUP_MAX_AGE_SECONDS,
    audit_log,
    automation_scope_key,
    automation_status_for_channel,
    controlled_canary_run,
    create_router_command,
    evaluate_auto_refresh_decision,
    execute,
    get_access_profile_refresh_context,
    get_channel_policy,
    get_router_apply_context,
    hash_password,
    invalidate_user_sessions,
    provider_refresh_profile,
    queue_pending_recovery_apply,
    query_one,
    router_apply_readiness,
    router_bound_to_profile,
    sanitize_value,
    store_refreshed_access_profile,
    update_channel_policy,
    validate_password_strength,
)


def read_password_from_prompt() -> str:
    password = getpass.getpass("New password: ")
    repeat = getpass.getpass("Repeat new password: ")
    if password != repeat:
        print("error=password_repeat_mismatch", file=sys.stderr)
        raise SystemExit(2)
    return password


def reset_admin_password(args: argparse.Namespace) -> None:
    email = args.email.strip().lower()
    password = os.environ.get("NEW_ADMIN_PASSWORD") if args.from_env else read_password_from_prompt()
    if not password:
        print("error=password_missing", file=sys.stderr)
        raise SystemExit(2)
    errors = validate_password_strength(password)
    if errors:
        print("error=password_policy_failed " + ",".join(errors), file=sys.stderr)
        raise SystemExit(2)
    row = query_one("select id, email from users where lower(email) = lower(%s) and role = 'admin'", (email,))
    if not row:
        print("error=admin_not_found", file=sys.stderr)
        raise SystemExit(1)
    execute("update users set password_hash = %s, updated_at = now() where id = %s", (hash_password(password), row["id"]))
    invalidate_user_sessions(str(row["id"]))
    audit_log("admin_password_reset_cli", "user", str(row["id"]), {"email": row["email"]})
    print("status=ok")
    print(f"email={row['email']}")
    print("sessions_invalidated=true")


def change_admin_email(args: argparse.Namespace) -> None:
    old_email = args.old_email.strip().lower()
    new_email = args.new_email.strip().lower()
    if "@" not in new_email:
        print("error=new_email_invalid", file=sys.stderr)
        raise SystemExit(2)
    row = query_one("select id, email from users where lower(email) = lower(%s) and role = 'admin'", (old_email,))
    if not row:
        print("error=admin_not_found", file=sys.stderr)
        raise SystemExit(1)
    if not args.yes:
        confirmation = input(f"Change admin email from {old_email} to {new_email}? Type YES: ")
        if confirmation != "YES":
            print("status=cancelled")
            raise SystemExit(3)
    execute("update users set email = %s, updated_at = now() where id = %s", (new_email, row["id"]))
    invalidate_user_sessions(str(row["id"]))
    audit_log("admin_email_changed_cli", "user", str(row["id"]), {"old_email": old_email, "new_email": new_email})
    print("status=ok")
    print(f"old_email={old_email}")
    print(f"new_email={new_email}")
    print("sessions_invalidated=true")


def print_json(data: object) -> None:
    print(json.dumps(sanitize_value(data), ensure_ascii=False, indent=2, default=str))


def require_danger_flag(args: argparse.Namespace) -> None:
    if not getattr(args, "i_understand_this_can_change_customer_access", False):
        print(f"error=missing_confirmation_flag required=--{ACTIVE_AUTOMATION_CONFIRMATION}", file=sys.stderr)
        raise SystemExit(2)


def automation_show(args: argparse.Namespace) -> None:
    print_json(automation_status_for_channel(args.channel_id))


def automation_enable_dry_run(args: argparse.Namespace) -> None:
    get_channel_policy(args.channel_id)
    execute(
        "update channel_automation_policies set enabled = true, mode = 'dry_run', dry_run_only = true, global_automation_enabled = false, "
        "auto_refresh_allowed = false, auto_push_allowed = false, kill_switch_enabled = true, updated_at = now() where internet_channel_id = %s",
        (args.channel_id,),
    )
    audit_log("automation_dry_run_enabled_cli", "internet_channel", args.channel_id, {})
    print("status=ok")
    print("mode=dry_run")


def automation_disable(args: argparse.Namespace) -> None:
    get_channel_policy(args.channel_id)
    execute(
        "update channel_automation_policies set enabled = false, mode = 'dry_run', dry_run_only = true, global_automation_enabled = false, "
        "auto_refresh_allowed = false, auto_push_allowed = false, kill_switch_enabled = true, updated_at = now() where internet_channel_id = %s",
        (args.channel_id,),
    )
    audit_log("automation_disabled_cli", "internet_channel", args.channel_id, {})
    print("status=ok")
    print("automation_enabled=false")


def automation_kill_switch(args: argparse.Namespace) -> None:
    if args.off:
        require_danger_flag(args)
        if not getattr(args, "disable_kill_switch", False):
            print("error=missing_disable_kill_switch_flag required=--disable-kill-switch", file=sys.stderr)
            raise SystemExit(2)
    get_channel_policy(args.channel_id)
    enabled = not args.off
    execute("update channel_automation_policies set kill_switch_enabled = %s, updated_at = now() where internet_channel_id = %s", (enabled, args.channel_id))
    audit_log("automation_kill_switch_cli", "internet_channel", args.channel_id, {"kill_switch_enabled": enabled})
    print("status=ok")
    print(f"kill_switch_enabled={str(enabled).lower()}")


def automation_allow_scope(args: argparse.Namespace) -> None:
    require_danger_flag(args)
    get_channel_policy(args.channel_id)
    execute(
        "update channel_automation_policies set allowed_client_ids = %s, allowed_site_ids = %s, allowed_router_ids = %s, "
        "allowed_channel_ids = %s, allowed_profile_ids = %s, updated_at = now() where internet_channel_id = %s",
        ([args.client_id], [args.site_id], [args.router_id], [args.channel_id], [args.profile_id], args.channel_id),
    )
    audit_log("automation_scope_allowlisted_cli", "internet_channel", args.channel_id, {"client_id": args.client_id, "site_id": args.site_id, "router_id": args.router_id, "profile_id": args.profile_id})
    print("status=ok")
    print(f"scope_key={automation_scope_key(args.router_id, args.channel_id, args.profile_id)}")


def automation_configure_active(args: argparse.Namespace) -> None:
    require_danger_flag(args)
    user = {"id": None}
    request = type("CliRequest", (), {"client": None})()
    payload = {
        "enabled": True,
        "mode": "active",
        "global_automation_enabled": True,
        "auto_refresh_allowed": True,
        "auto_push_allowed": bool(args.allow_push),
        "dry_run_only": False,
        "kill_switch_enabled": not bool(args.disable_kill_switch),
        "confirm_dangerous_change": ACTIVE_AUTOMATION_CONFIRMATION,
    }
    row = update_channel_policy(args.channel_id, payload, user, request)
    print_json({"status": "ok", "policy": row})


def automation_counters(args: argparse.Namespace) -> None:
    status = automation_status_for_channel(args.channel_id)
    print_json({"dry_run_counters": status.get("dry_run_counters"), "active_counters": status.get("active_counters"), "active_lock": status.get("active_lock")})


def automation_clear_stale_lock(args: argparse.Namespace) -> None:
    scope_key = automation_scope_key(args.router_id, args.channel_id, args.profile_id)
    execute("delete from automation_locks where scope_key = %s and expires_at < now()", (scope_key,))
    audit_log("automation_stale_lock_cleared_cli", "internet_channel", args.channel_id, {"scope_key": scope_key})
    print("status=ok")
    print(f"scope_key={scope_key}")


def automation_reset_active_counters(args: argparse.Namespace) -> None:
    require_danger_flag(args)
    scope_key = automation_scope_key(args.router_id, args.channel_id, args.profile_id)
    execute(
        "insert into automation_counter_resets(scope_key, router_id, internet_channel_id, vpn_config_id, reason, created_by) values (%s, %s, %s, %s, %s, 'cli')",
        (scope_key, args.router_id, args.channel_id, args.profile_id, args.reason or "cli_reset"),
    )
    audit_log("automation_active_counters_reset_cli", "internet_channel", args.channel_id, {"scope_key": scope_key, "reason": args.reason or "cli_reset"})
    print("status=ok")
    print(f"scope_key={scope_key}")


def automation_eligibility(args: argparse.Namespace) -> None:
    incident = {
        "id": None,
        "incident_type": args.health_status,
        "internet_channel_id": args.channel_id,
        "router_id": args.router_id,
        "source": "cli",
    }
    print_json(evaluate_auto_refresh_decision(incident, {"source": "cli", "ignore_cooldown": args.ignore_cooldown}))


def automation_simulate_active(args: argparse.Namespace) -> None:
    incident = {
        "id": None,
        "incident_type": args.health_status,
        "internet_channel_id": args.channel_id,
        "router_id": args.router_id,
        "source": "simulation",
    }
    print_json(evaluate_auto_refresh_decision(incident, {"source": "simulation", "is_simulation": True, "ignore_cooldown": args.ignore_cooldown}))


def automation_manual_refresh(args: argparse.Namespace) -> None:
    require_danger_flag(args)
    profile = get_access_profile_refresh_context(args.profile_id)
    push_context = None
    if args.push_to_router_id:
        if not router_bound_to_profile(args.push_to_router_id, args.profile_id):
            print_json({"status": "blocked", "reasons": ["device_not_bound_to_profile_channel"]})
            raise SystemExit(1)
        readiness = router_apply_readiness(args.push_to_router_id)
        if not readiness["enabled"]:
            print_json({"status": "blocked", "reasons": readiness["reasons"]})
            raise SystemExit(1)
        push_context = get_router_apply_context(args.push_to_router_id)
    refreshed, status_code = provider_refresh_profile(profile)
    updated = store_refreshed_access_profile(profile, refreshed, status_code)
    command = None
    if args.push_to_router_id:
        command = create_router_command(
            args.push_to_router_id,
            "apply_connection_url",
            {
                "podkop_url_field": push_context.get("podkop_url_field"),
                "mixed_proxy_port": int(push_context.get("mixed_proxy_port") or 2080),
                "url_secret_id": str(updated.get("connection_url_secret_id")),
                "rollback_on_fail": True,
                "vpn_config_id": args.profile_id,
                "manual_refresh_profile_id": args.profile_id,
                "masked_vpn_url": updated.get("connection_url_masked"),
                "config_version": updated.get("config_version"),
            },
            push_context.get("internet_channel_id"),
            updated.get("config_version"),
        )
    audit_log("automation_manual_refresh_cli", "vpn_config", args.profile_id, {"provider_status_code": status_code, "new_config_version": updated.get("config_version"), "push_command_id": str(command["id"]) if command else None})
    print_json({"status": "ok", "provider_status_code": status_code, "profile": updated, "push_command": command})


def automation_apply_pending_recovery(args: argparse.Namespace) -> None:
    require_danger_flag(args)
    try:
        result = queue_pending_recovery_apply(
            args.client_id,
            args.site_id,
            args.router_id,
            args.channel_id,
            args.profile_id,
            args.provider_credential_id,
            args.config_version,
        )
    except HTTPException as exc:
        print_json({"status": "blocked", "detail": exc.detail})
        raise SystemExit(1 if exc.status_code >= 500 else 2) from exc
    print_json(result)


def automation_canary_run(args: argparse.Namespace) -> None:
    if args.execute_active:
        require_danger_flag(args)
    try:
        result = controlled_canary_run(
            args.client_id,
            args.site_id,
            args.router_id,
            args.channel_id,
            args.profile_id,
            args.provider_credential_id,
            preflight_only=not args.execute_active and not args.dry_run,
            dry_run=not args.execute_active,
            confirmed=bool(args.i_understand_this_can_change_customer_access),
            wait_seconds=args.wait_seconds,
            max_backup_age_seconds=args.backup_max_age_seconds,
        )
    except HTTPException as exc:
        print_json({"status": "error", "detail": exc.detail})
        raise SystemExit(1 if exc.status_code >= 500 else 2) from exc
    print_json(result)
    if result.get("status") not in {"ready", "success"}:
        raise SystemExit(1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    subparsers = parser.add_subparsers(dest="command", required=True)

    reset = subparsers.add_parser("reset-admin-password")
    reset.add_argument("--email", required=True)
    reset.add_argument("--from-env", action="store_true")
    reset.set_defaults(func=reset_admin_password)

    change_email = subparsers.add_parser("change-admin-email")
    change_email.add_argument("--old-email", required=True)
    change_email.add_argument("--new-email", required=True)
    change_email.add_argument("--yes", action="store_true")
    change_email.set_defaults(func=change_admin_email)

    show = subparsers.add_parser("automation-show", description="Read-only scoped automation status. Does not print secrets.")
    show.add_argument("--channel-id", required=True)
    show.set_defaults(func=automation_show)

    dry_run = subparsers.add_parser("automation-enable-dry-run", description="Enable safe dry-run monitoring only; active actions remain disabled.")
    dry_run.add_argument("--channel-id", required=True)
    dry_run.set_defaults(func=automation_enable_dry_run)

    disable = subparsers.add_parser("automation-disable", description="Disable automation and engage safe defaults.")
    disable.add_argument("--channel-id", required=True)
    disable.set_defaults(func=automation_disable)

    kill = subparsers.add_parser("automation-kill-switch", description="Engage or, with explicit dangerous scoped confirmation, disable the automation stop switch.")
    kill.add_argument("--channel-id", required=True)
    kill_group = kill.add_mutually_exclusive_group(required=True)
    kill_group.add_argument("--on", action="store_true")
    kill_group.add_argument("--off", action="store_true")
    kill.add_argument("--disable-kill-switch", action="store_true", help="Required with --off; dangerous because it can permit active customer-impacting actions.")
    kill.add_argument(f"--{ACTIVE_AUTOMATION_CONFIRMATION}", dest="i_understand_this_can_change_customer_access", action="store_true")
    kill.set_defaults(func=automation_kill_switch)

    allow_scope = subparsers.add_parser("automation-allow-scope", description="Dangerous scoped allowlist update for exactly one client/site/device/channel/profile.")
    allow_scope.add_argument("--channel-id", required=True)
    allow_scope.add_argument("--client-id", required=True)
    allow_scope.add_argument("--site-id", required=True)
    allow_scope.add_argument("--router-id", required=True)
    allow_scope.add_argument("--profile-id", required=True)
    allow_scope.add_argument(f"--{ACTIVE_AUTOMATION_CONFIRMATION}", dest="i_understand_this_can_change_customer_access", action="store_true")
    allow_scope.set_defaults(func=automation_allow_scope)

    active = subparsers.add_parser("automation-configure-active", description="Dangerous scoped active metadata configuration; keeps stop switch on unless --disable-kill-switch is also passed.")
    active.add_argument("--channel-id", required=True)
    active.add_argument("--allow-push", action="store_true")
    active.add_argument("--disable-kill-switch", action="store_true")
    active.add_argument(f"--{ACTIVE_AUTOMATION_CONFIRMATION}", dest="i_understand_this_can_change_customer_access", action="store_true")
    active.set_defaults(func=automation_configure_active)

    counters = subparsers.add_parser("automation-counters", description="Read-only scoped dry-run and active counters.")
    counters.add_argument("--channel-id", required=True)
    counters.set_defaults(func=automation_counters)

    clear_lock = subparsers.add_parser("automation-clear-stale-lock", description="Clear only expired scoped active locks; does not remove live locks.")
    clear_lock.add_argument("--channel-id", required=True)
    clear_lock.add_argument("--router-id", required=True)
    clear_lock.add_argument("--profile-id", required=True)
    clear_lock.set_defaults(func=automation_clear_stale_lock)

    reset_counters = subparsers.add_parser("automation-reset-active-counters", description="Dangerous scoped active counter reset marker; preserves action and audit history.")
    reset_counters.add_argument("--channel-id", required=True)
    reset_counters.add_argument("--router-id", required=True)
    reset_counters.add_argument("--profile-id", required=True)
    reset_counters.add_argument("--reason")
    reset_counters.add_argument(f"--{ACTIVE_AUTOMATION_CONFIRMATION}", dest="i_understand_this_can_change_customer_access", action="store_true")
    reset_counters.set_defaults(func=automation_reset_active_counters)

    eligibility = subparsers.add_parser("automation-eligibility", description="Read-only scoped eligibility check; does not call provider or push.")
    eligibility.add_argument("--channel-id", required=True)
    eligibility.add_argument("--router-id", required=True)
    eligibility.add_argument("--health-status", default="profile_path_failed")
    eligibility.add_argument("--ignore-cooldown", action="store_true")
    eligibility.set_defaults(func=automation_eligibility)

    simulate = subparsers.add_parser("automation-simulate-active", description="Read-only simulation; does not call provider or push.")
    simulate.add_argument("--channel-id", required=True)
    simulate.add_argument("--router-id", required=True)
    simulate.add_argument("--health-status", default="profile_path_failed")
    simulate.add_argument("--ignore-cooldown", action="store_true")
    simulate.set_defaults(func=automation_simulate_active)

    manual = subparsers.add_parser("automation-manual-refresh", description="Dangerous confirmed manual provider refresh and optional scoped push.")
    manual.add_argument("--profile-id", required=True)
    manual.add_argument("--push-to-router-id")
    manual.add_argument(f"--{ACTIVE_AUTOMATION_CONFIRMATION}", dest="i_understand_this_can_change_customer_access", action="store_true")
    manual.set_defaults(func=automation_manual_refresh)

    pending_apply = subparsers.add_parser("automation-apply-pending-recovery", description="Dangerous confirmed exact-scope apply of an already-created pending profile version. Does not call provider refresh.")
    pending_apply.add_argument("--client-id", required=True)
    pending_apply.add_argument("--site-id", required=True)
    pending_apply.add_argument("--router-id", required=True)
    pending_apply.add_argument("--channel-id", required=True)
    pending_apply.add_argument("--profile-id", required=True)
    pending_apply.add_argument("--provider-credential-id", required=True)
    pending_apply.add_argument("--config-version", required=True, type=int)
    pending_apply.add_argument(f"--{ACTIVE_AUTOMATION_CONFIRMATION}", dest="i_understand_this_can_change_customer_access", action="store_true")
    pending_apply.set_defaults(func=automation_apply_pending_recovery)

    canary = subparsers.add_parser("automation-canary-run", description="Explicit one-shot controlled canary runner. Safe default is preflight-only; active execution requires scoped confirmation.")
    canary.add_argument("--client-id", required=True)
    canary.add_argument("--site-id", required=True)
    canary.add_argument("--router-id", required=True)
    canary.add_argument("--channel-id", required=True)
    canary.add_argument("--profile-id", required=True)
    canary.add_argument("--provider-credential-id", required=True)
    canary_mode = canary.add_mutually_exclusive_group()
    canary_mode.add_argument("--dry-run", action="store_true", help="Run all preflight checks and print the planned caps without provider or router mutation.")
    canary_mode.add_argument("--execute-active", action="store_true", help="Dangerous: perform exactly one provider refresh and queue at most one router apply command.")
    canary.add_argument("--wait-seconds", type=int, default=900)
    canary.add_argument("--backup-max-age-seconds", type=int, default=CANARY_BACKUP_MAX_AGE_SECONDS)
    canary.add_argument(f"--{ACTIVE_AUTOMATION_CONFIRMATION}", dest="i_understand_this_can_change_customer_access", action="store_true")
    canary.set_defaults(func=automation_canary_run)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
