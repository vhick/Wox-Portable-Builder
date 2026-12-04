"""Resolve stable source, record exact inputs, stage and verify distribution archives."""
import argparse, hashlib, json, os, re, shutil, struct, subprocess, sys, time, urllib.request, urllib.error, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from portable import PATCHES

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'work'; SRC=WORK/'upstream'; DIST=ROOT/'dist'; CONFIG=json.loads((ROOT/'config.json').read_text())
API='https://api.github.com/repos/'

def run(*args,cwd=ROOT,timeout=900):
    return subprocess.check_output([str(x) for x in args],cwd=cwd,text=True,stderr=subprocess.STDOUT,timeout=timeout).strip()

def api(path,token=False):
    headers={'Accept':'application/vnd.github+json','User-Agent':'Wox-VL-builder','X-GitHub-Api-Version':'2022-11-28'}
    if token and os.getenv('GH_TOKEN'): headers['Authorization']='Bearer '+os.environ['GH_TOKEN']
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(API+path,headers=headers),timeout=45) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code==404: raise
            if e.code not in (403,429,500,502,503,504) or i==3: raise
        except OSError:
            if i==3: raise
        time.sleep(2**i)

def stable(tag): return bool(re.fullmatch(r'v\d+\.\d+\.\d+',tag))
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def output(**kw):
    with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as f:
        for k,v in kw.items(): f.write(f'{k}={v}\n')
def record(): return json.loads((WORK/'record.json').read_text())
def save(r): (WORK/'record.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')

def resolve(a):
    WORK.mkdir(exist_ok=True); DIST.mkdir(exist_ok=True)
    repo=CONFIG['upstream']; tag=a.tag.strip()
    if tag and not stable(tag): raise ValueError('Only stable vX.Y.Z tags allowed')
    if tag: rel=api(repo+'/releases/tags/'+tag,True)
    else:
        releases=api(repo+'/releases?per_page=100',True)
        candidates=[x for x in releases if not x['draft'] and not x['prerelease'] and stable(x['tag_name'])]
        if not candidates: raise ValueError('No suitable stable release')
        rel=max(candidates,key=lambda x:tuple(map(int,x['tag_name'][1:].split('.'))))
    tag=rel['tag_name']
    if rel['draft'] or rel['prerelease'] or not stable(tag): raise ValueError('Not stable')
    commit=api(repo+'/commits/'+tag,True)['sha']
    if not re.fullmatch('[0-9a-f]{40}',commit): raise ValueError('Invalid commit')
    if SRC.exists(): raise ValueError('Use clean workspace; refusing to delete existing source')
    run('git','init',SRC); run('git','-C',SRC,'config','core.longpaths','true')
    run('git','-C',SRC,'remote','add','origin','https://github.com/'+repo+'.git')
    for i in range(3):
        try: run('git','-C',SRC,'fetch','--depth=1','origin',commit,timeout=300); break
        except subprocess.SubprocessError:
            if i==2: raise
            time.sleep(2**i)
    run('git','-C',SRC,'checkout','--detach',commit)
    if run('git','-C',SRC,'rev-parse','HEAD')!=commit: raise ValueError('Source mismatch')
    if (SRC/'.gitmodules').exists(): raise ValueError('New submodule contract requires review')
    license_paths=[p for p in SRC.iterdir() if p.is_file() and p.name.lower() in ('license','license.txt','license.md','copying')]
    if len(license_paths)!=1 or 'GNU GENERAL PUBLIC LICENSE' not in license_paths[0].read_text(errors='replace'): raise ValueError('License changed or missing')
    go=(SRC/'wox.core/go.mod').read_text(); go_ver=re.search(r'^go (\d+\.\d+(?:\.\d+)?)$',go,re.M).group(1)
    ci=(SRC/'.github/workflows/build-core.yml').read_text(); win=ci.split('  build_windows_amd64:\n',1)[1].split('  build_linux_amd64:\n',1)[0]
    def ci_version(action,key):
        m=re.search(r'uses:\s*'+re.escape(action)+r'@([^\s]+)\s+with:\s*'+re.escape(key)+r':\s*["\']?([\d.]+)',win)
        if not m: raise ValueError('Toolchain declaration changed: '+action)
        return m.group(2)
    node=ci_version('actions/setup-node','node-version'); pnpm=ci_version('pnpm/action-setup','version'); py=ci_version('actions/setup-python','python-version')
    uv=re.search(r'uses:\s*astral-sh/setup-uv@v(\d+\.\d+\.\d+)',win).group(1)
    projects=list((SRC/'wox.core/plugin/thirdparty/flow/dotnet/hostapp').glob('*.csproj'))
    if len(projects)!=1: raise ValueError('Flow host project contract changed')
    tfm=ET.parse(projects[0]).findtext('.//TargetFramework'); dotnet=re.match(r'net(\d+\.\d+)-windows',tfm).group(1)+'.x'
    version=(SRC/'wox.core/updater/version.go').read_text()
    if not re.search(r'CURRENT_VERSION\s*=\s*"'+re.escape(tag[1:])+r'"',version): raise ValueError('Release version/source mismatch')
    if 'WINDOW_HOOK_REQUIRE_32=1' not in win or 'make build' not in win: raise ValueError('Windows build recipe changed')
    builder=run('git','rev-parse','HEAD'); builder_tree=run('git','rev-parse','HEAD^{tree}')
    r={'upstream':repo,'tag':tag,'commit':commit,'release_id':rel['id'],'builder_commit':builder,'builder_tree':builder_tree,'revision':CONFIG['revision'],'mode':a.mode,'engine':a.engine if a.mode!='NATIVE' else 'none','go':go_ver,'node':node,'pnpm':pnpm,'python':py,'uv_action':uv,'dotnet':dotnet,'license':license_paths[0].name,'shared':CONFIG['shared']}
    fingerprint=hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest(); r['fingerprint']=fingerprint
    r['release_tag']=f"portable-{tag}-{CONFIG['revision']}-{fingerprint[:12]}-{a.mode.lower()}-{r['engine']}"
    save(r)
    # Skip an existing production release only, never an unvalidated cache.
    skip=False
    if not a.force:
        try:
            existing=api(os.environ['GITHUB_REPOSITORY']+'/releases/tags/'+r['release_tag'],True)
            names=[x['name'] for x in existing['assets']]; skip=not existing['draft'] and not existing['prerelease'] and any(n.endswith('-Source.zip') for n in names) and (a.mode=='PORTABLEAPPS' or any(n.endswith('-Native.zip') for n in names)) and (a.mode=='NATIVE' or (any(n.endswith('-WoxPortable.vl.zip') for n in names) and any(n.endswith('.paf.exe') for n in names)))
        except urllib.error.HTTPError as e:
            if e.code!=404: raise
    output(skip=str(skip).lower(), node=node,pnpm=pnpm,python=py,dotnet=dotnet,tag=r['release_tag'],fingerprint=fingerprint,revision=CONFIG['revision'])
    print(json.dumps(r,indent=2))

def pe(path):
    with path.open('rb') as f:
        if f.read(2)!=b'MZ': raise ValueError('Not PE: '+str(path))
        f.seek(60); pos=struct.unpack('<I',f.read(4))[0]; f.seek(pos)
        if f.read(4)!=b'PE\0\0' or struct.unpack('<H',f.read(2))[0]!=0x8664: raise ValueError('Not x64 PE: '+str(path))

def archive(root,dest):
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(root.rglob('*')):
            if p.is_symlink(): raise ValueError('Unexpected symlink')
            z.write(p,p.relative_to(root.parent).as_posix())
    with zipfile.ZipFile(dest) as z:
        if z.testzip(): raise ValueError('ZIP CRC failure')
        if not z.namelist(): raise ValueError('Empty ZIP')

def stage(a):
    r=record(); version=r['tag'][1:]; stem=f"Wox-{version}-{r['revision']}-{r['fingerprint'][:12]}"
    candidates=[p for p in (SRC/'release').glob('*.exe') if re.fullmatch(r'wox[-_.].*(?:windows|win).*(?:amd64|x64).*\.exe',p.name,re.I)]
    if len(candidates)!=1: raise ValueError('Ambiguous/missing Windows release output: '+str(candidates))
    binary=candidates[0]; pe(binary)
    r['binary_sha256']=sha(binary); r['toolchain']=json.loads((WORK/'tools.json').read_text()); r['validation']='source-patched, compiled, static PE; runtime report separate'
    # Complete corresponding source from the exact patched tracked tree, plus builder inputs.
    for rel in ('wox.core/'+name for name in PATCHES):
        run('git','-C',SRC,'add','--',rel)
    tree=run('git','-C',SRC,'write-tree'); r['patched_tree']=tree
    srczip=DIST/(stem+'-Source.zip'); run('git','-C',SRC,'archive','--format=zip','--prefix=Wox-source/','-o',srczip,tree)
    with zipfile.ZipFile(srczip,'a',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(ROOT.rglob('*')):
            rel=p.relative_to(ROOT)
            if p.is_file() and rel.parts[0] not in ('.git','work','dist') and '__pycache__' not in rel.parts: z.write(p,'Builder/'+rel.as_posix())
        z.writestr('BUILD-RECORD.json',json.dumps(r,indent=2))
    r['source_asset']=srczip.name; r['source_sha256']=sha(srczip)
    def common(folder):
        shutil.copy2(SRC/r['license'],folder/'LICENSE-upstream.txt')
        (folder/'BUILD-RECORD.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
        (folder/'README.txt').write_text('Independent Wox build. Corresponding source: '+srczip.name+' (same release/artifacts). Quit before updating. Keep User (native) or Data (PortableApps). See builder README. No automatic upstream binary updates.\n',encoding='utf-8')
    if r['mode'] in ('NATIVE','BOTH'):
        native=WORK/'stage'/'WoxPortable'; native.mkdir(parents=True); (native/'User').mkdir(); shutil.copy2(binary,native/'Wox.exe'); common(native)
        archive(native,DIST/(stem+'-Native.zip'))
    if r['mode'] in ('PORTABLEAPPS','BOTH'):
        appid=CONFIG['app_id']; paf=WORK/'stage'/appid; app=paf/'App'/'Wox'; info=paf/'App'/'AppInfo'; app.mkdir(parents=True); info.mkdir(); (paf/'Data'/'User').mkdir(parents=True); (paf/'App'/'DefaultData').mkdir(); (paf/'Other'/'Source').mkdir(parents=True)
        shutil.copy2(binary,app/'Wox.exe'); launcher=WORK/'WoxPortable.exe'; pe(launcher); shutil.copy2(launcher,paf/launcher.name)
        for n in ('appicon.ico','appicon_16.png','appicon_32.png','appicon_128.png'): shutil.copy2(WORK/n,info/n)
        (info/'Launcher').mkdir(); (info/'Launcher'/'WoxPortable.ini').write_text('[Launch]\nProgramExecutable=Wox\\Wox.exe\nDirectoryMoveOK=yes\nSupportsUNC=no\n',encoding='utf-8')
        (info/'appinfo.ini').write_text(f'''[Format]\nType=PortableApps.comFormat\nVersion=3.9\n[Details]\nName=Wox Portable (VL)\nAppID={appid}\nBaseAppName=Wox\nPublisher=Wox authors & independent VL packaging\nHomepage=https://github.com/{os.environ['GITHUB_REPOSITORY']}\nCategory=Utilities\nDescription=Cross-platform application launcher\nLanguage=Multilingual\n[License]\nShareable=true\nOpenSource=true\nFreeware=true\nCommercialUse=true\n[Version]\nPackageVersion={version}.1\nDisplayVersion={version} ({r['revision']})\n[Control]\nIcons=1\nStart=WoxPortable.exe\n''',encoding='utf-8')
        help=paf/'help.html'
        if not help.exists(): help.write_text(f'<!doctype html><meta charset="utf-8"><title>Wox Portable (VL)</title><h1>Wox Portable (VL)</h1><p>Start WoxPortable.exe. Settings and machine data reside in Data/User. Exit before updating. Independent releases: <a href="https://github.com/{os.environ["GITHUB_REPOSITORY"]}/releases">GitHub releases</a>.</p><p><a href="https://www.woxlauncher.com/">Upstream support</a>. Not an official PortableApps.com package.</p>',encoding='utf-8')
        common(paf); shutil.copy2(ROOT/'launcher/main.go',paf/'Other'/'Source'/'main.go'); archive(paf,DIST/(stem+'-'+appid+'.zip'))
    save(r); output(tag=r['release_tag'],source=srczip.name)

def checksums():
    files=sorted(p for p in DIST.iterdir() if p.is_file() and p.suffix in ('.zip','.exe'))
    if not files: raise ValueError('No outputs')
    (DIST/'SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in files),encoding='utf-8')
    print((DIST/'SHA256SUMS.txt').read_text())

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('cmd',choices=['resolve','stage','checksums']); p.add_argument('--tag',default=''); p.add_argument('--mode',choices=['NATIVE','PORTABLEAPPS','BOTH'],default='NATIVE'); p.add_argument('--engine',choices=['custom-nsis','official'],default='custom-nsis'); p.add_argument('--force',action='store_true'); a=p.parse_args()
    try: {'resolve':resolve,'stage':stage,'checksums':lambda _:checksums()}[a.cmd](a)
    except subprocess.CalledProcessError as e: print(e.output,file=sys.stderr); raise
