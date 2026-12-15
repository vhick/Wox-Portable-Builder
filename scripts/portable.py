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

# Require both early path resolvers to delegate to the same machine root.
def verify_early_paths(s):
    for name, filename in [('ResolveAppLockPath', 'appLockFileName'), ('ResolveAppControlTokenPath', 'appControlTokenFileName')]:
        pattern = (rf'^func {name}\(\) \(string, error\) \{{\s*woxDataDirectory, err := ResolveWoxDataDirectory\(\)'
                   rf'\s*if err != nil \{{\s*return "", err\s*\}}\s*return filepath\.Join\(woxDataDirectory, {filename}\), nil\s*\}}')
        if len(re.findall(pattern, s, re.M)) != 1:
            raise ValueError(f'PORTABILITY_CONTRACT_CHANGED: {name} must use shared machine resolver')


def patch_location(s):
    shared = bool(re.search(RESOLVER_SIGNATURE, s, re.M))
    if MARK in s:
        if 'filepath.Join(vlRoot, "machine")' not in s or 'filepath.Join(vlRoot, "profile")' not in s:
            raise ValueError('Partial prior patch')
        if shared:
            verify_early_paths(s)
            if len(re.findall(re.escape(RESOLVER_PATCH), s)) != 1:
                # Accept gofmt/CRLF differences, but not changed statements.
                normalized = lambda t: re.sub(r'\s+', '', t)
                if normalized(RESOLVER_PATCH) not in normalized(s):
                    raise ValueError('Partial prior resolver patch')
        return s
    if shared:
        verify_early_paths(s)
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
        for name in changes:
            p = root/'wox.core'/name
            if p.is_file():
                snapshot = diagnostics / name
                snapshot.parent.mkdir(parents=True, exist_ok=True)
                snapshot.write_bytes(p.read_bytes())
    for name, fn in changes.items():
        p = root/'wox.core'/name
        old = p.read_text(encoding='utf-8')
        new = fn(old)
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
