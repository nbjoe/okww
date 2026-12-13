"""Rebuild only the original 11.3 Wine adapter for this MuMu '开发' container.
    python tools/runtime.py check
    python tools/runtime.py provision     # on a NEW, empty, stopped test container only
"""
from device import *
import json
from entry import stock, entry, pref
SOURCE={
    'bin/wine':'1d21e085e2febb15f3be3f6e51459cf5e6c543abece9b463773cc03eedab2263',
    'bin/wineserver':'f91a57493829473f3c08dc4f8976a47646b7df736c352c0359e26f2c1cb9784f',
    'lib/wine/x86_64-unix/wine':'87361900faf827a56dd5a6a592820bac30ee1d708c9c6c9cbc75b9c1dbe73fc4'}
ADAPTED={
    'wine/bin/wine':'9a5791d32d18170bd4ccbf90c61f10c64f4b31f7b62a22fc51c9b1a1669cbae3',
    'wine/bin/wineserver':'8136b6cbd6b463ee48a02a232b2b986577f1f9bb94babec4da1b8ac803c42e7b',
    'wine/lib/wine/x86_64-unix/wine':'57eca6b86e262d27dc0c7ac6f270648d5181dcffbd047076e03db265814a5a97',
    'bin/busybox':'7ae95c260622412ceba6eb9f45d68f616cdc091a1d71d6c0a08b5875bb2c31dd'}
ARCHIVES={
    'amd64.tar':'88e4a4d11b1867bd676048b33a90b20c756ea0220b56430d39caba16eabd1dea',
    'crypto.tar':'271c3ede1d11bdd259a06d2b1691f1fc87373bda9a526138e606ed180acdf39f',
    'busybox':ADAPTED['bin/busybox']}
PROFILE='home/xuser-1/.wine/drive_c/windows/system32/spool/drivers/color/srgb color space profile.icm'
ICC_HASH='384b832de3412066743b52a75ee906b6fb9fb8d9e09e936fc2c43223815c6e0a'
def digest(data):return hashlib.sha256(data).hexdigest()
def verify(prefix,expected):
    actual=run('sha256sum '+' '.join(shlex.quote(prefix+key) for key in expected)).decode().splitlines()
    if len(actual)!=len(expected):raise RuntimeError('incomplete digest output')
    for (key,value),s in zip(expected.items(),actual):
        if s.split()[0]!=value:raise ValueError('unexpected hash for '+prefix+key)
    print('OK:',prefix,len(expected),'files')
def original():
    connect()
    obj=json.loads(run('cat home/xuser-1/.container'))
    if (obj.get('id'),obj.get('name'))!=(1,'OKWW-Test-01'):raise RuntimeError('wrong test instance')
    print('container',obj['name'],obj['screenSize'],obj['dxwrapper'])
    verify('opt/wine/',SOURCE)
def caches():
    for name,sha in ARCHIVES.items():
        if digest((ROOT/'cache'/name).read_bytes())!=sha:raise ValueError('recheck '+name)
    print('OK: cached Debian bundles')
def provision():
    original();caches()
    verify('',{entry:stock,PROFILE:ICC_HASH})
    run('test ! -e "$L" && test ! -e home/xuser-1/.wine/drive_c/ok-ww && ! pidof wineserver')
    for n in ['amd64.tar','crypto.tar']:
        put(n,(ROOT/'cache'/n).read_bytes())
        run('set -e; umask 077; cd "$L"; tar xf '+n)
    put('bin/busybox',(ROOT/'cache/busybox').read_bytes())
    run(r'''set -e
umask 077
cd "$L"
chmod 700 "$L" bin bin/busybox lib
mkdir -p wine/bin wine/lib/wine
for d in i386-windows x86_64-windows; do ln -s "$R/opt/wine/lib/wine/$d" wine/lib/wine/; done
ln -s "$R/opt/wine/share" wine/
cp -a "$R/opt/wine/lib/wine/x86_64-unix" wine/lib/wine/
cp "$R/opt/wine/bin/wine" "$R/opt/wine/bin/wineserver" wine/bin/
for x in wine/bin/wine wine/bin/wineserver wine/lib/wine/x86_64-unix/wine; do
    lib/ld-linux-x86-64.so.2 --library-path "$L/lib" bin/patchelf --set-interpreter "$L/lib/ld-linux-x86-64.so.2" "$x"
done
echo "xuser:x:$(id -u):$(id -g):Winlator:$R/home/xuser:/system/bin/sh" > passwd
echo "xuser:x:$(id -g):xuser" > group
cp -a "$R/home/xuser-1/.wine" "$L/initial-wine"
''')
    verify(LAB+'/',ADAPTED)
    run('test ! -e "$L/srgb.icm" && mv '+shlex.quote(PROFILE)+' "$L/srgb.icm"')
    print('Prepared. Run entry.py install next.')
def check():
    original()
    values={**ADAPTED,'srgb.icm':ICC_HASH,'box64.stock':stock}
    for name in ('wine-env.sh','fonts.conf','launch.sh'):
        values[name]=digest((ROOT/'tools'/name).read_bytes().replace(b'\r\n',b'\n'))
    verify(LAB+'/',values)
    verify('',{entry:values['launch.sh']})
    run('test ! -e '+shlex.quote(PROFILE)+' && test -f "$L/initial-wine/system.reg" && test -f "$L/prefs.stock.xml"')
    print(run('grep box64 '+pref+'; . "$L/wine-env.sh"; wine --version').decode().strip())
    print(run('cd home/xuser-1/.wine/drive_c; ls -l windows/system32/icu*.dll; ls -l OKWW-Test/OKWW*.cmd; ps -A -o PID,ARGS | grep -Ei "[p]ythonw?\\.exe|[w]inhandler\\.exe" | cut -c1-150 || true').decode().strip())
def complete():
    """Read-only end-to-end layout checks for a fully deployed instance."""
    from guest import C, TOOLS, entry_files
    from icu import FILES
    from shortcut import file
    from xml.etree import ElementTree as ET
    check()
    prefs=ET.fromstring(run('cat '+pref))
    for key in ['box64_version','current_box64_version']:
        if prefs.findtext('string[@name="'+key+'"]')!='okww-x64':raise RuntimeError('wrong setting '+key)
    active=run('cat '+file).decode().splitlines()
    if not any(s.startswith('Exec=') and s.endswith(r' wine C:\\\\OKWW-Test\\\\OKWW.cmd') for s in active):
        raise ValueError('shortcut needs review')
    dlls={**FILES,'icuuc.dll':digest((ROOT/'cache/icuuc.dll').read_bytes())}
    verify(C+'/windows/system32/',dlls)
    verify(TOOLS+'/',{k:digest(data) for k,data in entry_files().items()})
    run('test -s "$L/desktop.stock" && test -s '+TOOLS+'/noto.ttc && test -f '+C+'/ok-ww/data/apps/ok-ww/working/main.py')
    print('OK: settings, shortcut, ICU, launchers, font and main.py')
if __name__=='__main__':
    if sys.argv[1:]==['check']:check()
    elif sys.argv[1:]==['complete']:complete()
    elif sys.argv[1:]==['provision']:provision()
    elif sys.argv[1:]==['cache']:caches()
    else:raise SystemExit('check | complete | cache | provision')
