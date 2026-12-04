# b1r5 validation — 4 December 2026

## Actual Windows CI evidence (b1r4, logs_127824254766.zip)
- 27/27 regression tests passed.
- Source adapter and toolchain setup completed.
- Upstream Windows Makefile compiled the file index service and Wox v2.5.1 AMD64 executable (Go build completed at 04:26:59 UTC).
- Standalone ZIP/source staging completed; runtime smoke script failed on line 7 before launching Wox: `Cannot overwrite variable HOME because it is read-only or constant.`
- Production publishing was not reached. The log does not establish runtime portability, service installation, or actual release success.

## b1r5 changes and local evidence
- Renamed the local profile variable to `$smokeProfile`; retained the process-scoped environment variable `$env:HOME`.
- New mandatory Windows preflight runs the same synthetic profile and registry snapshot setup before expensive compilation. It does not substitute for application startup tests.
- Missing registry keys explicitly represented; native command failures on existing keys remain fatal. Empty staging rejected. Synthetic Wox machine logs included in failure-only diagnostics, when available.
- 33/33 Python unit tests passed locally (27 prior, six new static smoke/workflow tests). Python syntax and both YAML workflow parsing checks passed.
- No PowerShell runtime or Windows runner available in the preparation environment. The new preflight and actual Wox startup/relocation must be verified on GitHub Actions. No real service, installer, updater or interactive UI tests performed.
- Shared action pins, source adapter, toolchain resolution, packaging logic, launcher, installer-only workflow and release safety conditions unchanged. Main workflow still publishes in one run if selected and all required checks succeed.
