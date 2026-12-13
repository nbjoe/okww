"""Start a diagnostic in the active Winlator desktop, including launches via Shortcuts."""
from device import *
import json, re, time
C='home/xuser-1/.wine/drive_c'
TOOLS=C+'/OKWW-Test'
WORK=C+'/ok-ww/data/apps/ok-ww/working'
def check():
    connect()
    container=json.loads(run('cat home/xuser-1/.container'))
    if container['name']!='OKWW-Test-01':raise RuntimeError('wrong container')
    return container['screenSize']
def copy(name, content):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+',name):raise ValueError(name)
    put(name,content)
    run('set -e; umask 077; mkdir -p '+TOOLS+'; cp "$L/'+name+'" '+TOOLS+'/'+name)
def entry_files():
    script=(ROOT/'tools/OKWW-Test.cmd').read_text().replace('\n','\r\n')
    regular=script.split('"%APP%\\python\\python.exe"')[0]+r'''start "" "%APP%\python\pythonw.exe" "%APP%\working\main.py"'''+'\r\n'
    if regular.count('pythonw.exe')!=1 or 'python.exe' in regular:
        raise RuntimeError('review the diagnostic command before preparing launchers')
    return {'OKWW-Test.cmd':script.encode('ascii'),'OKWW-Stock.cmd':regular.encode('ascii'),
            'compat.py':(ROOT/'tools/compat.py').read_bytes(),
            'OKWW.cmd':regular.replace(r'%APP%\working\main.py',r'C:\OKWW-Test\compat.py').encode('ascii')}
def deploy():
    size=check()
    if run("ps -A -o ARGS | grep -iE '^[C]:(.*)ok-ww.*pythonw?\\.exe' || true").strip():
        raise RuntimeError('Exit OK-WW and wait for current tests to finish before deploying.')
    put('wine-env.sh',(ROOT/'tools/wine-env.sh').read_bytes().replace(b'\r\n',b'\n'))
    for name,data in entry_files().items():copy(name,data)
    # The display fixture is a dependency of the capture / long-running tests.
    copy('pattern.py',(ROOT/'tools/pattern.py').read_bytes())
    run('if [ -f /system/fonts/NotoSansCJK-Regular.ttc ] && [ ! -e '+TOOLS+'/noto.ttc ]; then ln -s /system/fonts/NotoSansCJK-Regular.ttc '+TOOLS+'/noto.ttc; fi')
    ui=WORK+'/configs/ui_config.json'
    if not run('test -e '+ui+' && echo exists || true').strip():
        copy('ui_config.json',b'{"language":"zh_CN","theme":"auto","backdrop":"none"}')
        run('umask 077; mkdir -p '+WORK+'/configs; cp '+TOOLS+'/ui_config.json '+ui)
    print(size,'prepared')
def active_desktop():
    size=check()
    if run('readlink home/xuser').strip()!=b'xuser-1':
        raise RuntimeError('wrong active container')
    ps=run('ps -A -o ARGS').decode(errors='replace').splitlines()
    if not any(a.lower().startswith(r'c:\windows\winhandler.exe') for a in ps):
        raise RuntimeError('Please open OKWW-Test-01 first')
    matches=[m.groups() for a in ps if (m:=re.match(r'^C:\\windows\\system32\\explorer\.exe /desktop=(shell|nogui),(\d+x\d+)\b',a,re.I))]
    if len(matches)!=1 or matches[0][1]!=size:
        raise RuntimeError('Unexpected Wine desktop: '+str(matches))
    return ','.join(matches[0])
def start(args):
    cmd='wine explorer /desktop='+active_desktop()+' '+args
    script='L='+LAB+'; . "$L/wine-env.sh"; cd "$WINEPREFIX/drive_c/OKWW-Test" || exit 2; exec '+cmd
    return run('"$L/bin/busybox" setsid /system/bin/sh -c '+shlex.quote(script)+' </dev/null >>"$L/guest.log" 2>&1 & echo $!').decode().strip()
def launch(name):
    check()
    if name not in ('OKWW.cmd','OKWW-Stock.cmd','OKWW-Test.cmd'): raise ValueError(name)
    if run("ps -A -o ARGS | grep -iE '^[C]:(.*)ok-ww.*pythonw?\\.exe.*(main|compat)\\.py' || true").strip():
        raise RuntimeError('OK-WW is already running')
    print(start('cmd /c '+shlex.quote('C:\\OKWW-Test\\'+name)))
def script(path,*args):
    check()
    p=pathlib.Path(path)
    copy(p.name,p.read_bytes())
    return start(shlex.join([r'C:\ok-ww\data\apps\ok-ww\python\pythonw.exe','C:\\OKWW-Test\\'+p.name,*args]))
if __name__=='__main__':
    if sys.argv[1:] == ['prepare']: deploy()
    elif sys.argv[1:] == ['start']: launch('OKWW.cmd')
    elif sys.argv[1:] == ['stock']: launch('OKWW-Stock.cmd')
    elif sys.argv[1:] == ['diagnose']: launch('OKWW-Test.cmd')
    elif sys.argv[1:2]==['test'] and len(sys.argv)>2: print(script(*sys.argv[2:]))
    else: raise SystemExit('prepare | start | stock | diagnose | test path.py [args...]')
