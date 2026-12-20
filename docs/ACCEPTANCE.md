# Recommended first-run Windows acceptance checklist

Use a disposable Windows 11 x64 VM and a clean profile. Do not test on your primary data. Save screenshots/logs and exact package SHA-256 for each checked item. A green CI run alone is insufficient to establish complete portability. Main workflow publishing does not enforce manual acceptance or require an accepted fingerprint in b1r7; complete these checks before relying on the package or distributing it publicly. The separate installer-only acceptance checkbox is retained. Keep failed runs and previous releases unchanged.

## Native (manual acceptance)

- [ ] On a fresh v2.5.3 profile leave the developer API off. Verify second launch activates the original window and no new lock, port or token file appears. Repeat after moving the closed directory.
- [ ] If you use the developer API, test only in a disposable profile. Confirm the token and active port file stay under `User/machine`. Disable the API and check that the advertised port file disappears. A token can remain. Never print or share it.
- [ ] Repeat with a copy of the closed v2.5.2 profile. Leave any legacy files untouched. Check search and settings after restarting and keep the original data for rollback.
- [ ] Workflow with NATIVE succeeds (publish=false for test artifacts; true for direct publication); source commit, version, binary and source hashes recorded.
- [ ] Start Wox.exe; open launcher, change hotkey/theme, install a trusted plugin; test search, notes and settings; exit through tray and verify all related processes end.
- [ ] Inspect User/profile and User/machine. Settings, DB, cache, logs, runtime/host files and index are present as applicable. No unexpected changes to existing host `.wox`, registry file associations, startup or scheduled tasks.
- [ ] Use Process Monitor with process-tree filters; check file creation, registry and child processes. Review any writes beyond package, including temp, credentials, downloaded runtimes and plugin paths. Never remove unrelated data. If persistent writes occur, identify precise owned paths and add source-level fixes or documented limitations before production.
- [ ] Create a file, an empty directory and a nested empty directory tree in User. Restart, verify settings and content; test an abnormal exit on a disposable copy and verify DB recovery and no loss. Do not pull removable storage while running.
- [ ] Move closed folder to a path with spaces and then another drive letter. Confirm DB, settings, plugin state, file search and empty directories persist. Reconfigure absolute paths where needed; rebuild stale machine-specific index.
- [ ] Start twice; verify native instance forwarding. Test simultaneous standard host Wox and independent package without corrupting either; hotkey conflicts may require reconfiguration. Test separate portable copies only with separate data directories; do not share live DB.
- [ ] Verify upstream auto-update cannot replace modified executable. Test actual app exit, not just forced termination.
- [ ] Test ordinary indexing without service; verify indexed folder results. Optional Fast Indexing: snapshot services, approve admin install only if required, inspect image path and permissions, verify service coexistence, test removal through supported UI, then move folder. Do not enable if unsafe or unsigned service blocked.
- [ ] Backup entire User, test update to new package in new directory and rollback with matching snapshot. Verify empty directories, notes, plugin settings, DB, old binary untouched. No irreversible data migration without backup.
- [ ] Review dependency redistribution terms and complete corresponding-source assets. Review unsigned binary alerts; no bypass.

## PortableApps (only when PORTABLEAPPS or BOTH selected)
- [ ] Run custom-nsis and official separately; both generate one selected installer, matching WoxPortable.vl ID, launcher and payload. Verify authentic upstream icon and root help.html. Review shared provenance JSON and SHA-256.
- [ ] Check official PortableApps catalog and updater data, record current Platform version and official support status (unverified initially). Install both editions separately in disposable Platform folders; menu displays Wox Portable (VL), launches WoxPortable.exe. Check updater does not try to replace this package; unrelated official apps remain eligible. If an official Wox package exists, test coexistence. Do not disable updater.
- [ ] Run actual installers (clean install, reinstall, upgrade) with nonempty Data/User and empty directory tree; confirm settings and DB survive. Verify old app-owned binaries removed/replaced safely; no unrelated host or user files touched. Confirm exact folder and appinfo identity survive both engines.
- [ ] Test relocation, child processes, CLI forwarding, exit, crash and restart as above. Test help preservation and official missing-help preflight on throwaway staging, not production.
- [ ] Test installer-only with prior accepted production ZIP, verify checksums, source record, engine, install and upgrade. Wrong hash and wrong AppID must fail.
- [ ] If migrating a legacy independent package, verify ownership; copy backed-up data to new root, preserve old package until acceptance. Never alter official package automatically.

## Known-good record (fill after real tests)

| Field | Initial state |
|---|---|
| Builder revision | b1r7 |
| Upstream tag / commit | v2.5.3 / d314a84e31496f60421b9d1ac1806409d75e3b02 (Windows execution pending) |
| Mode / engine | NATIVE default; PAF experimental |
| GitHub run URL | Pending |
| Test fingerprint / package digest | Pending |
| Tool versions / patched tree | Pending |
| Actual startup, graceful exit, relocation | Pending |
| Real installation and update, updater isolation | Pending / NATIVE not applicable |
| GPL corresponding-source review | Pending |
| Acceptance owner/date | Pending |

## Local validation evidence, 4 December 2026

- b1r1 Windows run 127772299318: 9 of 10 tests passed; ZIP traversal test failed before upstream retrieval.
- b1r2: 12 Python regression tests passed locally on Linux, including raw malformed ZIP names, simulated Windows separator normalization, duplicate paths and symlinks. Windows run 127791038590 confirmed all 12 tests passed, then failed during Node toolchain discovery.
- b1r3: 21 tests passed locally (12 retained and 9 YAML parser regressions using a reduced fixture derived from the public v2.5.1 Windows workflow). Covers ordering, comments, inline YAML, CRLF, numeric versions, duplicate declarations and contract rejection. Exact checkout from failed run unavailable; Windows run 127808789196 confirmed all 21 tests and toolchain resolution passed, then stopped at the production review gate before compilation.
- Python syntax compilation passed.
- Both workflow files parsed as YAML and include manual dispatch. This is not GitHub Actions schema/runtime verification.
- Go launcher cross-compiled to Windows x64 GUI PE32+ on Linux; icon embedding and real execution not tested here. No compiled launcher is shipped in the builder ZIP.
- Full upstream source checkout, Windows build, runtime, service, installer compilation and Platform updater testing not executed in preparation environment. No successful end-to-end Windows run or production readiness claimed.

- b1r4: main workflow review gate and accepted fingerprint input removed; automatic fingerprint and validation/publishing order retained. See the workflow regression tests and local validation report for current results. Windows run 127824254766 passed all 27 tests, compiled Wox and its file index service, and completed staging; smoke harness failed before Wox launch.

- b1r5: local profile variable renamed, early PowerShell setup preflight added, registry missing-key handling corrected, no-package staging rejected and synthetic smoke logs retained on failure. See `VALIDATION-b1r5.md`. User subsequently confirmed b1r5 native operation and application directory containment except service.

- b1r6: see `VALIDATION-b1r6.md`. User confirmed v2.5.2 native operation. For that version only, test fresh lock and control token under `User/machine`, sandboxed plugins, relocated profiles, index and Notes migration on a backed-up copy.

- b1r7 adds the Windows pipe and opt-in API checks. See [the validation report](VALIDATION-b1r7.md) for the scope of local testing.
