"""Static release workflow contracts; not a substitute for a GitHub runner."""
import json
from pathlib import Path
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]


class ReleaseWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = yaml.load((ROOT / '.github/workflows/build.yml').read_text(encoding='utf-8'), Loader=yaml.BaseLoader)
        cls.inputs = cls.workflow['on']['workflow_dispatch']['inputs']
        cls.steps = cls.workflow['jobs']['build']['steps']
        cls.by_name = {step['name']: step for step in cls.steps if 'name' in step}
        cls.config = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))

    def test_dispatch_has_no_manual_fingerprint_gate(self):
        self.assertEqual(set(self.inputs), {'mode', 'engine', 'upstream_tag', 'force', 'publish'})
        self.assertEqual(self.inputs['publish']['type'], 'boolean')
        self.assertEqual(self.inputs['publish']['default'], 'false')
        self.assertNotIn('Production review gate', self.by_name)
        self.assertNotIn('accepted_fingerprint', str(self.workflow))

    def test_required_steps_precede_distribution(self):
        ordered = ['Local regression tests', 'Resolve release and exact source',
                   'Apply source portability adapter', 'Build from upstream Windows Makefile',
                   'Stage standalone ZIP and corresponding source',
                   'Execute Windows startup and relocation regression',
                   'Build selected installer with shared package builder',
                   'Verify selected installer', 'Final checksum report',
                   'Dry run publisher', 'Publish production', 'Downloadable test artifacts']
        positions = [self.steps.index(self.by_name[name]) for name in ordered]
        self.assertEqual(positions, sorted(set(positions)))
        for name in ordered:
            self.assertNotIn('continue-on-error', self.by_name[name], name)
            self.assertNotIn('always()', self.by_name[name].get('if', ''), name)
            self.assertNotIn('failure()', self.by_name[name].get('if', ''), name)

    def test_release_requires_success_smoke_and_publish(self):
        for name in ('Dry run publisher', 'Publish production'):
            self.assertEqual(self.by_name[name]['if'], "success() && steps.resolve.outputs.skip != 'true' && steps.smoke.outcome == 'success' && inputs.publish")
        self.assertEqual(self.by_name['Dry run publisher']['with']['dry-run'], 'true')
        self.assertEqual(self.by_name['Publish production']['with']['dry-run'], 'false')

    def test_shared_pins_and_release_policy(self):
        pin = self.config['shared']['publisher']
        for name in ('Dry run publisher', 'Publish production'):
            step = self.by_name[name]
            self.assertEqual(step['uses'], 'vhick/portable-release-publisher@' + pin)
            self.assertEqual(step['with']['files'], 'dist/*.zip;dist/*.paf.exe')
            self.assertEqual(step['with']['prune'], 'false')
            self.assertEqual(step['with']['keep-releases'], '3')
        self.assertEqual(self.by_name['Build selected installer with shared package builder']['uses'], 'vhick/Portable-Package-Builder@' + self.config['shared']['packager'])

    def test_test_artifact_and_fingerprint_retained(self):
        step = self.by_name['Downloadable test artifacts']
        self.assertIn('!inputs.publish', step['if'])
        self.assertIn('steps.resolve.outputs.fingerprint', step['with']['name'])
        self.assertIn('work/record.json', step['with']['path'])
        self.assertIn('failure()', self.by_name['Preserve diagnostics after failed build']['if'])
        self.assertRegex(self.config['revision'], r'^b[1-9][0-9]*r[1-9][0-9]*$')

    def test_native_skips_only_optional_installer_steps(self):
        for name in ('Compile optional PortableApps launcher and icons',
                     'Build selected installer with shared package builder', 'Verify selected installer'):
            self.assertIn("inputs.mode != 'NATIVE'", self.by_name[name]['if'])
        self.assertNotIn('inputs.mode', self.by_name['Execute Windows startup and relocation regression']['if'])
        self.assertEqual(self.inputs['mode']['options'], ['NATIVE', 'PORTABLEAPPS', 'BOTH'])


if __name__ == '__main__':
    unittest.main()
