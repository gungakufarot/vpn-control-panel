#!/bin/sh
set -eu

echo "EdgeLink Device Bootstrap"

if [ -z "${INSTALL_URL:-}" ]; then
  echo "Set INSTALL_URL to the one-time setup link."
  exit 1
fi

if command -v curl >/dev/null 2>&1; then
  sh -c "$(curl -fsS --max-time 30 "$INSTALL_URL")"
  exit $?
fi

if command -v wget >/dev/null 2>&1; then
  sh -c "$(wget -qO- -T 30 "$INSTALL_URL")"
  exit $?
fi

echo "curl or wget is required."
exit 1
