# b1r4 validation report — 4 December 2026

- Local Python 3.13.5 environment (Linux), PyYAML 6.0.3: 27/27 unit tests passed (21 retained, 6 new workflow contract tests).
- Python syntax compilation passed for scripts and tests.
- Both GitHub Actions workflow files parsed successfully as YAML; manual dispatch confirmed. This is static validation, not execution on GitHub.
- Original b1r3 archive compared byte for byte: only main workflow, config, README and acceptance checklist changed, plus new workflow tests and this report. Source adapter, build resolver, launcher, installer-only workflow, smoke test, installer check and shared pins unchanged.
- Previous actual Windows run 127808789196: all 21 original tests passed and upstream toolchain resolution passed; run stopped before compilation because of the removed fingerprint gate.
- Current b1r4 not yet executed on Windows. No claim of successful Wox compilation, full portability, runtime operation, installation, updater isolation, GPL compliance or live publication.
- Main workflow requires successful smoke, all preceding mandatory steps and shared publisher dry run before publishing. Manual fingerprint no longer required. Installer-only acceptance checkbox remains as before.
