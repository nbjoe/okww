"""Audit a saved VNC soak locally. A snapshot never qualifies as a finished run."""
import argparse,json,re
from remote_check import EVIDENCE,summary,verify_mix

def audit(tag,count,partial):
    if not re.fullmatch(r'ocr_soak_[0-9]+',tag):raise ValueError('invalid tag')
    def load(ext):
        return (EVIDENCE/(tag+ext)).read_text(encoding='utf8',errors='replace').splitlines()
    guest=load('.txt')
    host=load('.log')
    if host.count('connected')!=1:raise ValueError('expected one connection')
    if partial:
        count=sum(s.startswith('{"index":') for s in guest)-1
        if count<1:raise ValueError('wait for a completed interval')
    rows=verify_mix(host,guest,'soak',count,partial=partial)
    data=summary([rows])
    alignments=[int(s.split()[2]) for s in guest if s.startswith('realigned ')]
    data.update(realigned_actions=len(alignments),extra_position_attempts=sum(alignments))
    pauses=[int(s.split()[2]) for s in guest if s.startswith('position pause ')]
    resumes=[int(s.split()[2]) for s in guest if s.startswith('position resumed ')]
    data.update(position_pauses=len(pauses),position_resumes=len(resumes))
    if not partial and sorted(set(pauses))!=sorted(resumes):raise ValueError('unresolved alignment')
    data.update(tag=tag,complete=not partial,seconds=round(rows[-1]['ms']/1000,3),
                max_gap_ms=round(max(b['ms']-a['ms'] for a,b in zip(rows,rows[1:])),2))
    samples=[json.loads(s) for s in load('.jsonl') if s.endswith('}')]
    data['checkpoints']=len(samples)
    if any(a['index']>=b['index'] for a,b in zip(samples,samples[1:])):
        raise ValueError('checkpoint did not progress')
    for sample in samples:
        i=sample['index']
        if i>=len(rows) or sample['ms']!=rows[i]['ms']:raise ValueError('snapshot differs from probe')
    for name in ('host','viewer','probe'):
        if name=='host':
            values=[s['host_kib'] for s in samples if name+'_kib' in s]
        else:
            records=[s['rss'][name] for s in samples if name in s['rss']]
            if len(set(r['pid'] for r in records))>1:raise ValueError('process changed: '+name)
            values=[r['kib'] for r in records]
        if values:
            data[name+'_MiB_first_last_peak']=[round(v/1024,2) for v in (values[0],values[-1],max(values))]
    data['periods']=[summary([rows[i:i+1201]]) for i in range(0,count,1200)]
    return data

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tag')
    p.add_argument('--count',type=int,default=7200)
    p.add_argument('--partial',action='store_true')
    opts=p.parse_args()
    result=audit(opts.tag,opts.count,opts.partial)
    if not opts.partial:
        (EVIDENCE/(opts.tag+'-audit.json')).write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps({k:v for k,v in result.items() if k!='periods'}))
