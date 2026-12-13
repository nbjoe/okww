"""Install or undo the x86_64 entry point on the development instance only."""
from device import *
import hashlib, xml.etree.ElementTree as ET
stock='9c1517392d5d1824cd64e8d26f7aed9fb28402b4fa23cbb24f564cf6e2608ca9'
pref='/data/data/com.winlator/shared_prefs/com.winlator_preferences.xml'
entry=RF+'/usr/local/bin/box64'
def install(undo=False):
    connect()
    if b'OKWW-Test-01' not in run('cat home/xuser-1/.container'): raise RuntimeError('wrong container')
    if b'XServerDisplayActivity' in adb('shell','dumpsys window | grep mCurrentFocus') or run('ps -A | grep -E "wineserver|wine-preloader" || true').strip():
        raise RuntimeError('exit Wine first')
    orig=run('sha256sum '+entry).split()[0].decode()
    if orig!=stock and b'OKWW_MUMU_WINE_V1' not in run('head -c 150 '+entry):
        raise RuntimeError('unexpected Box64 version')
    adb('shell','am force-stop com.winlator')
    raw=run('cat '+pref).replace(b'\r\n',b'\n')
    e=ET.fromstring(raw)
    if not run('test -e "$L/box64.stock" && echo yes || true').strip():
        if orig!=stock: raise RuntimeError('backup missing')
        run('cp -p '+entry+' "$L/box64.stock"')
    if run('sha256sum "$L/box64.stock"').split()[0].decode()!=stock: raise RuntimeError('bad backup')
    run('test -f "$L/prefs.stock.xml" || cp '+pref+' "$L/prefs.stock.xml"')
    if undo:
        prev=ET.fromstring(run('cat "$L/prefs.stock.xml"'))
    else:
        for name in ['launch.sh','wine-env.sh','fonts.conf']:
            put(name,(ROOT/'tools'/name).read_bytes().replace(b'\r\n',b'\n'))
        run('test -x "$L/bin/busybox" && test -x "$L/wine/bin/wine" && test -x "$L/lib/ld-linux-x86-64.so.2"')
    for key in ['box64_version','current_box64_version']:
        attr='string[@name="'+key+'"]'
        node=e.find(attr)
        if node is not None:
            if node.text not in ['0.4.4','okww-x64',None]: raise RuntimeError('unexpected '+key)
            e.remove(node)
        if undo:
            old=prev.find(attr)
            if old is not None:e.append(old)
        else:
            ET.SubElement(e,'string',name=key).text='okww-x64'
    put('prefs.next.xml',ET.tostring(e,encoding='utf-8',xml_declaration=True))
    source='box64.stock' if undo else 'launch.sh'
    run('set -e; cp "$L/'+source+'" "$L/entry.next"; chmod 700 "$L/entry.next"; mv "$L/entry.next" '+entry+'; chmod 600 "$L/prefs.next.xml"; mv "$L/prefs.next.xml" '+pref)
    print(run('sha256sum '+entry+'; grep box64 '+pref).decode())
    print(adb('shell','am start -W -n com.winlator/.MainActivity').decode())
if __name__=='__main__':
    if sys.argv[1:] not in (['install'],['undo']): raise SystemExit('entry.py install | undo')
    install(sys.argv[1]=='undo')
