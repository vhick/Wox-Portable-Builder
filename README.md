# Wox Portable Builder (VL) — b1r7

## Retry the Wox 2.5.3 update

1. Copy this kit into your existing **builder repository**. Include the hidden `.github` folder. Leave `.git` and your installed Wox folder alone.
2. In GitHub Desktop review the changes, commit and push. On GitHub start a **new** run of **Build Wox Portable** from the updated branch. Re-running the old failed job uses its original commit.
3. Choose **NATIVE**, enter `v2.5.3` for the exact stable tag and leave **Force** and **Publish production release** unchecked for this test. The installer choice has no effect in NATIVE mode. Later, leave the tag blank for stable discovery.
4. Check the log for `Wox startup model: windows-pipe` and successful Windows validation. Download the test artifact and extract the Native ZIP inside it to a separate directory. If a step fails, keep the full Actions logs and the separate `Wox-build-diagnostics` artifact. Review logs for sensitive information before sharing. Never upload your User folder or any control token.
5. Exit Wox completely and keep a backup of the old folder. Copy the entire closed `User` folder to the fresh build before first use. Check settings, search, plugins and second launch. Keep the previous version and its matching profile together for rollback. For a production release start a new run with publishing selected after testing.

Wox 2.5.3 uses a Windows named pipe for second launches and only needs a developer token when the local API is enabled. b1r7 checks the new structure and keeps the earlier startup checks for older releases. Wox still uses the host home directory for machine files by default. This builder retains `User/profile` and `User/machine`. The optional NTFS service is unchanged. See [the validation report](docs/VALIDATION-b1r7.md).

## Revision history

Revision b1r6 supports both the previous inline home lookup and the shared machine resolver introduced in v2.5.2. The official release still uses host `.wox` for machine data. Both profile and machine roots remain executable-relative; the early lock and control-token resolver is redirected too. Unknown source contracts remain fatal. Failure artifacts now capture original patch-target sources. Windows smoke testing requires fresh control files when the shared resolver is present. See `docs/VALIDATION-b1r6.md`.

Revision b1r5 fixes the PowerShell automatic variable conflict in the Windows smoke harness by renaming the local profile variable to `$smokeProfile` while preserving `$env:HOME`. An early preflight runs the same profile and registry setup before compilation. Missing registry keys no longer leave a spurious native exit code. Empty staging is rejected, and failure diagnostics include available application logs from synthetic test directories. Full startup validation remains mandatory.

Revision b1r4 removes the main workflow’s manual fingerprint input and pre-build production review gate. Publishing remains off by default; selecting publish=true now runs the normal build and publishes only after successful automated validation and publisher dry-run, without a second compilation or manually copied fingerprint. Automatic fingerprints remain in release identity and duplicate detection. The separate installer-only acceptance checkbox remains unchanged. Manual Windows acceptance and license review are still recommended before public distribution; see the checklist for unverified functionality.

Revision b1r3 fixes upstream toolchain discovery after Windows run 127791038590 passed all 12 b1r2 tests but failed to read Node's declaration. The structured YAML parser replaces formatting-sensitive regexes, validates the Windows job and rejects ambiguous or dynamic inputs. PyYAML 6.0.3 is pinned and installed before tests. Failure artifacts now include the upstream workflow and source identity. All b1r2 ZIP safety fixes remain intact. The exact trigger for the old regex failure is not known because the original checkout was not in the log. No source portability or shared-action changes.

Independent Windows x64 source builder. Default: **NATIVE**, test only. This revision is a test candidate; b1r6/v2.5.2 is the user-confirmed working baseline. It contains build scripts, not precompiled Wox. No fork, PAT, manual compiler installation, or Git metadata setup needed. Read `docs/AUDIT.md` and `docs/ACCEPTANCE.md` before publishing.

## 1. Create your repository with GitHub Desktop

1. Extract this builder ZIP into a temporary folder. In GitHub Desktop choose File → New repository.
2. Name it `Wox-Portable-Builder`; choose the parent folder. Do not initialize a duplicate README if possible. Create repository.
3. Open the newly created repository folder and copy **all** kit contents into it, including the hidden `.github` directory, `.gitignore` and `.gitattributes`. Do not replace its `.git` directory. Verify `.github/workflows/build.yml` is present.
4. GitHub Desktop: review changes; commit to main. Suggested message: `Support Wox named pipes and optional developer API (b1r7)`.
5. Select Publish repository. Keep private if desired (private Windows Actions minutes are metered); public releases are visible to everyone. Public distribution must satisfy GPL and third-party terms. No automatic visibility changes.
6. On GitHub open Actions → Build Wox Portable → Run workflow. Use default branch, NATIVE, custom-nsis (ignored), blank upstream_tag, force=false, publish=false (or true to publish directly after automated checks). If Actions are disabled, enable them for the repository; permit the specified shared actions. Only run trusted commits.
7. Open the run. After green completion, download `Wox-portable-TEST-…` under Artifacts. Extract the artifact, then the `*-Native.zip` into a fresh writable directory. Keep the matching `*-Source.zip`, `BUILD-RECORD.json`, and checksums.
8. Run `Wox.exe` directly. No wrapper needed. Test all items in the acceptance checklist using a disposable Windows VM before relying on your data or distributing the package publicly. A red run produces no production release. Download diagnostic artifacts if present.

For an existing repository, extract the entire new kit over the repository directory (including `.github` and `requirements-builder.txt`), then commit and push. Do not recreate the repository. Use `v2.5.3` for the initial retry; leave the tag blank for later compatible stable updates. Choose publish=true if you want the successful build published directly, or false to download test artifacts. Local developers must install `python -m pip install -r requirements-builder.txt` before running tests.

## 2. Modes and outputs

| Mode | Output | Data |
|---|---|---|
| NATIVE (default) | `*-Native.zip` | `WoxPortable/User` |
| PORTABLEAPPS | `*-WoxPortable.vl.zip`, selected `.paf.exe` | `WoxPortable.vl/Data/User` |
| BOTH | Both ZIPs and one selected installer | Separate, independent data roots |

All modes include exact patched source ZIP as a separate asset (GPL compliance review required). The native folder contains Wox.exe, User/ (initially empty), license, readme and build record. The PAF root launcher is compiled from Go with an extracted upstream icon on Windows. It forwards arguments; upstream Wox supervises its own processes. The launcher does not wait for a detached supervisor to exit; no cleanup depends on it.

For PAF, `custom-nsis` is the default independent installer. `official` compiles the genuine installer source via the shared action's bundled 3.9.24 toolchain. Neither is official certification of Wox. Only the selected engine runs. Test both separately before first PAF production. The stable identity is `WoxPortable.vl`; display name `Wox Portable (VL)`, launcher `WoxPortable.exe`. No suffix is required for NATIVE. Do not rename this identity after release. `.gh` or hyphen suffix would be a deliberate pre-release configuration change requiring changes to layout, smoke, repackaging and acceptance tests; not a runtime option.

## 3. User folder and indexing

```
WoxPortable/
  Wox.exe
  User/
    profile/       settings, plugins, themes, database and user content
    machine/       logs, caches, hosts, file index, models, runtime, backups
```

Folders are created by Wox on first run. All central Wox data paths are redirected before initialization, including pre-init privacy and supervisor paths. The `profile` and `machine` separation is intentional. No post-exit harvesting, host-folder moving or registry restore is performed. Ordinary indexing is preferred; add chosen folders in Wox file-search settings, and test indexing. Machine-specific indexes may need rebuilding after moving drives/computers. Do not turn on Fast Indexing unless you need it: the optional native NTFS service needs administrative host installation. It is not auto-installed by the kit. If you enable it, inspect its service image path, verify coexistence with any installed Wox, and stop/remove it through Wox's supported controls before moving the portable folder. Do not manually delete a service belonging to another application. The service may be rejected by Windows due to unsigned binaries; do not bypass security protections. Never enable start-at-login for a removable drive. Private mode may reject the sibling profile layout, as it does upstream portable data; do not use private mode to delete or clean data. Do not use a custom external data location or junctions. Plugins, external processes, Windows itself, credentials and OS-integrated functionality may still use host storage. Absolute stored paths may need reconfiguration after moves.

## 4. Updates, publishing and rollback

Stable upstream tags use `vX.Y.Z`; no prereleases. Blank resolves highest suitable stable version from the newest 100 releases. A new release may be built without changing scripts if audited contracts remain compatible. Exact tag can select an older version. The resolver records source commit, release ID, builder tree, mode, engine, shared pins and detected version constraints. CI records actual compiler/tool versions and binary/source digests. It is traceable, not bit-for-bit reproducible: runner, compatible SDK patches and upstream downloads can change.

The workflow uses bounded retries and fails on incompatible source/manifest layout rather than guessing. Existing complete production release asset names for the same fingerprint can skip a duplicate build; force bypasses that check, not publisher safety. This is not a cryptographic revalidation of an existing release. Do not use force to overwrite a published release. A matching production release can also skip a test run; use force=true to request another test build. No cross-run build cache in b1r7. Single Windows job uses contents:write for the publisher (including test runs); checkout credentials are not persisted and token only explicitly passed to API/publisher steps. Review trusted upstream source before execution. Protect default branch; no pull_request builds.

Choose publish=true at workflow dispatch to compile, validate and publish in one run. No accepted fingerprint, prior test artifact or second compilation is required for the main workflow. The automatic fingerprint in `work/record.json` identifies source/configuration inputs; it is not a signature or a proof of byte-identical reproducibility. Failed mandatory build, startup/relocation smoke, selected installer validation, checksum or dry-run steps prevent release publishing. If publish=false, successful packages are uploaded as test artifacts instead (unless an existing release was skipped). Manual acceptance is not an enforced gate in the main workflow. Automated smoke does not prove interactive functionality, real installation/upgrades, updater isolation, complete host trace isolation or licensing compliance. Review `docs/ACCEPTANCE.md` and complete relevant manual tests and redistribution review before relying on the package or distributing it publicly. The existing installer-only workflow retains its separate acceptance input. Shared publisher dry-run precedes publishing. Retention target 3, pruning disabled. Production release contains packages and corresponding source; publisher produces checksums. No redundant production artifact upload. No automatic release scheduling.

To update: exit Wox via tray and verify all its processes stopped. Back up the **entire** User (or Data) directory, including hidden files, empty directories and databases. Extract new native ZIP into a new folder, copy saved User into it (do not merge a live database), test and keep previous folder untouched. For PAF, use the selected installer only after its upgrade tests pass, or extract into a fresh staging folder and copy Data; never replace existing Data with defaults. Old Wox binaries belong to the old application folder; do not indiscriminately remove files. No automatic migration or cleanup of an existing official installation. For legacy independently built Wox, verify ownership and back up first; copy only known profile content into the new profile and explicitly review machine cache/index data. Do not copy entire `%USERPROFILE%\.wox` indiscriminately, and never move/delete an unrelated installation. For rollback use the previous binary **and matching pre-upgrade data snapshot**; database migrations may be irreversible. A fresh directory plus data copy avoids destructive upgrades.

## 5. Installer-only workflow

Only applicable to a prior accepted production PortableApps ZIP. Actions → Rebuild Wox Installer Only → enter exact release tag, ZIP filename and SHA-256. Select one engine, publish=false. The workflow validates identity, upstream tag commit, binary and source hashes, and empty Data before generating installer. It includes corresponding source in outputs, not another application ZIP. Test the generated installer on Windows. For production, repeat inputs with accepted=true and publish=true only after real selected-engine install/upgrade/updater-isolation tests. This rebuild does not recompile Wox. Its tag has an installer suffix. No automatic fallback to the other engine.

## 6. Troubleshooting and maintenance

- `PORTABILITY_CONTRACT_CHANGED`: do not remove the guard. Inspect exact upstream diff and update adapter/test fixtures, increment builder revision, retest.
- Missing Go/Node/pnpm/Python/TFM declarations: upstream workflow or source layout changed. Inspect the `Wox-build-diagnostics` artifact (actual `upstream-build-core.yml` and `source-identity.json`), upstream Windows CI, Makefiles and lockfiles. Adjust only compatible tools. The uv binary is explicitly pinned to 0.9.30; it is not the upstream action version. MSYS2 is provisioned by the runner.
- `Cannot overwrite variable HOME`: use b1r5 or newer. The early smoke preflight runs the isolated profile setup before compilation.
- `Runtime smoke failed`: inspect run logs and Wox machine log locally. GitHub runners may not provide the interactive desktop Wox needs. Do not bypass failures to publish; adapt smoke/test infrastructure. Test using a Windows VM.
- `OFFICIAL_HELP_MISSING`: staging must contain root help.html. Fix staging; do not swap engine silently.
- AppID conflict: do not disable PortableApps updater. Check official catalog and Platform source; manually confirm menu and updater behavior before production.
- Shared actions: exact commits pinned in workflows and config. Check new releases manually, test both engines and publisher dry-run before updating. v1.0.0 packager is a rollback candidate for its supported features only; not assumed to support official engine. No unverified fallback.
- Review `docs/AUDIT.md` and `docs/ACCEPTANCE.md` on every substantial change. Keep known-good release tag, source archive, actual tool versions, checksums and test evidence. b1r4 Windows run 127824254766 passed all 27 tests, compiled Wox v2.5.1 and its indexing service, and staged packages; startup validation stopped on the reserved HOME variable before launching Wox. The user subsequently confirmed b1r5 runs and observed application files and folders inside the portable directory, except the service. Full independent publication and optional installer tests are not evidenced. The user subsequently confirmed b1r6/v2.5.2 works. b1r7 Windows execution is pending. The b1r3 Windows run 127808789196 passed all 21 tests and toolchain resolution before the removed review gate.
