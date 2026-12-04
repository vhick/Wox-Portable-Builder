"""Static smoke-harness regressions; actual PowerShell preflight runs on Windows CI."""
from pathlib import Path
import re
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]

class SmokeWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = (ROOT / 'scripts/smoke.ps1').read_text(encoding='utf-8')
        cls.steps = yaml.load((ROOT / '.github/workflows/build.yml').read_text(encoding='utf-8'), Loader=yaml.BaseLoader)['jobs']['build']['steps']
        cls.named = {s['name']: s for s in cls.steps if 'name' in s}

    def test_reserved_home_not_used_as_local_variable(self):
        self.assertIsNone(re.search(r'\$home\b|\$\{home\}', self.script, re.I))
        self.assertIn('$smokeProfile=Join-Path', self.script)
        self.assertIn('$env:USERPROFILE=$smokeProfile', self.script)
        self.assertIn('$env:HOME=$smokeProfile', self.script)
        self.assertIn('Get-Content "$smokeProfile/.wox/vl-host-sentinel.txt"', self.script)

    def test_preflight_is_early_and_mandatory(self):
        pre = self.named['Preflight Windows smoke harness']
        self.assertEqual(pre['shell'], 'pwsh')
        self.assertEqual(pre['run'], './scripts/smoke.ps1 -PreflightOnly')
        self.assertNotIn('continue-on-error', pre)
        self.assertEqual(pre['if'], "steps.resolve.outputs.skip != 'true'")
        self.assertLess(self.steps.index(pre), self.steps.index(self.named['Build from upstream Windows Makefile']))

    def test_preflight_uses_separate_host_and_does_not_launch(self):
        self.assertIn("if($PreflightOnly){'smoke-preflight-host'}else{'smoke-host'}", self.script)
        branch = self.script.split('$registryBefore=Registry-Snapshot\n', 1)[1].split('$roots=', 1)[0]
        self.assertIn('if($PreflightOnly)', branch)
        self.assertIn('return', branch)
        self.assertNotIn('Start-Process', branch)

    def test_registry_snapshot_handles_absence_and_checks_real_errors(self):
        self.assertIn('if(Test-Path -LiteralPath $providerPath)', self.script)
        self.assertIn('if($LASTEXITCODE -ne 0){throw', self.script)
        self.assertIn('ABSENT: $key', self.script)
        self.assertIn('if((Registry-Snapshot) -cne $registryBefore){throw', self.script)

    def test_no_empty_smoke_and_real_launch_remains_required(self):
        self.assertIn("if(!$roots.Count){throw 'No staged packages to validate'}", self.script)
        self.assertEqual(self.script.count('  Start-And-Check (Join-Path'), 2)
        self.assertIn('if(!$ok){', self.script)
        self.assertEqual(self.named['Execute Windows startup and relocation regression']['run'], './scripts/smoke.ps1')
        self.assertIn("steps.smoke.outcome == 'success'", self.named['Publish production']['if'])

    def test_failed_smoke_logs_are_diagnostic_only(self):
        step = self.named['Preserve diagnostics after failed build']
        self.assertEqual(step['if'], 'failure()')
        self.assertIn('work/smoke */**/machine/log/*.log', step['with']['path'])
        self.assertIn('work/relocated */**/machine/log/*.log', step['with']['path'])
        self.assertNotIn('dist/', step['with']['path'])
        self.assertIn('Runtime smoke: logs=', self.script)

if __name__ == '__main__':
    unittest.main()
