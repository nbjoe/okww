"""Compare the independent host and guest evidence. No device needed."""
import json,math,re,statistics,sys
from pathlib import Path

EVIDENCE=Path(__file__).resolve().parents[1]/'logs/evidence'

def verify(host,guest,mode,count):
    codes=[line.split()[1:] for line in host if line.startswith('code ')]
    clicks=[line.split()[1:] for line in host if line.startswith('click ')]
    rows=[json.loads(line) for line in guest if line.startswith('{"index":')]
    if not any(line.startswith(f'done ack={count} errors=0 keys=0 ') for line in host):
        raise ValueError('host did not confirm all actions')
    if f'ocr complete {count}' not in guest or len(rows)!=count+1:
        raise ValueError('incomplete guest run')
    expected=[[str(i),row['digits']] for i,row in enumerate(rows)]
    if codes!=expected or len(set(r['digits'] for r in rows))!=count+1:
        raise ValueError('digit sequence differs from source')
    for i,row in enumerate(rows):
        if row['mode']!=mode or row['index']!=i or not re.fullmatch('[0-9]{8}',row['digits']):
            raise ValueError('invalid observation')
        if i and row['ms']<=rows[i-1]['ms']:raise ValueError('out of order')
    targets=[[str(i+1),'0',str(480+960*(int(r['digits'][-1])%2)),'810'] for i,r in enumerate(rows[:-1])]
    if targets!=clicks:raise ValueError('unexpected click order or coordinates')
    downs=[line.split()[1:] for line in host if line.startswith('down ')]
    if downs and downs!=[[str(i),*t[2:]] for i,t in enumerate(targets)]:
        raise ValueError('unexpected press coordinates')
    return rows

def summary(runs):
    steps=[r for run in runs for r in run[1:]]
    elapsed=sum(run[-1]['ms']-run[0]['ms'] for run in runs)
    def stats(key):
        a=sorted(r[key] for r in steps)
        return [round(v,2) for v in (statistics.median(a),a[math.ceil(.95*len(a))-1],a[-1])]
    return dict(clicks=len(steps),reads=sum(map(len,runs)),loops_s=round(len(steps)*1000/elapsed,2),
                capture_ms=stats('capture'),ocr_ms=stats('ocr'),feedback_ms=stats('feedback'),
                retries=sum(r['retries'] for run in runs for r in run))

def check(count,tags):
    groups={}
    for tag in tags:
        m=re.fullmatch(r'ocr_(full|roi)_\d+',tag)
        if not m:raise ValueError(tag)
        mode=m[1]
        def load(suffix):return (EVIDENCE/(tag+suffix)).read_text(encoding='utf8',errors='replace').splitlines()
        rows=verify(load('.log'),load('.txt'),mode,count)
        print(tag,summary([rows]))
        groups.setdefault(mode,[]).append(rows)
    if len(groups)==2:
        def sources(mode):return sorted(tuple(r['digits'] for r in run) for run in groups[mode])
        if sources('roi')!=sources('full'):raise ValueError('source sequences are not matched')
        for mode,runs in groups.items():print(mode,summary(runs))

if __name__=='__main__':
    if len(sys.argv)<3:raise SystemExit('remote_check.py count tag [tag ...]')
    check(int(sys.argv[1]),sys.argv[2:])
