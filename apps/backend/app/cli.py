from __future__ import annotations

import argparse
import getpass
import os
import sys

from app.main import audit_log, execute, hash_password, invalidate_user_sessions, query_one, validate_password_strength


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
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
