"""Regression tests against reduced source contracts, not a complete upstream checkout."""
from pathlib import Path
import sys, tempfile, unittest
import yaml
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from portable import patch_location, apply, PATCHES

class ResolverTests(unittest.TestCase):
    def setUp(self):
        self.source = (ROOT/'tests/fixtures/location-resolver.go.txt').read_text(encoding='utf-8')
    def test_shared_root_and_profile(self):
        result = patch_location(self.source)
        self.assertIn('return filepath.Join(vlRoot, "machine"), nil', result)
        self.assertIn('l.userDataDirectory = filepath.Join(vlRoot, "profile")', result)
        self.assertIn('l.woxDataDirectory = woxDataDirectory', result)
        self.assertNotIn('os.UserHomeDir()', result)
        self.assertNotIn('else if portableDir', result)
    def test_early_paths_unchanged(self):
        result = patch_location(self.source)
        for name in ('appLockFileName','appControlTokenFileName'):
            self.assertIn(f'return filepath.Join(woxDataDirectory, {name}), nil', result)
        self.assertEqual(result.count('woxDataDirectory, err := ResolveWoxDataDirectory()'),3)
    def test_test_overrides_preserved(self):
        result = patch_location(self.source)
        self.assertIn('return override, nil', result)
        self.assertIn('l.userDataDirectory = userDataDirectoryOverride', result)
    def test_idempotent_and_crlf(self):
        result = patch_location(self.source)
        self.assertEqual(patch_location(result),result)
        crlf = patch_location(self.source.replace('\n','\r\n'))
        self.assertIn('return filepath.Join(vlRoot, "machine"), nil',crlf)
    def test_unknown_resolver_rejected(self):
        for changed in (self.source.replace('os.UserHomeDir()', 'os.UserCacheDir()'),
                        self.source.replace('return filepath.Join(dirname, ".wox"), nil','return dirname, nil'),
                        self.source.replace('func ResolveWoxDataDirectory()', 'func NewResolver()')):
            with self.assertRaises(ValueError): patch_location(changed)
    def test_early_path_bypass_rejected(self):
        for name in ('appLockFileName','appControlTokenFileName'):
            with self.assertRaisesRegex(ValueError,'must use shared machine resolver'):
                patch_location(self.source.replace(f'filepath.Join(woxDataDirectory, {name})', f'filepath.Join("host", {name})'))
    def test_partial_prior_patch_rejected(self):
        result = patch_location(self.source).replace('return filepath.Join(vlRoot, "machine"), nil','return filepath.Join(vlRoot, "host"), nil')
        with self.assertRaises(ValueError): patch_location(result)
    def test_atomic_validation_and_diagnostics(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t); core = p/'wox.core'; snapshots = p/'diagnostics'
            for name in PATCHES:
                f = core/name; f.parent.mkdir(parents=True,exist_ok=True)
                f.write_text(self.source if name=='util/location.go' else 'changed source',encoding='utf-8')
            with self.assertRaises(ValueError): apply(p,snapshots)
            self.assertEqual((core/'util/location.go').read_text(),self.source)
            self.assertEqual((snapshots/'util/location.go').read_text(),self.source)
    def test_workflow_uploads_source_diagnostics(self):
        steps=yaml.load((ROOT/'.github/workflows/build.yml').read_text(),Loader=yaml.BaseLoader)['jobs']['build']['steps']
        named={s['name']:s for s in steps if 'name' in s}
        self.assertIn('--diagnostics work/portability-source',named['Apply source portability adapter']['run'])
        self.assertIn('work/portability-source/**',named['Preserve diagnostics after failed build']['with']['path'])

    def test_smoke_requires_fresh_control_files_for_lock_model(self):
        s=(ROOT/'scripts/smoke.ps1').read_text()
        self.assertIn("$requireControlFiles=$r.startup_model -eq 'lock-files'",s)
        self.assertIn("@('wox.lock','wox.control.token')",s)
        self.assertIn('if($controlReady -and',s)
        self.assertIn('if(!$control -or $control.PSIsContainer -or $control.Length -le 0)',s)
        self.assertLess(s.index('Remove-Item -LiteralPath $control -Force'),s.index('$p=Start-Process'))

if __name__=='__main__': unittest.main()
