# Wox Portable Builder b1r7 validation

## What failed on 20 December 2026

The supplied GitHub Actions log `logs_136653439151.zip` shows b1r6 passed 43 tests, selected Wox v2.5.3 at `d314a84e31496f60421b9d1ac1806409d75e3b02` and stopped at **Apply source portability adapter**. The error was `PORTABILITY_CONTRACT_CHANGED: ResolveAppLockPath must use shared machine resolver`. The job ended before Wox compilation, runtime validation or publishing. The last user-confirmed combination is b1r6 with v2.5.2.

## Change and verification

The [source audit](AUDIT.md) explains the startup change. The adapter selects a model using source structure. It checks all required files before writing patches. Staging rechecks startup consumers and writes the selected model to the build record. An unknown model blocks Windows validation. The existing workflow and shared action pins are unchanged.

| Model | Example | Windows check |
|---|---|---|
| `inline` | v2.5.1 | Startup, portable logs, database and host sentinel |
| `lock-files` | v2.5.2 | Also require fresh nonempty lock and control token in the disposable test copy |
| `windows-pipe` | v2.5.3 | Check the pipe derived from the user SID and portable machine path, second launch exit status and continued availability. Reject new legacy lock or API files on a fresh default profile. |

The runner tests both the first location and a moved copy, checks nested empty directories, and compares the two monitored registry keys. It uses forced process shutdown on isolated copies. It never needs the user's actual profile. A preflight checks pipe-name calculation against a fixed test vector and opens a disposable local pipe before compilation.

## Evidence and limits

- The original b1r6 adapter reproduced the exact reported error on a reduced example reflecting the reviewed v2.5.3 helpers. b1r7 redirected both roots on the same input.
- 51 Python tests passed locally on Linux. Tests cover legacy behavior, two applications of the adapter, preserved IPC source files, missing files, mixed helpers, altered path consumers, host redirection failures, workflow ordering and static Windows script checks. The fixtures are reduced source examples.
- Both workflow documents were parsed as YAML. The final kit was checked for archive integrity. The source inspection used the tagged GitHub files linked in the audit.
- No full Wox checkout was built here. PowerShell, Windows execution, UI, graceful exit, real upgrades, service behavior, optional API operation, installer generation and publishing remain untested for this revision. Follow [the Windows acceptance checklist](ACCEPTANCE.md).
- To repeat the local tests, install the dependencies with `python -m pip install -r requirements-builder.txt` and run `python -m unittest discover -s tests -v` at the repository root. GitHub Actions does this automatically.
