"""Compare the actual deployed files with the original ZIP. No registry or source changes."""
import hashlib,json,zipfile,datetime
from device import *
from stage import SHA, ZIP
def check():
    connect()
    if b'OKWW-Test-01' not in run('cat home/xuser-1/.container'):raise RuntimeError('wrong instance')
    archive=pathlib.Path.home()/'Documents'/'MuMu共享文件夹'/'Download'/ZIP
    with archive.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=SHA:raise ValueError('ZIP digest changed')
    with zipfile.ZipFile(archive) as z:
        items=[t for t in z.infolist() if not t.is_dir()]
        original={it.filename:hashlib.sha256(z.read(it)).hexdigest() for it in items}
        if len(original)!=6319:raise ValueError('not the tested payload')
    hashes=run('cd home/xuser-1/.wine/drive_c && "$L/bin/busybox" find ok-ww -type f -print0 | "$L/bin/busybox" xargs -0 -n 100 sha256sum',timeout=180)
    installed={line[66:]:line[:64] for line in hashes.decode('utf8').splitlines() if len(line)>66}
    changed=sorted(p for p,h in original.items() if p in installed and h!=installed[p])
    missing=sorted(set(original)-set(installed))
    added=sorted(set(installed)-set(original))
    report=dict(timestamp=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),zip=ZIP,sha256=SHA,
                archive_files=len(original),matched=len(original)-len(changed)-len(missing),changed=changed,
                missing=missing,added_files=len(added),extra_python_sources=[f for f in added if f.endswith('.py')])
    print(json.dumps(report,indent=2))
    if missing or changed:raise SystemExit(1)
if __name__=='__main__':check()
