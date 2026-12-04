"""Fail-closed adapter for the audited Wox Go layout. No host environment changes."""
from pathlib import Path
import re, sys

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

def patch_location(s):
    if MARK in s:
        if 'filepath.Join(vlRoot, "machine")' not in s or 'filepath.Join(vlRoot, "profile")' not in s:
            raise ValueError('Partial prior patch')
        return s
    # Preserve explicit upstream test overrides; production cannot fall back to host.
    s = replace(s, r'func \(l \*Location\) Init\(\) error \{\s*dirname, err := os\.UserHomeDir\(\)\s*if err != nil \{\s*return fmt\.Errorf\("failed to get user home dir: %w", err\)\s*\}', '''func (l *Location) Init() error {
    vlRoot, err := VLPortableRoot()
    if err != nil { return fmt.Errorf("portable root: %w", err) }''', 'location initialization')
    s = replace(s, r'woxDataDirectory = path\.Join\(dirname, "\.wox"\)', 'woxDataDirectory = filepath.Join(vlRoot, "machine")', 'machine root')
    # Replace the complete selection block, leaving downstream initialization intact.
    s = replace(s, r'(?s)\} else if portableDir, ok := portableUserDataDirectory\(\); ok \{.*?\n\s*\}\n\s*l\.refreshDerivedPaths\(\)', '''} else {
        l.userDataDirectory = filepath.Join(vlRoot, "profile")
        l.portableUserData = true
    }
    l.refreshDerivedPaths()''', 'profile selection')
    # errors package may be used by ExpandHomeDir; all original helper functions retained.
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

def apply(root):
    changes = PATCHES
    prepared = {}
    for name, fn in changes.items():
        p = root/'wox.core'/name
        old = p.read_text(encoding='utf-8')
        new = fn(old)
        if fn(new) != new: raise ValueError('Non-idempotent patch')
        prepared[p] = new
    for p, new in prepared.items(): p.write_text(new, encoding='utf-8', newline='\n')
    print('Portable source contracts matched:', ', '.join(changes))

if __name__ == '__main__': apply(Path(sys.argv[1]))
