#!/usr/bin/env bash
set -euo pipefail

printf 'public_export_mode=dry_run\n'
printf 'source_repo=current_private_repo\n'
printf 'target_repo_name=edgelink-manager\n'
printf 'actions:\n'
printf -- '- create clean export without git history\n'
printf -- '- include generic core, neutral UI, mock provider, mock device\n'
printf -- '- exclude deployment secrets and private provider/device adapters\n'
printf -- '- run secret and terminology scan before publish\n'
