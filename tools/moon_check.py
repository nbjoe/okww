"""Compare Moonlight OCR observations with the host's displayed sequence."""
import hashlib,json,sys,statistics,math
from pathlib import Path

def summarize(host,guest):
    source={}
    for line in host:
        if line.startswith('code '):
            _,i,digits=line.split()
            source[int(i)]=hashlib.sha256(digits.encode()).hexdigest()
    data=[json.loads(line) for line in guest if line.startswith('{"seq":') or line.startswith('{"finished":')]
    if not data or not data[-1].get('finished'):raise ValueError('incomplete capture')
    result=data.pop()
    if len(data)!=result['reads'] or not data:raise ValueError('missing observations')
    inverse={v:k for k,v in source.items()}
    mismatches=[(r['seq'],inverse.get(r['digest'])) for r in data if inverse.get(r['digest'])!=r['seq']]
    matches=[r for r in data if r['seq'] in source and source[r['seq']]==r['digest']]
    if not matches:raise ValueError('no matching digits')
    seen=set(r['seq'] for r in matches)
    span=set(range(min(seen),max(seen)+1))
    # Test a stricter policy offline without filtering the raw accuracy result.
    repeated={(a['seq'],a['digest']) for a,b in zip(data,data[1:])
              if a['seq']==b['seq'] and a['digest'] and a['digest']==b['digest']}
    def stats(key):
        a=sorted(r[key] for r in data)
        return [round(v,2) for v in (statistics.median(a),a[math.ceil(.95*len(a))-1],a[-1])]
    return {**result,'exact':len(matches),'distinct':len(seen),'first':min(seen),'last':max(seen),
            'mismatches_observed_source':mismatches,'confirmed_twice':len(repeated),
            'wrong_twice':sum(source.get(i)!=digest for i,digest in repeated),
            'missing_between':sorted(span-seen),'capture_ms':stats('capture'),'ocr_ms':stats('ocr'),
            'recognitions_s':round(len(data)/result['seconds'],2)}
if __name__=='__main__':
    tag=sys.argv[1]
    if not tag.isdigit():raise ValueError(tag)
    def read(name):
        return (Path(__file__).resolve().parents[1]/'logs/evidence'/('moon_'+name+'_'+tag+'.txt')).read_text(encoding='utf8',errors='replace').splitlines()
    print(summarize(read('codes'),read('capture')))
