# Adapter Interfaces

Public vocabulary:

- Provider
- Access Profile
- Device
- Channel
- Link Health

ProviderAdapter:

```text
test()
sync_locations()
sync_profiles()
refresh_profile()
```

DeviceAdapter:

```text
audit()
healthcheck()
apply_profile()
rollback()
```

The current private deployment may contain real provider and device internals. A future public export should keep only generic interfaces and mock adapters.
