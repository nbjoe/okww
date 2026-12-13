"""Reconcile host mouse events with viewer-side pixel acknowledgments."""
import json, pathlib, re, sys
root=pathlib.Path(__file__).resolve().parents[1]/'logs/evidence'
def read(tag,seconds):
    match=re.fullmatch(r'rfb(1280|1920)_\d+',tag)
    if not match:raise ValueError(tag)
    w=int(match[1])
    log=(root/(tag+'.log')).read_text().splitlines()
    rows=[json.loads(x) for x in (root/(tag+'.txt')).read_text(encoding='utf8',errors='replace').splitlines() if x.startswith('{"seconds":')]
    if not rows:raise ValueError('no viewer samples')
    end=rows[-1]
    intervals=list(zip(rows,rows[1:]))
    clicks=[x for x in log if x.startswith('click ')]
    expected=[f'click {i+1} 0 {w*(1+2*(i%2))//4} {w*27//64}' for i in range(100)]
    result=dict(tag=tag,duration=end['seconds'],source=[w,w*9//16],viewer=[1920,1080],
                samples_s=round(end['frames']/end['seconds'],2),
                observed_changes_s=round(max(0,end['changes']-1)/end['seconds'],2),
                capture_ms=end['capture'],feedback_ms=end['feedback'],ack=end['ack'],invalid=end.get('invalid'),
                host_ok=clicks==expected and any(x.startswith('done ack=100 errors=0 keys=10 ') for x in log),
                viewer_ok=end.get('finished',False) and end['seconds']>=seconds and end['ack']==end['sent']==100 and
                  rows[0]['seconds']<12 and all(a['frames']<=b['frames'] and
                  (a['changes']<b['changes'] or b['seconds']-a['seconds']<1) and
                  0<=b['seconds']-a['seconds']<12 for a,b in intervals))
    print(json.dumps(result,indent=2))
    return result['host_ok'] and result['viewer_ok']
if __name__=='__main__':sys.exit(0 if read(sys.argv[1],int(sys.argv[2])) else 1)
