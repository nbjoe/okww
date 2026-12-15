"""Offline audit of read-only game observations and pointer-only comparison."""
import json
import statistics
from stream_check import ROOT, require
import re


def observation(rows,until,watch):
    require(rows and rows[-1]['finished'] and not any(r['finished'] for r in rows[:-1]),'missing or duplicate final observation')
    last=rows[-1]
    require(0<=last['at']-until<=4,'ended off schedule')
    counters=('seconds','at','frames','changes','hits','reads','labels','perfect','connect','invalid')
    for r in rows:
        require(all(r[k]>=0 for k in counters),'negative total')
        require(r['hits']<=r['frames'] and r['changes']<r['frames'],'bad frame counts')
        require(0<r['reads']<=r['frames'] and r['perfect']<=r['connect']<=r['reads'],'bad OCR counts')
        require(5*r['perfect']+r['connect']<=r['labels']<=5*r['reads']+r['perfect'],'bad label total')
    for a,b in zip(rows,rows[1:]):
        require(all(b[k]>=a[k] for k in counters),'counter rollback')
        require(0<b['at']-a['at']<75,'gap between checkpoints')
    require(watch[0]['at']<=rows[0]['at'] and watch[-1]['at']>=last['at'],'incomplete host observations')
    require(max(w['chars'] for w in watch)<=12,'notice needs review')
    gaps=[b['at']-a['at'] for a,b in zip(watch,watch[1:])]
    require(gaps and min(gaps)>0,'nonmonotonic watch')
    spans={}
    for name in ('capture_ms','match_ms','ocr_ms'):
        values=[row[name][0] for row in rows if row[name]]
        if values:
            spans[name]=round(statistics.median(values),2)
    return dict(checkpoints=len(rows),seconds=last['seconds'],max_watch_gap=round(max(gaps),3),
                interval_median_ms=spans,hit_pct=round(100*last['hits']/last['frames'],3),
                label_pct=round(100*last['labels']/(6*last['reads']),3),
                full_set_pct=round(100*last['perfect']/last['reads'],3))


def phases(probe,cursor):
    require(any(row.get('card') is True for row in probe),'no fixture recognition')
    require(any(row.get('switch_to_card') is True for row in probe),'no transition')
    moves=[r for r in probe if 'hover' in r]
    require(len(moves)==4 and all(r['hover']==r['local'] for r in moves),'Wine hover missed')
    require([r['hover'] for r in moves[:2]]==[r['hover'] for r in moves[2:]],'different inputs')
    result={}
    for phase in ('game','card'):
        points=[r['pos'] for r in cursor if r['phase']==phase]
        require(bool(points),'missing '+phase)
        errors=[]
        for entry in moves[:2]:
            x,y=entry['hover']
            target=((x-96)/.675,y/.675)
            errors.append(round(min(max(abs(px-target[0]),abs(py-target[1])) for px,py in points),2))
        result[phase]=dict(points=len(points),max_axis_errors=errors,matched=all(e<=6 for e in errors))
    require(result['card']['matched'],'control did not respond')
    return result


def audit(tag):
    require(re.fullmatch(r'stage4_\d+',tag),'invalid run identifier')
    def read(suffix):
        return (ROOT/(tag+suffix)).read_text(encoding='utf8')
    raw=read('_probe.txt')
    require('Traceback' not in raw,'probe error')
    data=[json.loads(s) for s in raw.splitlines() if s.startswith('{') and s.endswith('}')]
    require(data and data[-1].get('finished') is True,'not finished')
    require('exit 0x0' in read('_stream.txt'),'unclean stream exit')
    watched=[json.loads(s) for s in read('.watch').splitlines()]
    require(len(watched)>=2,'no notice samples')
    summary={'samples':len(watched),'result':data[-1]}
    if data[-1].get('mode')=='observe':
        cutoff=next(r['stop_at'] for r in data if 'stop_at' in r)
        summary['observation']=observation([r for r in data if r.get('mode')=='observe'],cutoff,watched)
    if data[-1].get('mode')=='compare':
        require(not any(json.loads(s)['kind']=='event' for s in read('.control').splitlines()),'unexpected click')
        summary['movement']=phases(data,[json.loads(s) for s in read('.cursor').splitlines()])
    if any('version' in r for r in data):
        summary['lookup']=next(r for r in data if 'version' in r)
    if any('manager' in r for r in data):
        summary['device']=next(r for r in data if 'manager' in r)
    return summary


if __name__=='__main__':
    import sys
    for tag in sys.argv[1:]:
        print(tag,audit(tag))
