import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from toolchain import windows_toolchain

FIXTURE=(Path(__file__).parent/'fixtures/wox-windows-ci.yml').read_text()
EXPECTED={'node':'24','pnpm':'12.6.0','python':'3.11','uv_action':'10.0.1'}

class ToolchainTests(unittest.TestCase):
    def test_upstream_structure(self):
        self.assertEqual(windows_toolchain(FIXTURE),EXPECTED)
    def test_reordered_keys_and_comments(self):
        altered=FIXTURE.replace('uses: actions/setup-node@v6\n        with:\n          node-version: 24','with:\n          cache: npm\n          # comment between keys\n          node-version: 24\n        uses: actions/setup-node@v6')
        self.assertNotEqual(altered,FIXTURE)
        self.assertEqual(windows_toolchain(altered),EXPECTED)
    def test_inline_crlf_and_unquoted_version(self):
        altered=FIXTURE.replace('with:\n          node-version: 24','with: {node-version: "24"}').replace('"3.11"','3.10').replace('\n','\r\n')
        self.assertEqual(windows_toolchain(altered),dict(EXPECTED,python='3.10'))
    def test_future_numeric_versions(self):
        self.assertEqual(windows_toolchain(FIXTURE.replace('node-version: 24','node-version: 26').replace('12.6.0','13.0.1')),dict(EXPECTED,node='26',pnpm='13.0.1'))
    def test_reject_missing_or_dynamic_version(self):
        for value in ('${{ matrix.node }}','latest','24-not-a-version','[24, 26]'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                windows_toolchain(FIXTURE.replace('node-version: 24','node-version: '+value))
    def test_reject_duplicate_action(self):
        altered=FIXTURE.replace('      - name: Setup Python','      - uses: actions/setup-node@v6\n        with: {node-version: 26}\n      - name: Setup Python')
        with self.assertRaisesRegex(ValueError,'ambiguous'): windows_toolchain(altered)
    def test_reject_duplicate_key(self):
        with self.assertRaisesRegex(ValueError,'duplicate'): windows_toolchain(FIXTURE.replace('node-version: 24','node-version: 24\n          node-version: 26'))
    def test_reject_changed_build_contract(self):
        with self.assertRaisesRegex(ValueError,'recipe'): windows_toolchain(FIXTURE.replace('WINDOW_HOOK_REQUIRE_32=1',''))
    def test_reject_missing_windows_job(self):
        with self.assertRaisesRegex(ValueError,'AMD64'): windows_toolchain(FIXTURE.replace('build_windows_amd64:', 'other_windows:'))
