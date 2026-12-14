"""Exercise a deliberate TCP shutdown, fresh Viewer launch and clean OCR resumption."""
import json,sys,time,subprocess,secrets,re
import guest
from remote_check import EVIDENCE

def run(mode,count,seed):
    cmd=[sys.executable,'-X','utf8','tools/rfb_run.py','1920','60','direct','ocr',mode,str(count),str(seed)]
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True) as p:
        tag=None
        for line in p.stdout:
            print(line.rstrip(),flush=True)
            if re.fullmatch('ocr_'+mode+'_[0-9]+',line.strip()):tag=line.strip()
        if p.wait() or not tag:raise RuntimeError('failed '+mode+' session')
    return tag

def first(tag):
    lines=(EVIDENCE/(tag+'.log')).read_text().splitlines()
    return next(s for s in lines if s.startswith('code 0 '))

def recover(repetitions):
    guest.active_desktop()
    ledger=EVIDENCE/('recovery_'+str(time.time_ns())+'.jsonl')
    print(ledger.name,flush=True)
    for i in range(repetitions):
        seed=secrets.randbelow(2**30)+1
        before=run('drop',4,seed)
        cut=EVIDENCE/(before+'.log')
        if 'cut 3 ' not in cut.read_text() or 'reset 0 0 0' not in cut.read_text():
            raise RuntimeError('cannot verify disconnect cleanup')
        for _ in range(20):
            if not guest.run("ps -A -o NAME | grep -i '[T]igerVNC.exe' || true").strip():break
            time.sleep(.25)
        else:raise RuntimeError('old Viewer still running')
        after=run('mixed',20,seed+1)
        if first(before)==first(after):raise RuntimeError('old challenge repeated')
        row=dict(cycle=i+1,cut=before,resumed=after,confirmed=20)
        with ledger.open('a') as f:print(json.dumps(row),file=f)
        print(row,flush=True)

if __name__=='__main__':recover(3)
