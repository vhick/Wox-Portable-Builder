"""Installer-only: accept an explicitly identified prior release, exact hashes and matching manifest."""
import configparser, hashlib, json, os, re, shutil, stat, sys, zipfile
from pathlib import Path, PurePosixPath
from build import ROOT, WORK, DIST, CONFIG, sha, pe, api, run, output

def safe_extract(z, dest):
    # ZipInfo.filename is normalized by CPython on Windows (and may be
    # truncated at NUL). Validate the original central-directory name first.
    # Use ZIP's forward-slash convention on every operating system.
    seen=set()
    for i in z.infolist():
        name=i.orig_filename
        parts=name.removesuffix('/').split('/')
        if (name != i.filename or not name or '\\' in name or
                any(not part or part in ('.','..') or ':' in part or '\x00' in part
                    for part in parts) or stat.S_ISLNK(i.external_attr >> 16)):
            raise ValueError(f'Unsafe ZIP path: {name!r}')
        key=name.rstrip('/').casefold()
        if key in seen: raise ValueError('Duplicate ZIP path')
        seen.add(key)
    if z.testzip(): raise ValueError('Corrupt ZIP')
    z.extractall(dest)

def main():
    tag, name, expected, engine = (os.environ[k] for k in ('OLD_TAG','OLD_ASSET','OLD_SHA','INSTALL_ENGINE'))
    if not re.fullmatch(r'portable-[A-Za-z0-9.\-]+',tag) or not re.fullmatch(r'Wox-[A-Za-z0-9.\-]+-WoxPortable\.vl\.zip',name) or not re.fullmatch(r'[0-9a-fA-F]{64}',expected): raise ValueError('Invalid release identification')
    repo=os.environ['GITHUB_REPOSITORY']; release=api(repo+'/releases/tags/'+tag,True)
    if release['draft'] or release['prerelease']: raise ValueError('Not a production release')
    WORK.mkdir(exist_ok=True); DIST.mkdir(exist_ok=True)
    def fetch(asset, dest):
        if asset not in [x['name'] for x in release['assets']]: raise ValueError('Missing asset '+asset)
        run('gh','release','download',tag,'--repo',repo,'--pattern',asset,'--dir',dest)
        return dest/asset
    package=fetch(name,WORK)
    if sha(package).lower()!=expected.lower(): raise ValueError('ZIP hash mismatch')
    with zipfile.ZipFile(package) as z:
        if {PurePosixPath(n).parts[0] for n in z.namelist()}!={CONFIG['app_id']}: raise ValueError('AppID root mismatch')
        safe_extract(z,WORK/'stage')
    paf=WORK/'stage'/CONFIG['app_id']; r=json.loads((paf/'BUILD-RECORD.json').read_text())
    if r['release_tag']!=tag or r['upstream']!=CONFIG['upstream'] or not re.fullmatch(r'[0-9a-f]{40}',r['commit']): raise ValueError('Manifest identity mismatch')
    if api(CONFIG['upstream']+'/commits/'+r['tag'],True)['sha']!=r['commit']: raise ValueError('Upstream tag changed')
    ini=configparser.ConfigParser(); ini.read(paf/'App/AppInfo/appinfo.ini',encoding='utf-8')
    if ini['Details']['AppID']!=CONFIG['app_id'] or ini['Control']['Start']!='WoxPortable.exe' or ini['Version']['PackageVersion'].rsplit('.',1)[0]!=r['tag'][1:]: raise ValueError('Invalid metadata')
    if sha(paf/'App/Wox/Wox.exe')!=r['binary_sha256']: raise ValueError('Binary hash mismatch')
    pe(paf/'App/Wox/Wox.exe'); pe(paf/'WoxPortable.exe')
    if not (paf/'help.html').is_file() or any(p.is_file() for p in (paf/'Data').rglob('*')): raise ValueError('Missing help or private data in package')
    source=r['source_asset']
    if not re.fullmatch(r'Wox-[A-Za-z0-9.\-]+-Source\.zip',source): raise ValueError('Invalid source filename')
    src=fetch(source,DIST)
    if sha(src)!=r['source_sha256']: raise ValueError('Source digest mismatch')
    # Installer-only tag is distinct; previous source included for license compliance.
    newtag=tag+'-installer-'+CONFIG['revision']+'-'+engine
    output(tag=newtag); print('Validated previous package:',expected)
if __name__=='__main__':main()
