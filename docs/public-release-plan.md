# Public Release Plan

The current repository must remain private.

Plan:

1. Keep the current private repository private.
2. Keep real deployment history only in the private repository.
3. Future public repository name: `edgelink-manager`.
4. Create the public repository from a clean sanitized export, not by changing current repository visibility.
5. Do not include old git history in the public repository.
6. Public repository should contain generic core, neutral UI, generic provider interfaces, mock provider, mock device, and neutral OpenWrt bootstrap.
7. Private repository keeps real provider adapters, real device connector internals, deployment secrets, and provider-specific operational docs.

Before any public export:

- Run a secret scan.
- Run frontend bundle text scan.
- Remove provider-specific implementation names from public docs.
- Keep real deployment domains, tokens, and operational accounts out of public examples.
