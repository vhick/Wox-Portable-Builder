import io, sys, tempfile, unittest, zipfile
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from portable import patch_location, patch_privacy, patch_updater, patch_main, patch_deeplink
from build import stable, archive, pe
from repackage import safe_extract

class BuilderTests(unittest.TestCase):
    def test_stable(self):
        for v in ('v2.5.1','v10.20.300'): self.assertTrue(stable(v))
        for v in ('v2.5.1-beta','v2.5.1-alpha.1','nightly','v2.5.1-rc1','v2.5.1+build','2.5.1'): self.assertFalse(stable(v))
    def test_location(self):
        fixture='''func (l *Location) Init() error {
 dirname, err := os.UserHomeDir()
 if err != nil { return fmt.Errorf("failed to get user home dir: %w", err) }
 if woxDataDirectory == "" { woxDataDirectory = path.Join(dirname, ".wox") }
 if override != "" { l.userDataDirectory = override
 } else if portableDir, ok := portableUserDataDirectory(); ok {
 l.userDataDirectory = portableDir
 } else { l.userDataDirectory = "old"
 }
 l.refreshDerivedPaths()
 return nil
}
'''
        x=patch_location(fixture); self.assertIn('"machine"',x); self.assertIn('"profile"',x); self.assertIn('"Data", "User"',x); self.assertEqual(patch_location(x),x)
        with self.assertRaises(ValueError): patch_location(fixture.replace('os.UserHomeDir()', 'changed()'))
    def test_privacy(self):
        x=patch_privacy('home, err := os.UserHomeDir()\nif err != nil { return "", err }\nreturn filepath.Join(home, ".wox"), nil')
        self.assertIn('util.VLPortableRoot()',x); self.assertEqual(x,patch_privacy(x))
    def test_updater(self):
        x=patch_updater('func ManagedUpdateCommand() string {\nif util.IsHomebrewAppImage() { return "brew upgrade --cask wox" }\nreturn ""\n}')
        self.assertIn('independent portable builder',x); self.assertEqual(x,patch_updater(x))
    def test_main(self):
        x=patch_main('func main() {\n configureSupervisor()\n next()\n}'); self.assertLess(x.index('supervisor.SetDataDirectory'),x.index('configureSupervisor()')); self.assertEqual(x,patch_main(x))
    def test_protocol(self):
        x=patch_deeplink('func EnsureDeepLinkProtocolHandler(ctx context.Context) bool {\n registry.CreateKey()\n}'); self.assertIn('if IsWindows() { return false }',x); self.assertEqual(x,patch_deeplink(x))
    def test_changed_contracts(self):
        for fn in (patch_location,patch_privacy,patch_updater,patch_main,patch_deeplink):
            with self.assertRaises(ValueError): fn('changed source')
    def test_empty_directories(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t); root=p/'WoxPortable'; (root/'User/a/empty').mkdir(parents=True); (root/'User/sentinel').write_text('data'); archive(root,p/'out.zip')
            with zipfile.ZipFile(p/'out.zip') as z:
                self.assertIn('WoxPortable/User/a/empty/',z.namelist()); safe_extract(z,p/'extracted')
            self.assertTrue((p/'extracted/WoxPortable/User/a/empty').is_dir())
            self.assertEqual((p/'extracted/WoxPortable/User/sentinel').read_text(),'data')
    @staticmethod
    def raw_zip_name(name):
        # Write a safe same-length name, then replace both ZIP headers.
        # writestr() itself normalizes backslashes on Windows, so using it
        # directly for malformed filenames is not a portable test fixture.
        raw=name.encode('ascii')
        placeholder=b'Q'*len(raw)
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:
            z.writestr(placeholder.decode('ascii'),'x')
        data=buf.getvalue()
        if data.count(placeholder)!=2:
            raise AssertionError('Unexpected fixture ZIP header layout')
        return io.BytesIO(data.replace(placeholder,raw))

    def test_zip_traversal(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            for bad in ('../host','/absolute','X:/bad','foo\\bar','foo/../bar',
                        'foo/./bar','foo//bar','foo\x00bar','//host/share'):
                with self.subTest(name=bad):
                    with zipfile.ZipFile(self.raw_zip_name(bad)) as z:
                        self.assertEqual(z.infolist()[0].orig_filename,bad)
                        with self.assertRaisesRegex(ValueError,'Unsafe ZIP path'):
                            safe_extract(z,p/'out')
                    self.assertFalse((p/'out').exists())

    def test_windows_zip_normalization(self):
        # Exercise CPython's Windows separator normalization even on Linux.
        # Restore os.sep before touching actual filesystem paths.
        with tempfile.TemporaryDirectory() as t:
            dest=Path(t)/'out'
            with patch.object(zipfile.os,'sep','\\'):
                z=zipfile.ZipFile(self.raw_zip_name('foo\\bar'))
            with z:
                entry=z.infolist()[0]
                self.assertEqual(entry.filename,'foo/bar')
                self.assertEqual(entry.orig_filename,'foo\\bar')
                with self.assertRaisesRegex(ValueError,'Unsafe ZIP path'):
                    safe_extract(z,dest)
            self.assertFalse(dest.exists())

    def test_zip_duplicate_and_symlink(self):
        with tempfile.TemporaryDirectory() as t:
            dest=Path(t)/'out'
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,'w') as z:
                z.writestr('User/Test','x'); z.writestr('user/test','y')
            with zipfile.ZipFile(buf) as z:
                with self.assertRaisesRegex(ValueError,'Duplicate ZIP path'):
                    safe_extract(z,dest)
            buf=io.BytesIO()
            info=zipfile.ZipInfo('link'); info.create_system=3
            info.external_attr=0o120777 << 16
            with zipfile.ZipFile(buf,'w') as z: z.writestr(info,'../host')
            with zipfile.ZipFile(buf) as z:
                with self.assertRaisesRegex(ValueError,'Unsafe ZIP path'):
                    safe_extract(z,dest)
            self.assertFalse(dest.exists())

    def test_reject_fake_exe(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'fake.exe';p.write_text('not an executable')
            with self.assertRaises(ValueError):pe(p)
if __name__=='__main__':unittest.main()
