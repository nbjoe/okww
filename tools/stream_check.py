"""Offline replay of one short stream. No desktop or ADB access."""
import json
import re
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]/'logs/evidence'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def check(rows, probe, state, cleanup, mode):
    require(rows[0]['kind']=='ready' and rows[-1]['kind']=='end','incomplete card')
    require(not any(r['kind'] in ('stop','unexpected') for r in rows),'card stopped or unknown key')
    require(not state['held'] and not cleanup['held'],'host held keys')
    require(not rows[-1]['held'],'card held keys')
    data=[json.loads(s) for s in probe.splitlines() if s.startswith('{"ack":')]
    require(data and data[0]['ack']==0 and all(d['width']==1728 for d in data),'card not recognized')
    events=[r for r in rows if r['kind']=='event' and not r['repeat']]
    require([r['count'] for r in events]==list(range(1,len(events)+1)),'event count gap')
    require(len(events)==rows[-1]['count'],'wrong final count')
    actual=[('+' if r['down'] else '-')+r['key'] for r in events]
    result=dict(mode=mode,events=len(events),repeats=sum(r.get('repeat',False) for r in rows))
    if mode in ('post','aligned','scan'):
        keys=('+w -w +a -a +s -s +d -d +shift +space -space -shift +b -b '
              '+left -left +right -right +w +left -left -w').split()
        require(actual==keys,('sequence',actual))
        require([r['ack'] for r in data]==[0,2,4,6,8,12,14,16,18,22],'incomplete visual feedback')
        if mode=='scan':
            require([s for s in probe.splitlines() if s.startswith('aim confirmed ')]==
                    ['aim confirmed 528 14','aim confirmed 1392 16','aim confirmed 1392 18'],
                    'missing host cursor feedback')
        result['b_ms']=round((events[13]['t']-events[12]['t'])*1000,1)
        require(result['b_ms']>=200,'hold too short')
        errs=[]
        for i,x in [(14,640),(15,640),(16,1920),(17,1920),(19,1920),(20,1920)]:
            px,py=events[i]['pos']
            errs.append(max(abs(px-x),abs(py-1200)))
        result['max_error']=max(errs)
        require(max(errs)<=6,('coordinate errors',errs))
    elif mode=='relative':
        require(not events and [r['ack'] for r in data]==[0,0],'unexpected button inputs')
        moves=[r['pos'] for r in rows if r['kind']=='move']
        require(len(moves)>=5,'missing movement')
        path=moves[-5:]
        dx=path[1][0]-path[0][0]
        dy=path[2][1]-path[1][1]
        x,y=path[0]
        require(dx>0 and dy>0 and path==[[x,y],[x+dx,y],[x+dx,y+dy],[x,y+dy],[x,y]],'bad path')
        require([s.split()[:3] for s in probe.splitlines() if s.startswith('relative ')]==
                [['relative',str(i),str(j)] for i,j in [(70,0),(0,50),(-70,0),(0,-50)]],'wrong motion inputs')
        result.update(dx=dx,dy=dy)
    elif mode in ('focus','drop','fastdrop'):
        require(actual[:2]==['+g','+left'] and sorted(actual[2:])==['-g','-left'],('release order',actual))
        require([r['ack'] for r in data]==([0,2,4] if mode=='focus' else [0,2]),'feedback')
        require(('focus changed' if mode=='focus' else 'disconnect ') in probe,'fault was not injected')
        result['release_ms']=round((events[-1]['t']-events[1]['t'])*1000,1)
    else:
        raise ValueError('unknown mode')
    if mode not in ('drop','fastdrop'):
        require('complete '+mode in probe,'missing completion')
    require('Traceback' not in probe,'failure in probe')
    return result


def replay(tag,mode):
    require(re.fullmatch(r'stage4_\d+',tag),'invalid tag')
    def read(ext):
        return (ROOT/(tag+ext)).read_text(encoding='utf8')
    if mode in ('drop','fastdrop'):
        require(not json.loads(read('.disconnect'))['held'],'keys held before host shutdown')
        require('exit 0x9' in read('_stream.txt'),'client exit not verified')
    return check([json.loads(x) for x in read('.jsonl').splitlines()],read('_probe.txt'),
                 json.loads(read('.state')),json.loads(read('.cleanup')),mode)


if __name__=='__main__':
    print(replay(*sys.argv[1:]))
