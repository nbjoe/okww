"""Compare the independent host and guest evidence. No device needed."""
import json,math,re,statistics,sys
from pathlib import Path

EVIDENCE=Path(__file__).resolve().parents[1]/'logs/evidence'
PATTERNS=((97,-97),(32,-32),(65293,-65293),(65361,-65361),(65363,-65363),
          (98,-98),(99,-99)*3,(100,102,-102,-100),(65505,103,-103,-65505),(55,-55))

def verify_keys(host,rows,mode):
    expected=[]
    for index,row in enumerate(rows[:-1]):
        d=int(row['digits'][-1])
        pattern=PATTERNS[d] if mode=='matrix' else (48+d,-48-d)
        expected.extend((index,step,key) for step,key in enumerate(pattern))
    events=[tuple(map(int,line.split()[1:])) for line in host if line.startswith('key ')]
    if [e[:3] for e in events]!=expected:raise ValueError('missing, extra or reordered key event')
    if any(b[3]<a[3] for a,b in zip(events,events[1:])):raise ValueError('event clock')
    if any(line.startswith(('click ','down ','mismatch ')) for line in host):raise ValueError('unexpected input')
    if not any(line.startswith(f'done ack={len(rows)-1} errors=0 keys={len(events)//2} ') for line in host):
        raise ValueError('host keyboard confirmation incomplete')
    for index,step,key,ms in events:
        rows[index+1].setdefault('keys',[]).append((key,ms))

def verify_mix(host,guest,mode,count,*,partial=False):
    if partial and mode!='soak':raise ValueError('only the soak has checkpoints')
    if any(s.startswith(('unexpected ','mismatch ')) for s in host):
        raise ValueError('server detected unexpected event')
    drop=mode=='drop'
    n=count-int(drop)
    rows=[json.loads(s) for s in guest if s.startswith('{"index":')]
    codes=[s.split()[1:] for s in host if s.startswith('code ')]
    if partial:codes=codes[:n+1]
    if len(rows)!=n+1 or codes!=[[str(i),r['digits']] for i,r in enumerate(rows)]:
        raise ValueError('source or OCR sequence incomplete')
    events=[]
    for i,r in enumerate(rows):
        if r['index']!=i or r['mode']!=mode or not re.fullmatch('[0-9]{8}',r['digits']):
            raise ValueError('wrong index, mode or digits')
        if i and r['ms']<=rows[i-1]['ms']:raise ValueError('out of order')
        if i>=count:continue
        d=int(r['digits'][-1]);key=48+d;x=480+960*(d%2)
        events.extend([(i,0,key,0,0),(i,1,1,x,810)])
        if i<n:events.extend([(i,2,-1,x,810),(i,3,-key,0,0)])
    observed=[tuple(map(int,s.split()[1:])) for s in host if s.startswith('mixed ')]
    if partial:observed=observed[:4*n]
    if len(observed)!=len(events) or any(len(e)!=6 for e in observed):
        raise ValueError('missing, malformed or extra mixed event')
    if mode=='focus':
        for j in range(2,len(observed)-1,4):
            if observed[j][2]!=-1:
                a,b=events[j:j+2]
                events[j:j+2]=[(*a[:2],*b[2:]),(*b[:2],*a[2:])]
    if [e[:-1] for e in observed]!=events or any(b[-1]<a[-1] for a,b in zip(observed,observed[1:])):
        raise ValueError('mixed order, coordinates or timing')
    if mode=='soak' and rows[-1]['ms']<count*250:raise ValueError('soak ended early')
    if partial:return rows
    if 'reset 0 0 0' not in host or not any(s.startswith(f'done ack={n} errors=0 keys={count} ') for s in host):
        raise ValueError('session not clean')
    if drop:
        if f'cut {n} {key} 1' not in host or f'disconnect observed {n}' not in guest:
            raise ValueError('missing disconnect evidence')
    elif 'endstate 0 0 0' not in host or f'ocr complete {count}' not in guest:
        raise ValueError('stuck input or missing final confirmation')
    if mode in ('fault','focus') and [s for s in guest if s.startswith('cancelled ')]!=[f'cancelled {i}' for i in range(n)]:
        raise ValueError('missing cancellation evidence')
    return rows

def verify(host,guest,mode,count):
    if mode in ('mixed','fault','drop','soak','focus'):return verify_mix(host,guest,mode,count)
    codes=[line.split()[1:] for line in host if line.startswith('code ')]
    clicks=[line.split()[1:] for line in host if line.startswith('click ')]
    rows=[json.loads(line) for line in guest if line.startswith('{"index":')]
    if f'ocr complete {count}' not in guest or len(rows)!=count+1:
        raise ValueError('incomplete guest run')
    expected=[[str(i),row['digits']] for i,row in enumerate(rows)]
    if codes!=expected or len(set(r['digits'] for r in rows))!=count+1:
        raise ValueError('digit sequence differs from source')
    for i,row in enumerate(rows):
        if row['mode']!=mode or row['index']!=i or not re.fullmatch('[0-9]{8}',row['digits']):
            raise ValueError('invalid observation')
        if i and row['ms']<=rows[i-1]['ms']:raise ValueError('out of order')
    if mode in ('matrix','digits'):
        verify_keys(host,rows,mode)
        return rows
    if not any(line.startswith(f'done ack={count} errors=0 keys=0 ') for line in host):
        raise ValueError('host did not confirm all actions')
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
    result=dict(actions=len(steps),reads=sum(map(len,runs)),loops_s=round(len(steps)*1000/elapsed,2),
                capture_ms=stats('capture'),ocr_ms=stats('ocr'),feedback_ms=stats('feedback'),
                retries=sum(r['retries'] for run in runs for r in run))
    if 'keys' in steps[0]:
        result['pairs']=sum(len(r['keys'])//2 for r in steps)
        hold=[r['keys'][1][1]-r['keys'][0][1] for r in steps if r['keys'][0][0]==98]
        if hold:result['hold_ms']=[min(hold),statistics.median(hold),max(hold)]
    return result

def check(count,tags):
    groups={}
    for tag in tags:
        m=re.fullmatch(r'ocr_(full|roi|digits|matrix|mixed|fault|drop|soak|focus)_\d+',tag)
        if not m:raise ValueError(tag)
        mode=m[1]
        def load(suffix):return (EVIDENCE/(tag+suffix)).read_text(encoding='utf8',errors='replace').splitlines()
        rows=verify(load('.log'),load('.txt'),mode,count)
        print(tag,summary([rows]))
        groups.setdefault(mode,[]).append(rows)
    if set(groups)=={'full','roi'}:
        def sources(mode):return sorted(tuple(r['digits'] for r in run) for run in groups[mode])
        if sources('roi')!=sources('full'):raise ValueError('source sequences are not matched')
        for mode,runs in groups.items():print(mode,summary(runs))

if __name__=='__main__':
    if len(sys.argv)<3:raise SystemExit('remote_check.py count tag [tag ...]')
    check(int(sys.argv[1]),sys.argv[2:])
