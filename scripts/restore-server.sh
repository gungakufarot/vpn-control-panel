#!/usr/bin/env bash
set -euo pipefail

printf 'Restore is intentionally manual in Phase 1.\n'
printf 'Document the target backup, stop the stack, restore PostgreSQL, then restart and verify /health.\n'
printf 'See docs/disaster-recovery.md for the planned restore flow.\n'
