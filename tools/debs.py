"""Download a pinned subset of Debian trixie amd64. Never runs installer scripts."""
from pathlib import Path, PurePosixPath
import concurrent.futures as cf
import io, sys, urllib.request as net, lzma, tarfile, hashlib, json, time
ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT/'cache'/'debian'
BASE = 'https://deb.debian.org/debian/'
# From the Debian 13 signature verified in logs/evidence/23-signatures.txt
INDEX_SHA256 = 'be3d7d96a040eda0505c1808cccc67f183bbc05dff0842c50f88e6c396557412'
PACKAGES = """libc6 libgcc-s1 libstdc++6 patchelf libx11-6 libxext6 libxcb1 libxau6 libxdmcp6
libbsd0 libmd0 libxrender1 libxfixes3 libxi6 libxrandr2 libxcursor1 libxcomposite1
libxxf86vm1 libfontconfig1 libfreetype6 libexpat1 libpng16-16t64 zlib1g libbrotli1
libbz2-1.0 libnss-wrapper libxkbcommon0 libxinerama1""".split()
CRYPTO="""libgnutls30t64 libgmp10 libhogweed6t64 libnettle8t64 libp11-kit0 libtasn1-6 libunistring5 libidn2-0 libffi8""".split()

def download(url, digest):
    path = CACHE/url.split('/')[-1]
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
        return path
    for i in range(4):
        try:
            with net.urlopen(BASE + url, timeout=45) as f:
                data = f.read()
            if hashlib.sha256(data).hexdigest()!=digest:
                raise ValueError('SHA256 mismatch: '+url)
            path.write_bytes(data)
            print('verified', path.name, len(data),flush=True)
            return path
        except Exception as e:
            if i==3: raise
            print('retry', path.name,str(e),flush=True)
            time.sleep(1+i)

def packages(names,index=None):
    CACHE.mkdir(exist_ok=True,parents=True)
    if index is None:index=download('dists/trixie/main/binary-amd64/Packages.xz', INDEX_SHA256)
    found={}
    with lzma.open(index,'rt', encoding='utf-8') as src:
        for stanza in src.read().split('\n\n'):
            name=stanza.partition('\n')[0].removeprefix('Package: ')
            if name in names:
                fields=dict(line.split(': ',1) for line in stanza.splitlines() if ': ' in line and not line.startswith(' '))
                found[name]={key:fields[key] for key in ['Package','Version','Filename','SHA256','Size']}
    if set(names)-found.keys(): raise ValueError(set(names)-found.keys())
    return found

def data_tar(path):
    data = path.read_bytes()
    assert data.startswith(b'!<arch>\n')
    pos=8
    while pos+60<=len(data):
        name=data[pos:pos+16].rstrip()
        length=int(data[pos+48:pos+58])
        pos+=60
        if name.startswith(b'data.tar'):
            return tarfile.open(fileobj=io.BytesIO(data[pos:pos+length]),mode='r:*')
        pos+=length+length%2
    raise ValueError('missing payload: '+str(path))

def get(pkg):
    return download(pkg['Filename'],pkg['SHA256'])

def build(names,output):
    if not output.isalnum():raise ValueError(output)
    found=packages(names)
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        paths=list(pool.map(get,found.values()))
    with tarfile.open(ROOT/'cache'/(output+'.tar'),'w',format=tarfile.GNU_FORMAT) as out:
        for path in paths:
            with data_tar(path) as src:
                for item in src:
                    p = PurePosixPath(item.name)
                    if p.is_absolute() or '..' in p.parts: raise ValueError(p)
                    if str(p).startswith('usr/lib/x86_64-linux-gnu/') and '.so' in p.name:
                        target='lib/'+str(p.relative_to('usr/lib/x86_64-linux-gnu'))
                    elif str(p) in ('usr/bin/patchelf','usr/bin/tcc'):
                        target='bin/'+p.name
                    else: continue
                    if item.issym():
                        if '/' in item.linkname: continue
                        file=None
                    elif item.isfile(): file=src.extractfile(item)
                    else:continue
                    item.name=target
                    item.uid=item.gid=0
                    item.uname=item.gname=''
                    item.mode=0o700
                    out.addfile(item,file)
    (ROOT/'logs'/'evidence'/(output+'.json')).write_text(json.dumps(found,indent=2), encoding='utf8')
    print('built',output,flush=True)

def helpers():
    pkgs=packages(['busybox-static'])
    with data_tar(get(pkgs['busybox-static'])) as f:
        src=f.extractfile('./usr/bin/busybox')
        data=src.read()
        if not data.startswith(b'\x7fELF'):raise ValueError('expected static ELF')
        (ROOT/'cache'/'busybox').write_bytes(data)

def check_cache():
    """Check the pinned index, saved GPG result and every cached package. No downloads."""
    evidence=ROOT/'logs/evidence'
    sigs=(evidence/'23-signatures.txt').read_text(encoding='utf-8-sig').splitlines()
    keys={s.split()[-1] for s in sigs if s.startswith('[GNUPG:] VALIDSIG ')}
    if keys!={'B8B80B5B623EAB6AD8775C45B7C5D7D6350947F8','04B54C3CDCA79751B16BC6B5225629DF75B188BD',
              '41587F7DB8C774BCCF131416762F67A0B2C39DE4'}:
        raise ValueError('unexpected signer fingerprints')
    index=CACHE/'Packages.xz'
    entries=[s.split() for s in (CACHE/'InRelease').read_text(encoding='utf8').splitlines()
             if s.endswith(' main/binary-amd64/Packages.xz') and s.strip().startswith(INDEX_SHA256)]
    if entries!=[[INDEX_SHA256,str(index.stat().st_size),'main/binary-amd64/Packages.xz']]:
        raise ValueError('InRelease index hash mismatch')
    if hashlib.sha256(index.read_bytes()).hexdigest()!=INDEX_SHA256:raise ValueError('bad cached index')
    names=PACKAGES+CRYPTO+['busybox-static','tcc']
    found=packages(names,index)
    for package in found.values():
        path=CACHE/Path(package['Filename']).name
        if path.stat().st_size!=int(package['Size']) or hashlib.sha256(path.read_bytes()).hexdigest()!=package['SHA256']:
            raise ValueError('bad package: '+path.name)
    stored={}
    for name in ('amd64','crypto','helpers'):
        stored.update(json.loads((evidence/(name+'.json')).read_text(encoding='utf-8-sig')))
    if stored!=found:raise ValueError('package manifest mismatch')
    print('Checked recorded fingerprints:',len(keys))
    print('Pinned Packages.xz SHA-256:',INDEX_SHA256)
    print('Verified .deb sizes and SHA-256 against index and manifests:',len(found))

if __name__=='__main__':
    if sys.argv[1:]==['--check']:
        check_cache()
    elif sys.argv[1:]==['--bundle']:
        build(PACKAGES,'amd64')
        build(CRYPTO,'crypto')
        helpers()
    else:
        build(sys.argv[2:] or PACKAGES,sys.argv[1] if len(sys.argv)>1 else 'amd64')
