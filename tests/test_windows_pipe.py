"""Reduced contracts from the v2.5.3 source review. No Windows execution here."""
from pathlib import Path
import hashlib
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from portable import apply, startup_model, verify_windows_startup, patch_location, PATCHES, PIPE_FILES


def pipe_location():
    # The machine root and Init stayed shared. Replace just the earlier startup helpers.
    old = (ROOT/'tests/fixtures/location-resolver.go.txt').read_text(encoding='utf-8')
    a = old.index('const appLockFileName')
    b = old.index('func GetTestWoxDataDirectoryOverride')
    old = old[:a] + 'const developerTokenFileName = "wox.control.token"\n' + old[b:]
    old = old[:old.index('func ResolveAppLockPath')] + old[old.index('func ResolveAppControlTokenPath'):]
    old = old.replace('ResolveAppControlTokenPath','ResolveDeveloperTokenPath').replace('appControlTokenFileName','developerTokenFileName')
    return '\n'.join(line for line in old.splitlines() if 'ResolveAppLockPath' not in line and 'Println(lock)' not in line) + '\n'


# These excerpts exercise the source checks only. They are not compiled or shipped in Wox.exe.
SOURCES = {
    'main.go': '''func main() {
    if browserbridge.IsHostInvocation(os.Args[1:]) {
        dir, err := util.ResolveWoxDataDirectory()
        if err != nil || browserbridge.RunHost(dir) != nil { os.Exit(1) }
        return
    }
    configureSupervisor()
    primary, err := prepareStartupSession(ctx, supervisor.GetManager().IsChildArg(os.Args))
    if primary == nil {
        if err := forwardLaunch(startupDeepLinks); err != nil { os.Exit(1) }
        os.Exit(0)
    }
}
''',
    'instance.go': '''func prepareStartupSession(ctx context.Context, supervisedChild bool) (net.Listener, error) {
    dir, err := util.ResolveWoxDataDirectory()
    if err != nil { return nil, err }
    for attempt := 0; attempt < 10; attempt++ {
        listener, listenErr := localipc.Listen(dir, "instance")
        if !supervisedChild {
            if conn, dialErr := localipc.Dial(dir, "instance"); dialErr == nil { conn.Close() }
        }
    }
}
func forwardLaunch(links []string) error {
    dir, err := util.ResolveWoxDataDirectory()
    if err != nil { return err }
    conn, err := localipc.Dial(dir, "instance")
}
''',
    'internal/localipc/ipc_windows.go': r'''hash := sha256.Sum256([]byte(strings.ToLower(filepath.Clean(dataDir))))
return fmt.Sprintf(`\\.\pipe\Wox-%s-%x-%s`, sid, hash[:12], service), sid, nil
''',
    'developerapi/server.go': '''if privacy.IsEnabled() || !cfg.DeveloperAPIEnabled.Get() {
    return nil
}
func portFilePath() string {
    return filepath.Join(util.GetLocation().GetWoxDataDirectory(), "wox.control.port")
}
func loadToken(rotate bool) (string, error) {
    path, err := util.ResolveDeveloperTokenPath()
}
''',
    'privacy/privacy.go': '''home, err := os.UserHomeDir()
if err != nil { return "", err }
return filepath.Join(home, ".wox"), nil''',
    'updater/updater.go': '''func ManagedUpdateCommand() string {
    if util.IsHomebrewAppImage() { return "brew upgrade --cask wox" }
    return ""
}''',
    'util/deeplink_windows.go': '''func EnsureDeepLinkProtocolHandler(ctx context.Context) bool {
    registry.CreateKey()
}''',
}


class WindowsPipeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.core = self.root/'wox.core'
        self.source = pipe_location()
        for name, text in {**SOURCES, 'util/location.go': self.source}.items():
            path = self.core/name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(text.replace('\n','\r\n').encode())

    def test_source_selected_and_early_paths_preserved(self):
        self.assertEqual(verify_windows_startup(self.core), 'windows-pipe')
        result = patch_location(self.source)
        self.assertIn('filepath.Join(vlRoot, "machine")', result)
        self.assertIn('filepath.Join(vlRoot, "profile")', result)
        self.assertIn('filepath.Join(woxDataDirectory, developerTokenFileName)', result)
        self.assertNotIn('ResolveAppLockPath', result)
        self.assertNotIn('os.UserHomeDir()', result)
        self.assertEqual(patch_location(result), result)

    def test_complete_adapter_idempotent_and_ipc_untouched(self):
        original = {n:(self.core/n).read_bytes() for n in PIPE_FILES}
        apply(self.root)
        patched = {n:(self.core/n).read_bytes() for n in PATCHES}
        self.assertEqual(verify_windows_startup(self.core), 'windows-pipe')
        apply(self.root)
        for name, expected in {**original, **patched}.items():
            self.assertEqual((self.core/name).read_bytes(), expected)
        self.assertNotIn(b'".wox"', patched['privacy/privacy.go'])

    def test_missing_ipc_fails_before_edit_and_saves_diagnostics(self):
        (self.core/'instance.go').unlink()
        path = self.core/'util/location.go'
        before = path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'missing instance.go'):
            apply(self.root, self.root/'diag')
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual((self.root/'diag/developerapi/server.go').read_bytes(),
                         (self.core/'developerapi/server.go').read_bytes())

    def test_reject_unsafe_token_or_unknown_model(self):
        for changed in [self.source.replace('developerTokenFileName = "wox.control.token"', 'developerTokenFileName = "../bad"'),
                        self.source.replace('woxDataDirectory, developerTokenFileName','"host", developerTokenFileName'),
                        self.source.replace('ResolveDeveloperTokenPath','NewToken'),
                        self.source + 'func ResolveAppLockPath() {}\n']:
            with self.assertRaisesRegex(ValueError, 'PORTABILITY_CONTRACT_CHANGED'):
                patch_location(changed)

    def test_machine_assignment_must_use_resolved_path(self):
        bad = self.source.replace('l.woxDataDirectory = woxDataDirectory', 'l.woxDataDirectory = "host"')
        with self.assertRaisesRegex(ValueError, 'resolved machine directory'):
            patch_location(bad)

    def test_fail_closed_on_changed_consumers(self):
        for name, marker in [('instance.go','localipc.Listen(dir'), ('instance.go','conn, err := localipc.Dial(dir'),
                             ('instance.go','conn, dialErr := localipc.Dial(dir'), ('main.go','browserbridge.RunHost(dir)'),
                             ('main.go','forwardLaunch(startupDeepLinks)'), ('developerapi/server.go','!cfg.DeveloperAPIEnabled.Get()'),
                             ('developerapi/server.go','util.ResolveDeveloperTokenPath()'), ('developerapi/server.go','GetWoxDataDirectory()'),
                             ('internal/localipc/ipc_windows.go','hash[:12]'), ('internal/localipc/ipc_windows.go','filepath.Clean(dataDir)')]:
            with self.subTest(name=name, marker=marker):
                file = self.core/name
                self.assertIn(marker, SOURCES[name])
                file.write_text(SOURCES[name].replace(marker, 'changed'), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'PORTABILITY_CONTRACT_CHANGED'):
                    verify_windows_startup(self.core)
                file.write_text(SOURCES[name], encoding='utf-8')

    def test_legacy_models(self):
        self.assertEqual(startup_model((ROOT/'tests/fixtures/location-resolver.go.txt').read_text()),'lock-files')
        self.assertEqual(startup_model('func (l *Location) Init() error {}'), 'inline')

    def test_runtime_checks_use_verified_model(self):
        smoke = (ROOT/'scripts/smoke.ps1').read_text()
        build = (ROOT/'scripts/build.py').read_text()
        self.assertIn("r['startup_model']=verify_windows_startup", build)
        self.assertIn("$requirePipe=$r.startup_model -eq 'windows-pipe'", smoke)
        self.assertIn('if($requirePipe){$controlReady=Test-InstancePipe $pipeName}', smoke)
        self.assertIn('Assert-Forwarding $binary $pipeName', smoke)
        self.assertIn('if($second.ExitCode -ne 0)', smoke)
        self.assertIn('Missing or unknown startup model', smoke)
        self.assertIn(hashlib.sha256(rb'c:\wox test\user\machine').hexdigest()[:24], smoke)
        self.assertNotIn('Get-Content $control', smoke)


if __name__ == '__main__':
    unittest.main()
