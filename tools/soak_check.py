"""Collect and independently check paired 1080p ROI / OCR trials, including interrupted runs.

    python tools/soak_check.py 1080roi --collect
    python tools/soak_check.py 1080retryroi --collect
    python tools/soak_check.py 1080retryroi
"""
import argparse
import hashlib
import json
import math
import re
import statistics
from datetime import datetime,timedelta
from pathlib import Path

DIR=Path(__file__).resolve().parents[1]/'logs'/'evidence'
CLICK=[1770,426]
def require(ok,msg):
    if not ok:raise ValueError(msg)
def digest(data):
    return hashlib.sha256(data).hexdigest()
def names(key):
    require(re.fullmatch(r'1080[a-z0-9]*roi',key),'use a dedicated ROI trial name')
    st='stability'+key
    ocr='ocr-'+key
    return [st+ext for ext in ('.log','.jsonl','-intervals.jsonl','-actions.json','.json')]+[
        ocr+ext for ext in ('-run.log','-intervals.jsonl','-final.json')]
def collect(key,folder=DIR,checkpoint=False):
    from guest import check,TOOLS,run,adb,RF
    check()
    wanted=names(key)
    live=run('ps -A -o ARGS').decode(errors='replace').splitlines()
    require(checkpoint or not any(key in line and 'python' in line.lower() for line in live),
            'trial still running; do not replace an archive with an in-progress snapshot')
    if checkpoint:
        wanted=[name for name in wanted if name.endswith('-intervals.jsonl')]
    remote=run('cd '+TOOLS+' && for f in '+' '.join(wanted)+'; do if [ -f "$f" ]; then sha256sum "$f"; fi; done')
    verified={}
    for row in remote.decode('ascii').splitlines():
        checksum,name=row.split()
        require(name in wanted,'unexpected file name')
        data=adb('exec-out','run-as','com.winlator','cat',RF+'/'+TOOLS+'/'+name)
        if checkpoint and digest(data)!=checksum:
            checksum=run('sha256sum '+TOOLS+'/'+name).split()[0].decode()
        require(checksum==digest(data),'transfer mismatch: '+name)
        path=folder/name
        require(not path.exists() or digest(path.read_bytes())==checksum,'different file already saved: '+name)
        verified[name]=data
    require(verified,'no trial files found')
    for name,data in verified.items():
        dest=folder/name
        if not dest.exists():
            with dest.open('xb') as out:out.write(data)
        print('verified',name,len(data))
    return verified

def rows(path):
    # Do not modify or count a truncated trailing line on an interrupted run.
    raw=path.read_bytes()
    lines=[line for line in raw.splitlines() if line.strip()]
    result=[]
    for i,line in enumerate(lines):
        try:result.append(json.loads(line))
        except (UnicodeDecodeError,json.JSONDecodeError):
            if i<len(lines)-1 or raw.endswith(b'\n'):raise
            return result,True
    return result,False

def triplet(values):
    xs=sorted(values)
    return [round(statistics.median(xs),2),round(xs[math.ceil(.95*len(xs))-1],2),round(xs[-1],2)]

def verify_feedback(raw,events,d):
    start,end=raw['start'],raw['end']
    sent,acks=raw['sent'],raw['visual_ack_ms']
    paints={e[2]:e[0] for e in events if e[1]=='paint'}
    presses=[e for e in events if e[1]=='press']
    releases=[e for e in events if e[1]=='release']
    require(abs((end-start)-d['duration'])<.001,'timing mismatch')
    require(len(sent)==d['sent'] and len(acks)==d['visual_ack'],'feedback counts')
    require(round(sum(start<=x<=end for x in paints.values())/(end-start),2)==d['source_fps'],'paint count')
    if not (len(presses)==len(releases)==len(sent)==len(acks)>0):
        return {'all_pairs_verified':False,'problem':'different event counts'}
    capture_to_down=[];paint_to_down=[];send_to_down=[];ordered=0
    for i,(s,ack,down,up) in enumerate(zip(sent,acks,presses,releases)):
        t,read,k=s
        next_action=sent[i+1][0] if i+1<len(sent) else end
        require(k in paints,'captured frame not present in paint log')
        if (start<=read<=t<=down[0]<=up[0]<=t+ack/1000<=next_action
                and down[2:]==up[2:]==CLICK and paints[k]<=t):
            ordered+=1
        capture_to_down.append((down[0]-read)*1000)
        send_to_down.append((down[0]-t)*1000)
        paint_to_down.append((down[0]-paints[k])*1000)
    for metric,values in [('from_capture_start_to_press_ms',capture_to_down),
                          ('from_paint_to_press_ms',paint_to_down),
                          ('from_send_to_visible_ack_ms',acks)]:
        require(triplet(values)==d[metric],'timing mismatch: '+metric)
    elapsed=[s[0]-start for s in sent]
    result=dict(all_pairs_verified=ordered==len(sent),ordered_pairs=ordered,
                first_click_s=round(elapsed[0],3),last_click_s=round(elapsed[-1],3),
                send_to_press_ms=triplet(send_to_down),send_to_ack_ms=triplet(acks))
    if d.get('input_schedule')=='distributed':
        groups=[]
        for t0 in range(0,600,120):
            ix=[i for i,x in enumerate(elapsed) if t0<=x<t0+120]
            group=dict(start_s=t0,count=len(ix))
            if ix:
                group.update(send_to_press_ms=triplet([send_to_down[i] for i in ix]),
                             send_to_ack_ms=triplet([acks[i] for i in ix]))
            groups.append(group)
        result.update(groups=groups,all_intervals_covered=all(g['count']==20 for g in groups),
                      max_schedule_lag_ms=round(max((x-(i+.5)*6)*1000 for i,x in enumerate(elapsed)),2))
    return result

def audit(key,folder=DIR):
    listed=names(key)
    log,source,interval,actions,final,ocrlog,ocrinterval,ocrfinal=[folder/name for name in listed]
    hashes={p:digest((folder/p).read_bytes()) for p in listed if (folder/p).exists()}
    data=dict(trial=key,sha256=hashes,missing_files=[p for p in listed if p not in hashes
              and not (p.endswith('-actions.json') and key=='1080roi')],
              truncated_tail=[],capture={},ocr={})
    def lines(path):
        if not path.exists():return []
        values,cut=rows(path)
        if cut:data['truncated_tail'].append(path.name)
        return values
    blocks=lines(interval)
    events=lines(source)
    osamples=lines(ocrinterval)
    cap=data['capture'];ocr=data['ocr']
    if blocks:
        prev=0
        for row in blocks:
            require(row['elapsed']>prev,'time did not increase')
            require(row['samples']==row['valid']+row['invalid'],'invalid frame counts')
            require(0<=row['matched']<=row['distinct']<=row['valid'],'invalid matching counts')
            require(row['acked']<=row['sent'],'more feedback than clicks')
            prev=row['elapsed']
        cap.update({k:sum(x[k] for x in blocks) for k in ('samples','invalid','valid','distinct','matched')})
        cap.update(blocks=len(blocks),seconds=blocks[-1]['elapsed'],sent=blocks[-1]['sent'],acked=blocks[-1]['acked'],
                   distinct_fps=round(cap['distinct']/blocks[-1]['elapsed'],2),
                   duplicate=cap['valid']-cap['distinct'])
        if len(blocks)>=8:
            for key_name,group,zero in [('first_four',blocks[:4],0),('last_four',blocks[-4:],blocks[-5]['elapsed'])]:
                seconds=group[-1]['elapsed']-zero
                unique=sum(row['distinct'] for row in group)
                cap[key_name]=dict(seconds=round(seconds,2),distinct=unique,distinct_fps=round(unique/seconds,2))
    if events:
        press=[e for e in events if e[1]=='press']
        release=[e for e in events if e[1]=='release']
        cap.update(presses=len(press),releases=len(release),presses_on_button=sum(e[2:]==CLICK for e in press),
            other_presses=sum(e[2:]!=CLICK for e in press),keydowns=sum(e[1]=='down' for e in events),
            keyups=sum(e[1]=='up' for e in events),paints=sum(e[1]=='paint' for e in events),
            source_closed=events[-1][1]=='done')
        paint=[e[0] for e in events if e[1]=='paint']
        if len(paint)>1:
            gaps=[(t-s,s-paint[0]) for s,t in zip(paint,paint[1:])]
            dt,at=max(gaps)
            cap.update(max_paint_gap_ms=round(1000*dt,2),max_gap_after_first_paint_s=round(at,2),
                       paint_gaps_over_100ms=sum(t>.1 for t,_ in gaps))
    if osamples:
        count=0
        for row in osamples:
            require(row['count']>count and sum(v[1] for v in row['stats'].values())==row['count'],'OCR count')
            require(all(0<=v[0]<=v[1] for v in row['stats'].values()),'OCR accuracy')
            count=row['count']
        last=osamples[-1]
        ocr.update(seconds_at_last_checkpoint=last['elapsed'],count_at_last_checkpoint=count,
                   correct_at_last_checkpoint=sum(v[0] for v in last['stats'].values()))
        ocr['max_ms_in_logged_windows']=max(r['ms_last60']['max'] for r in osamples)
    cap['finished']=False
    ocr['finished']=False
    if final.exists():
        d=json.loads(final.read_bytes())
        for field,value in [('samples','pulls'),('valid','valid'),('invalid','invalid'),('matched','matched'),
                           ('distinct','distinct'),('sent','sent'),('acked','visual_ack'),
                           ('presses','press'),('releases','release'),('presses_on_button','positions_ok')]:
            require(cap[field]==d[value],'summary mismatch: '+field)
        require(abs(cap['seconds']-d['duration'])<.05,'missing capture interval')
        require(d['button']==CLICK and d['read_area']==[0,380,1920,320],'unexpected region')
        require(round(d['distinct']/d['duration'],2)==d['distinct_fps'],'effective rate')
        cap['finished']=d['duration']>=599.9 and cap['source_closed'] and 'fixture exit 0' in log.read_text(encoding='utf8')
        if actions.exists():data['feedback']=verify_feedback(json.loads(actions.read_bytes()),events,d)
    if ocrfinal.exists():
        o=json.loads(ocrfinal.read_bytes())
        require(sum(x[1] for x in o['accuracy'].values())==o['total'],'OCR final total')
        require(o['total']>=ocr['count_at_last_checkpoint'] and o['duration_goal']==635,'OCR duration or count')
        require(all(o['accuracy'][label][1]>=pair[1] and o['accuracy'][label][0]>=pair[0]
                    for label,pair in osamples[-1]['stats'].items()),'OCR checkpoints disagree')
        ocr.update(total=o['total'],seconds=o['elapsed'],correct=sum(v[0] for v in o['accuracy'].values()))
        ocr['finished']=o['elapsed']>=634.9 and 'finished' in ocrlog.read_text(encoding='utf8')
    if cap['finished'] and ocr['finished'] and 'timed_start' in o:
        capture_start=datetime.fromisoformat(d['start'])
        ocr_start=datetime.fromisoformat(o['timed_start'])
        data['overlap_verified']=(ocr_start<=capture_start and
            capture_start+timedelta(seconds=d['duration']+1)<=ocr_start+timedelta(seconds=o['elapsed']))
    data['complete']=bool(cap['finished'] and ocr['finished'] and not data['truncated_tail'] and not data['missing_files'])
    data['clean_input']=bool(data['complete'] and cap['sent']==cap['acked']==100
        and cap['other_presses']==cap['keydowns']==cap['keyups']==0
        and data.get('feedback',{}).get('all_pairs_verified'))
    return data

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('key')
    options=p.add_mutually_exclusive_group()
    options.add_argument('--collect',action='store_true')
    options.add_argument('--checkpoint',action='store_true',help='Take a read-only copy of current complete intervals, separate from final results')
    opts=p.parse_args()
    names(opts.key)
    folder=DIR
    if opts.checkpoint:
        folder=DIR/'checkpoints'/(opts.key+'-'+datetime.now().strftime('%Y%m%d-%H%M%S'))
        folder.mkdir(parents=True,exist_ok=False)
    if opts.collect or opts.checkpoint:collect(opts.key,folder,opts.checkpoint)
    result=audit(opts.key,folder)
    if not result['sha256']:raise SystemExit('no trial evidence')
    out=folder/('audit-'+opts.key+'.json')
    out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in result.items() if k!='sha256'},ensure_ascii=False))
    print(out)
