# Public Release Plan

The current operational repository must remain private until a separate public branch or repository is built from reviewed sanitized content.

Plan:

1. Keep the current private repository private.
2. Keep real deployment history only in the private repository.
3. Future public repository name: `edgelink-manager`.
4. Create the public repository from a clean sanitized export, not by changing current repository visibility.
5. Do not include old git history in the public repository.
6. Public repository may honestly describe OpenWrt, Podkop, sing-box, router agents, and proxy profile delivery.
7. Private repository keeps deployment secrets, private identifiers, private operational logs, and provider-specific credentials.

Before any public export:

- Run a secret scan.
- Run frontend bundle text scan.
- Remove private provider account names, real domains, real IPs, and private IDs from public docs.
- Keep real deployment domains, tokens, and operational accounts out of public examples.
