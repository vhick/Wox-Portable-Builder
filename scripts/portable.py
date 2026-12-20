"""Fail-closed adapter for the audited Wox Go layout. No host environment changes."""
from pathlib import Path
import re

MARK = '// VL portable distribution adapter v1'

def replace(text, pattern, replacement, label):
    result, count = re.subn(pattern, lambda _: replacement, text, flags=re.M)
    if count != 1:
        raise ValueError(f'PORTABILITY_CONTRACT_CHANGED: {label}: expected 1 match, got {count}')
    return result

HELPER = r'''
// VL portable distribution adapter v1
// Independent distribution: never use the normal Wox home directory.
func VLPortableRoot() (string, error) {
    exe, err := os.Executable()
    if err != nil { return "", err }
    dir := filepath.Dir(exe)
    // The PortableApps edition uses a fixed layout; the native edition runs directly.
    if strings.EqualFold(filepath.Base(dir), "Wox") && strings.EqualFold(filepath.Base(filepath.Dir(dir)), "App") {
        root := filepath.Dir(filepath.Dir(dir))
        if _, err := os.Stat(filepath.Join(root, "App", "AppInfo", "appinfo.ini")); err == nil {
            return filepath.Join(root, "Data", "User"), nil
        }
    }
    return filepath.Join(dir, "User"), nil
}
'''

# Two audited contracts: the original inline home lookup and the shared
# resolver introduced upstream in v2.5.2. Select by structure, not version.
RESOLVER_SIGNATURE = r'^func ResolveWoxDataDirectory\(\) \(string, error\) \{'
RESOLVER_BODY = (RESOLVER_SIGNATURE + r'\s*if override := GetTestWoxDataDirectoryOverride\(\); override != "" \{\s*return override, nil\s*\}'
    r'\s*dirname, err := os\.UserHomeDir\(\)\s*if err != nil \{\s*return "", fmt\.Errorf\("failed to get user home dir: %w", err\)\s*\}'
    r'\s*return filepath\.Join\(dirname, "\.wox"\), nil\s*\}')
RESOLVER_PATCH = r'''func ResolveWoxDataDirectory() (string, error) {
    if override := GetTestWoxDataDirectoryOverride(); override != "" {
        return override, nil
    }
    vlRoot, err := VLPortableRoot()
    if err != nil {
        return "", fmt.Errorf("portable root: %w", err)
    }
    return filepath.Join(vlRoot, "machine"), nil
}'''

# Identify the upstream startup model by its source, independent of the tag.
# In the pipe model the API is opt-in. A new profile need not have any token.
PIPE_FILES = ('instance.go', 'internal/localipc/ipc_windows.go', 'developerapi/server.go')
LEGACY_HELPERS = (('ResolveAppLockPath', 'appLockFileName', 'wox.lock'),
                  ('ResolveAppControlTokenPath', 'appControlTokenFileName', 'wox.control.token'))
PIPE_HELPERS = (('ResolveDeveloperTokenPath', 'developerTokenFileName', 'wox.control.token'),)


def require_once(source, pattern, reason):
    if len(re.findall(pattern, source, re.M)) != 1:
        raise ValueError('PORTABILITY_CONTRACT_CHANGED: ' + reason)


def verify_early_paths(s):
    # Only accept complete, known sets. A missing old helper alone is never
    # sufficient evidence that the release switched to the pipe protocol.
    helpers = LEGACY_HELPERS + PIPE_HELPERS
    found = {name for name, _, _ in helpers if re.search(rf'^func\s+{name}\s*\(', s, re.M)}
    if found == {name for name, _, _ in LEGACY_HELPERS}:
        expected, model = LEGACY_HELPERS, 'lock-files'
    elif found == {'ResolveDeveloperTokenPath'}:
        expected, model = PIPE_HELPERS, 'windows-pipe'
    else:
        raise ValueError(f'PORTABILITY_CONTRACT_CHANGED: unknown or mixed startup helpers {sorted(found)}')
    if model == 'windows-pipe':
        require_once(s, r'^[ \t]*l\.woxDataDirectory = woxDataDirectory[ \t]*\r?$',
                     'Location.Init must retain the resolved machine directory')
    for name, filename, value in expected:
        # Fresh lock-file names are checked at runtime in the old layout. In
        # the pipe layout opt-in is off, so verify the token filename here.
        if model == 'windows-pipe':
            require_once(s, rf'^[ \t]*(?:const[ \t]+)?{filename}\s*=\s*"{re.escape(value)}"[ \t]*\r?$',
                         f'{filename} changed')
        pattern = (rf'^func {name}\(\) \(string, error\) \{{\s*woxDataDirectory, err := ResolveWoxDataDirectory\(\)'
                   rf'\s*if err != nil \{{\s*return "", err\s*\}}\s*return filepath\.Join\(woxDataDirectory, {filename}\), nil\s*\}}')
        require_once(s, pattern, f'{name} must use shared machine resolver')
    return model


def startup_model(location):
    if re.search(RESOLVER_SIGNATURE, location, re.M):
        return verify_early_paths(location)
    if re.search(r'^func\s+Resolve(?:WoxDataDirectory|AppLockPath|AppControlTokenPath|DeveloperTokenPath)\b', location, re.M):
        raise ValueError('PORTABILITY_CONTRACT_CHANGED: unrecognized resolver declaration')
    return 'inline'


def verify_windows_startup(core):
    """Cross-check IPC and API consumers. These files stay stock upstream."""
    model = startup_model((core/'util/location.go').read_text(encoding='utf-8'))
    if model != 'windows-pipe':
        return model

    def read(name):
        path = core/name
        if not path.is_file():
            raise ValueError(f'PORTABILITY_CONTRACT_CHANGED: missing {name}')
        return re.sub(r'^[ \t]*//.*$', '', path.read_text(encoding='utf-8'), flags=re.M)

    instance, ipc, api = map(read, PIPE_FILES)
    main = read('main.go')
    for function, call in [('prepareStartupSession', 'Listen'), ('forwardLaunch', 'Dial')]:
        require_once(instance,
                     rf'^func {function}\([^\n]*\{{\s*dir, err := util\.ResolveWoxDataDirectory\(\)'
                     rf'\s*if err != nil \{{\s*return (?:nil, )?err\s*\}}\s*'
                     rf'(?:for [^\n]*\{{\s*)?\w+, \w+ := localipc\.{call}\(dir, "instance"\)',
                     f'instance.go {function} must use portable machine directory')
    require_once(instance, r'if conn, dialErr := localipc\.Dial\(dir, "instance"\); dialErr == nil \{',
                 'secondary instance detection changed')
    require_once(ipc, r'hash := sha256\.Sum256\(\[\]byte\(strings\.ToLower\(filepath\.Clean\(dataDir\)\)\)\)',
                 'Windows pipe path binding changed')
    require_once(ipc, re.escape(r'return fmt.Sprintf(`\\.\pipe\Wox-%s-%x-%s`, sid, hash[:12], service), sid, nil'),
                 'Windows pipe identity changed')
    require_once(main, r'primary, err := prepareStartupSession\(ctx, supervisor\.GetManager\(\)\.IsChildArg\(os\.Args\)\)',
                 'primary instance startup changed')
    require_once(main, r'if primary == nil \{\s*if err := forwardLaunch\(startupDeepLinks\); err != nil \{',
                 'second launch forwarding changed')
    require_once(main, r'if browserbridge\.IsHostInvocation\(os\.Args\[1:\]\) \{\s*dir, err := util\.ResolveWoxDataDirectory\(\)\s*if err != nil \|\| browserbridge\.RunHost\(dir\) != nil',
                 'browser host root changed')
    require_once(api, r'if privacy\.IsEnabled\(\) \|\| !cfg\.DeveloperAPIEnabled\.Get\(\) \{\s*return nil\s*\}',
                 'developer API opt-in changed')
    require_once(api, r'func loadToken\(rotate bool\) \(string, error\) \{\s*path, err := util\.ResolveDeveloperTokenPath\(\)',
                 'API token must use portable machine resolver')
    require_once(api, r'func portFilePath\(\) string \{\s*return filepath\.Join\(util\.GetLocation\(\)\.GetWoxDataDirectory\(\), "wox\.control\.port"\)\s*\}',
                 'API port must use portable machine directory')
    return model


def patch_location(s):
    shared = startup_model(s) != 'inline'
    if MARK in s:
        if 'filepath.Join(vlRoot, "machine")' not in s or 'filepath.Join(vlRoot, "profile")' not in s:
            raise ValueError('Partial prior patch')
        if shared:
            if len(re.findall(re.escape(RESOLVER_PATCH), s)) != 1:
                # Accept gofmt/CRLF differences, but not changed statements.
                normalized = lambda t: re.sub(r'\s+', '', t)
                if normalized(RESOLVER_PATCH) not in normalized(s):
                    raise ValueError('Partial prior resolver patch')
        return s
    if shared:
        s = replace(s, RESOLVER_BODY, RESOLVER_PATCH, 'shared machine resolver')
        s = replace(s, r'func \(l \*Location\) Init\(\) error \{\s*woxDataDirectory, err := ResolveWoxDataDirectory\(\)\s*if err != nil \{\s*return err\s*\}',
            '''func (l *Location) Init() error {
    vlRoot, err := VLPortableRoot()
    if err != nil { return fmt.Errorf("portable root: %w", err) }
    woxDataDirectory, err := ResolveWoxDataDirectory()
    if err != nil { return err }''', 'resolver-based location initialization')
    else:
        # Original b1r5 contract, preserved for known-good releases.
        s = replace(s, r'func \(l \*Location\) Init\(\) error \{\s*dirname, err := os\.UserHomeDir\(\)\s*if err != nil \{\s*return fmt\.Errorf\("failed to get user home dir: %w", err\)\s*\}', '''func (l *Location) Init() error {
    vlRoot, err := VLPortableRoot()
    if err != nil { return fmt.Errorf("portable root: %w", err) }''', 'location initialization')
        s = replace(s, r'woxDataDirectory = path\.Join\(dirname, "\.wox"\)', 'woxDataDirectory = filepath.Join(vlRoot, "machine")', 'machine root')
    # Keep explicit test profile override. Production cannot fall back to host.
    s = replace(s, r'(?s)\} else if portableDir, ok := portableUserDataDirectory\(\); ok \{.*?\r?\n\s*\}\r?\n\s*l\.refreshDerivedPaths\(\)', '''} else {
        l.userDataDirectory = filepath.Join(vlRoot, "profile")
        l.portableUserData = true
    }
    l.refreshDerivedPaths()''', 'profile selection')
    return s + '\n' + HELPER

def patch_privacy(s):
    if MARK in s: return s
    return replace(s, r'home, err := os\.UserHomeDir\(\)\s*if err != nil \{\s*return "", err\s*\}\s*return filepath\.Join\(home, "\.wox"\), nil', '''// VL portable distribution adapter v1
    root, err := util.VLPortableRoot()
    if err != nil { return "", err }
    return filepath.Join(root, "machine"), nil''', 'privacy pre-init root')

def patch_updater(s):
    if MARK in s: return s
    return replace(s, r'func ManagedUpdateCommand\(\) string \{\s*if util\.IsHomebrewAppImage\(\) \{\s*return "brew upgrade --cask wox"\s*\}\s*return ""\s*\}', '''func ManagedUpdateCommand() string {
    // VL portable distribution adapter v1
    return "the independent portable builder release package"
}''', 'managed updater')

def patch_main(s):
    if MARK in s: return s
    return replace(s, r'^\s*configureSupervisor\(\)\s*$', """    // VL portable distribution adapter v1
    vlRoot, vlErr := util.VLPortableRoot()
    if vlErr != nil { fmt.Fprintln(os.Stderr, vlErr); os.Exit(1) }
    vlMachine := filepath.Join(vlRoot, "machine")
    if override := util.GetTestWoxDataDirectoryOverride(); override != "" { vlMachine = override }
    supervisor.SetDataDirectory(vlMachine)
    configureSupervisor()""", 'early supervisor root')

def patch_deeplink(s):
    if MARK in s: return s
    if 'registry.CreateKey' not in s: raise ValueError('Windows protocol registration contract changed')
    return replace(s, r'func EnsureDeepLinkProtocolHandler\(ctx context.Context\) bool \{', """func EnsureDeepLinkProtocolHandler(ctx context.Context) bool {
    // VL portable distribution adapter v1
    // Do not overwrite a host installation's protocol or file associations.
    if IsWindows() { return false }""", 'Windows protocol registration')

PATCHES = {'util/location.go':patch_location, 'privacy/privacy.go':patch_privacy,
           'updater/updater.go':patch_updater, 'main.go':patch_main,
           'util/deeplink_windows.go':patch_deeplink}

def apply(root, diagnostics=None):
    changes = PATCHES
    prepared = {}
    if diagnostics is not None:
        for name in (*changes, *PIPE_FILES):
            p = root/'wox.core'/name
            if p.is_file():
                snapshot = diagnostics / name
                snapshot.parent.mkdir(parents=True, exist_ok=True)
                snapshot.write_bytes(p.read_bytes())
    model = verify_windows_startup(root/'wox.core')
    print('Wox startup model:', model, flush=True)
    for name, fn in changes.items():
        p = root/'wox.core'/name
        old = p.read_text(encoding='utf-8')
        new = fn(old)
        if fn is patch_location and startup_model(new) != model:
            raise ValueError('Portable patch changed the upstream startup model')
        if fn(new) != new: raise ValueError('Non-idempotent patch')
        prepared[p] = new
    for p, new in prepared.items(): p.write_text(new, encoding='utf-8', newline='\n')
    print('Portable source contracts matched:', ', '.join(changes))

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('--diagnostics', type=Path)
    args = parser.parse_args()
    apply(args.root, args.diagnostics)
