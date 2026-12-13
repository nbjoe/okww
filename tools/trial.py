"""Run an isolated release in an already open OKWW-Test-01 Wine desktop.

First run release_check.py <tag> --stage after saving the official full ZIP locally.
Only our external launcher, tests and their outputs go to the sibling Test folder.
"""
import argparse, hashlib, json, shlex
from guest import C,ROOT,RF,LAB,put,run,check,active_desktop,start,adb
from release_check import EVIDENCE,version,BASE
def launch(tag,action):
    version(tag)
    if tag==BASE:raise ValueError('Use guest.py for the installed copy')
    manifest=json.loads((EVIDENCE/('release-check-'+tag+'-guest.json')).read_text(encoding='utf8'))
    if manifest['candidate']['tag']!=tag or manifest['verified_guest_files']!=manifest['candidate']['files']:
        raise ValueError('check candidate integrity first')
    home=C+'/OKWW-Checks/'+tag
    bindir=home+'/ok-ww/data/apps/ok-ww'
    tests=home+'/Test'
    base='C:\\OKWW-Checks\\'+tag
    app=base+r'\ok-ww\data\apps\ok-ww'
    work=base+r'\Test'
    py=app+r'\python\pythonw.exe'
    out=EVIDENCE/tag
    out.mkdir(exist_ok=True)
    check()
    run('test -f '+bindir+'/python/pythonw.exe && test -f '+bindir+'/working/config.py')
    def file(name,content,dest=tests,if_missing=False):
        path=dest+'/'+name
        put('trial-'+name,content)
        cond='test -e '+path+' || ' if if_missing else ''
        run('set -e; umask 077; mkdir -p '+dest+'; '+cond+'cp "$L/trial-'+name+'" '+path)
        if not if_missing and run('sha256sum '+path).split()[0].decode()!=hashlib.sha256(content).hexdigest():
            raise IOError(name)
    def collect(name):
        data=adb('exec-out','run-as','com.winlator','cat',RF+'/'+tests+'/'+name)
        if not data or b'No such file' in data[:200]:raise FileNotFoundError(name)
        if name.endswith('.json'):json.loads(data)
        if name.endswith('.png') and not data.startswith(b'\x89PNG'):raise ValueError(name)
        (out/name).write_bytes(data)
        print(name,len(data))
    if action=='prepare':
        for n in ['compat.py','desktop.py','pattern.py','vision_test.py','window_states.py','ocr_soak.py','loop_test.py']:
            file(n,(ROOT/'tools'/n).read_bytes())
        file('ui_config.json',b'{"language":"zh_CN","theme":"auto","backdrop":"none"}',bindir+'/working/configs',True)
        file('update-settings.json',b'{"mirrorchyan_rid":"okww","source":"github"}',bindir,True)
        code=(ROOT/'tools/OKWW-Test.cmd').read_text(encoding='utf8').split('"%APP%\\python\\python.exe"')[0]
        code=code.replace(r'C:\ok-ww\data\apps\ok-ww',app)
        code+='start "" "'+py+'" "'+work+'\\compat.py"\n'
        file('Trial.cmd',code.replace('\n','\r\n').encode('ascii'))
        run('test -e '+tests+'/noto.ttc || ln -s /system/fonts/NotoSansCJK-Regular.ttc '+tests+'/noto.ttc')
        print('Ready',work)
        return
    if action=='collect':
        for n in ['desktop-check.txt','ocr-trial-final.json','ocr-trial-run.log','ocr-trial-intervals.jsonl','screenstates.json','screenstates.log','screenstates.jsonl','bench720.json','bench720.log','bench720.jsonl','bench720-BitBlt_RenderFull.png','loop720.json','loop720.png','loop720.jsonl','loop720-reads.json','loop720.log']:
            collect(n)
        return
    print(active_desktop(),tag)
    run('test -f '+tests+'/Trial.cmd')
    active=run('ps -A -o ARGS').decode('utf8',errors='replace').splitlines()
    live=[line for line in active if line.lower().startswith('c:') and 'ok-ww' in line.lower() and 'pythonw.exe' in line.lower()]
    if live and action not in ('windows','close'):
        raise RuntimeError('An OK-WW UI or test is running. Wait for it to exit.')
    if action=='start':
        print(start('cmd /c '+shlex.quote(work+'\\Trial.cmd')))
        return
    args={'windows':['desktop.py'],'close':['desktop.py','close-ui'],'ocr':['ocr_soak.py','30','ocr-trial'],
        'states':['window_states.py','screenstates'],'bench':['vision_test.py','1280','720','bench720','8'],
        'loop':['loop_test.py','loop720','1280','100']}[action]
    if action in ('windows','close') and not any(s.startswith(py+' ') for s in live):
        raise RuntimeError('No candidate process')
    print(start(shlex.join([py,work+'\\'+args[0],*args[1:]])))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tag',type=version)
    p.add_argument('action',choices=['prepare','start','windows','close','ocr','states','bench','loop','collect'])
    o=p.parse_args()
    launch(o.tag,o.action)
