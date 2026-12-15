# b1r6 validation — 15 December 2026

## Evidence
- User previously confirmed b1r5 native application operation and file/folder containment except the service.
- Uploaded run 133695787424 resolved v2.5.2 / eb94fc25e73f3f5b8f08eaa2873ff05ebcb42c00, passed earlier steps and stopped at `PORTABILITY_CONTRACT_CHANGED: location initialization: expected 1 match, got 0`. No new app compiled or executed in that run.
- Reviewed tagged GitHub source: util/location.go, main.go, privacy/privacy.go, updater/updater.go, util/deeplink_windows.go and official installation guide. Upstream still uses host `.wox` for machine data.
- 43 local Python tests passed (33 retained, 10 new). Reduced resolver fixture tests cover early path delegation, preserved overrides, CRLF, idempotence, unknown and partial contracts, pre-write failure, diagnostics, and smoke control-file contract.
- Compiled a reduced Go resolver fixture on Linux with standard library only; ran it from native, relocated path containing spaces, and optional PortableApps-style directory. Verified all four reported paths and unchanged synthetic host sentinel. This fixture reports paths, not real Wox writes. gofmt idempotence checked on fixture.
- Both workflows parse as YAML; Python syntax and builder ZIP integrity checked. Full upstream source checkout unavailable due to network access; Windows build, PowerShell execution, actual storage writes, migration, service, optional installers, third-party plugin behavior and release publishing not tested for b1r6.

## Update procedure
Back up the entire old portable User directory while Wox is shut down. Keep v2.5.1/b1r5 executable and its matching backup for rollback; new DB or Notes migration may not be reversible. Test v2.5.2 in a separate directory with a COPY of User before replacing a live installation. Never overwrite the backup or delete host `.wox`. If fast-index service needs refresh, use the application-supported service controls. No automatic host service changes by builder.

## Sources
- https://github.com/Wox-launcher/Wox/releases/tag/v2.5.2
- https://github.com/Wox-launcher/Wox/blob/v2.5.2/wox.core/util/location.go
- https://github.com/Wox-launcher/Wox/blob/v2.5.2/wox.core/main.go
- https://www.woxlauncher.com/guide/installation.html
