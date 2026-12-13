"""Check a China full release without replacing the installed copy. Optional isolated staging."""
import argparse, datetime, hashlib, json, pathlib, re, stat, urllib.request, zipfile
from guest import ROOT, check, run, put, C, LAB
from stage import ZIP,SHA

API='https://api.github.com/repos/ok-oldking/ok-wuthering-waves'
BASE='v3.8.28'
SOURCE=pathlib.Path.home()/'Documents'/'MuMu共享文件夹'/'Download'/ZIP
EVIDENCE=ROOT/'logs'/'evidence'
def metadata(endpoint):
    req=urllib.request.Request(API+'/'+endpoint,headers={'Accept':'application/vnd.github+json','User-Agent':'okww-local-version-check'})
    with urllib.request.urlopen(req,timeout=25) as f:
        return json.load(f)
def version(tag):
    if not re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+',tag):
        raise ValueError(tag)
    return tag
def analyze(tag,path):
    tag=version(tag)
    asset_name=f'ok-ww-win32-China-full-{tag}.zip'
    if path.name!=asset_name:raise ValueError(path)
    release=metadata('releases/tags/'+tag)
    if release['tag_name']!=tag or release['draft']:raise ValueError('release mismatch')
    asset=next(item for item in release['assets'] if item['name']==asset_name)
    with path.open('rb') as f:
        sha=hashlib.file_digest(f,'sha256').hexdigest()
    if asset['size']!=path.stat().st_size or asset['digest']!='sha256:'+sha:
        raise RuntimeError('GitHub asset checksum or byte count mismatch')
    if tag==BASE and sha!=SHA:raise ValueError('baseline changed')
    hashes={}; ignore_case=set()
    with zipfile.ZipFile(path) as z:
        if sum(o.file_size for o in z.infolist())>2_000_000_000:raise ValueError('archive size')
        for item in z.infolist():
            name=item.filename
            parts=name.rstrip('/').split('/')
            if (parts[0]!='ok-ww' or any(p in ('','.','..') for p in parts)
                    or any(ch in name for ch in '\r\n:\\') or stat.S_ISLNK(item.external_attr>>16)
                    or name.casefold() in ignore_case):
                raise ValueError(name)
            ignore_case.add(name.casefold())
            if item.is_dir():continue
            with z.open(item) as f:hashes[name]=hashlib.file_digest(f,'sha256').hexdigest()
        base='ok-ww/data/apps/ok-ww/'
        for rel in ('python/pythonw.exe','python/python.exe','working/main.py','working/config.py','app.json'):
            if base+rel not in hashes: raise RuntimeError('release layout changed: '+rel)
        config=z.read(base+'working/config.py').decode('utf8')
        if tag not in config:raise ValueError('config version mismatch')
        requirements=z.read(base+'working/requirements.txt').decode('utf8')
        selected=[x for x in requirements.splitlines() if x.startswith(('ok-','openvino-minimal','onnxocr-','numpy==','pynput==','pywin32=='))]
        markers={k:k in config for k in ('BitBlt_RenderFull','PostMessage','Pynput','use_openvino','child_session')}
    return dict(tag=tag,asset=asset_name,download=asset['browser_download_url'],published_utc=release['published_at'],
        github_api=API+'/releases/tags/'+tag,verified_sha256=sha,size=asset['size'],files=len(hashes),
        requirements=selected,config_tokens=markers),hashes
def verify_guest(root,hashes):
    # root is a validated internal directory; no user-provided shell paths.
    lines=run('cd '+root+' && "$L/bin/busybox" find ok-ww -type f -print0 | "$L/bin/busybox" xargs -0 -n 100 sha256sum',timeout=180)
    actual={line[66:]:line[:64] for line in lines.decode('utf8').splitlines() if len(line)>66}
    if any(actual.get(k)!=v for k,v in hashes.items()):raise RuntimeError('candidate verification failed')
    return len(hashes)
def stage(tag,archive,hashes):
    version(tag)
    if tag==BASE:raise ValueError('never stage the baseline here')
    check()
    dir=C+'/OKWW-Checks/'+tag
    temp='"$L/release-'+tag+'"'
    if run('test -d '+dir+' && echo yes || true').strip():
        return verify_guest(dir,hashes)
    run('test ! -e '+dir+' && test ! -e '+temp)
    # Private app storage only. The release is never copied into shared Download.
    put(archive.name,archive.read_bytes())
    run('set -e; umask 077; mkdir -p '+C+'/OKWW-Checks; mkdir '+temp+'; "$L/bin/busybox" unzip -q "$L/'+archive.name+'" -d '+temp,timeout=180)
    n=verify_guest(temp,hashes)
    run('test ! -e '+dir+' && mv '+temp+' '+dir)
    return n
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tag',type=version,nargs='?',default='v3.8.30')
    p.add_argument('--stage',action='store_true',help='Stage a separate version under C:\\OKWW-Checks only')
    args=p.parse_args()
    candidate=ROOT/'cache'/'releases'/f'ok-ww-win32-China-full-{args.tag}.zip'
    baseline,a=analyze(BASE,SOURCE)
    future,b=analyze(args.tag,candidate)
    diff=dict(added=sorted(b.keys()-a.keys()),removed=sorted(a.keys()-b.keys()),changed=sorted(k for k in a.keys()&b.keys() if a[k]!=b[k]))
    now=datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    entry=dict(time=now,baseline=baseline,candidate=future,comparison=diff)
    print('GitHub SHA256 verified:',baseline['tag'],future['tag'],{k:len(v) for k,v in diff.items()},flush=True)
    out=EVIDENCE/('release-check-'+args.tag+('-guest' if args.stage else '')+'.json')
    if args.stage:
        entry['verified_guest_files']=stage(args.tag,candidate,b)
        print('Candidate files checked:',entry['verified_guest_files'])
    out.write_text(json.dumps(entry,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(out)
if __name__=='__main__':main()
