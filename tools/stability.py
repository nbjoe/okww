"""10 min local-only, unfocused-input-safe benchmark. Uses OK-WW's original window capture."""
from pathlib import Path
from types import SimpleNamespace
import os,sys,subprocess,time,json,traceback,statistics,math,datetime,threading
HERE=Path(__file__).resolve().parent
WD=Path(sys.executable).parents[1]/'working'
os.chdir(WD);sys.path.insert(0,str(WD));sys.dont_write_bytecode=True
from pattern import TITLE,BITS,pos
now=time.perf_counter
def stats(a):
    if not a:return []
    a=sorted(a)
    return [round(statistics.median(a),2),round(a[math.ceil(.95*len(a))-1],2),round(max(a),2)]
def main(tag,seconds):
    import win32gui as g, win32con as c, win32process, psutil
    import numpy as np, cv2
    from ok.device.capture_methods import bitblt as blt
    from ok.device.interaction_methods.post_message import PostMessageInteraction
    w,h=(1920,1080) if '1080' in tag else (1280,720)
    source_hz=30 if tag.endswith('slow') else 60
    roi=tag.endswith('roi')
    distributed=tag.endswith('spreadroi')
    if roi and h!=1080:raise ValueError('ROI fixture requires 1080p')
    crop_y,rows=(380,320) if roi else (0,h)
    button_y=426 if roi else 122
    poll_max=90 if roi else 60
    proc=psutil.Process()
    target=TITLE+' '+tag
    if g.FindWindow(None,target):raise RuntimeError('test already running')
    fixture=subprocess.Popen([sys.executable,str(HERE/'pattern.py'),str(w),str(h),tag],cwd=HERE)
    hwnd=cap=None
    try:
        for _ in range(100):
            hwnd=g.FindWindow(None,target)
            if hwnd:break
            time.sleep(.1)
        def safe():
            return hwnd and g.IsWindow(hwnd) and g.GetWindowText(hwnd)==target and win32process.GetWindowThreadProcessId(hwnd)[1]==fixture.pid
        if not safe():raise RuntimeError('fixture missing')
        time.sleep(1.5)
        x,y,r,b=g.GetWindowRect(hwnd)
        assert (r-x,b-y)==(w,h)
        win=SimpleNamespace(hwnd=hwnd,top_hwnd=0,hwnds=[],width=w,height=h,window_width=w,window_height=h,
            real_x_offset=0,real_y_offset=crop_y,real_width=w,real_height=rows,x=x,y=y,exists=True,visible=True,
            get_top_window_cords=lambda a,b:(a,b),visible_monitors=[],is_foreground=lambda:g.GetForegroundWindow()==hwnd)
        blt.render_full=True
        cap=blt.BitBltCaptureMethod(win)
        cap.exit_event=threading.Event()
        sender=PostMessageInteraction(cap,win)
        tile=np.kron(np.array([[int(t) for t in line] for line in BITS],np.uint8),np.ones((8,8),np.uint8))*255
        def decode(a):
            if a is None or a.shape[:2]!=(rows,w):return -1
            y0,y1=(22,282) if roi else (230,h-117)
            top=a[y0:y0+24:23,74:74+16*23:23,0]>180
            bottom=a[y1:y1+24:23,w-433:w-433+16*23:23,0]>180
            if not (top[0]^top[1]).all() or not np.array_equal(top,bottom):return -2
            return sum(int(v)<<j for j,v in enumerate(top[0]))
        def match(a,k):
            band=a[h//2-65-crop_y:h//2+105-crop_y]
            gray=cv2.cvtColor(band,cv2.COLOR_BGR2GRAY if roi else cv2.COLOR_BGRA2GRAY)
            _,s,_,p=cv2.minMaxLoc(cv2.matchTemplate(gray,tile,cv2.TM_CCOEFF_NORMED))
            return s>.94 and (p[0],p[1]+h//2-65)==pos(k,w,h)
        tagfile=HERE/(tag+'-intervals.jsonl')
        out=tagfile.open('w',encoding='utf-8',buffering=1)
        started=datetime.datetime.now().isoformat(timespec='seconds')
        start=block=now();deadline=start+seconds
        print('start',started,seconds,'hwnd',hwnd,'fixture',fixture.pid)
        ms=[];total_ms=[];seen=set();good=invalid=matches=0
        sent=[];ack=[];pending=None;failed=False;blocks=[]
        i0=0;seen0=0;good0=0;invalid0=0;matched0=0
        def checkpoint(end):
            nonlocal block,i0,seen0,good0,invalid0,matched0
            if len(ms)==i0:return
            info=dict(elapsed=round(end-start,2),samples=len(ms)-i0,valid=good-good0,invalid=invalid-invalid0,
                      distinct=len(seen)-seen0,matched=matches-matched0,distinct_fps=round((len(seen)-seen0)/(end-block),2),
                      capture_ms=stats(ms[i0:]),total_ms=stats(total_ms[i0:]),sent=len(sent),acked=len(ack),
                      rss_mib=round(proc.memory_info().rss/1048576,1),handles=proc.num_handles())
            blocks.append(info);print(json.dumps(info),file=out)
            block=end;i0=len(ms);seen0=len(seen);good0=good;invalid0=invalid;matched0=matches
        while now()<deadline:
            t=now()
            if not safe():raise RuntimeError('fixture has closed')
            a=cap.get_frame() if roi else cap.do_get_frame()
            ms.append((now()-t)*1000)
            k=decode(a)
            if k>0:
                good+=1
                if k not in seen:
                    seen.add(k)
                    if match(a,k):matches+=1
                    state=int(a[button_y-crop_y,w-150,2]<120)
                    if pending is not None and state==len(sent)%2:
                        ack.append((now()-pending)*1000);pending=None
                    if pending is not None and now()-pending>2:
                        failed=True;pending=None
                    scheduled=not distributed or now()-start>=(len(sent)+.5)*seconds/100
                    if scheduled and not failed and pending is None and len(sent)<100 and (not sent or now()-sent[-1][0]>.19):
                        if safe() and win.is_foreground() and state==len(sent)%2:
                            pending=now()
                            sent.append([pending,t,k])
                            sender.click(w-150,button_y,down_time=.008)
            else:invalid+=1
            total_ms.append((now()-t)*1000)
            if now()-block>=30:checkpoint(now())
            # Keep the source and receiver independent. Never claim 60 FPS from repeated reads.
            wait=1/poll_max-(now()-t)
            if wait>0:time.sleep(wait)
        elapsed=now()-start
        checkpoint(start+elapsed)
        out.close()
        events=[json.loads(l) for l in (HERE/(tag+'.jsonl')).read_text().splitlines() if l.endswith(']')]
        received=[l for l in events if l[1]=='press']
        ups=[l for l in events if l[1]=='release']
        painted={l[2]:l[0] for l in events if l[1]=='paint'}
        report=dict(start=started,duration=round(elapsed,3),size=[w,h],mode='BitBlt_RenderFull',source_target=source_hz,
            source_fps=round(sum(start<=t<=start+elapsed for t in painted.values())/elapsed,2),
            pulls=len(ms),invalid=invalid,valid=good,distinct=len(seen),matched=matches,distinct_fps=round(len(seen)/elapsed,2),
            capture_ms=stats(ms),iteration_ms=stats(total_ms),sent=len(sent),visual_ack=len(ack),press=len(received),release=len(ups),
            read_area=[0,crop_y,w,rows],button=[w-150,button_y],poll_max=poll_max,
            input_schedule='distributed' if distributed else 'initial',
            positions_ok=sum(l[2:]==[w-150,button_y] for l in received),
            from_capture_start_to_press_ms=stats([(l[0]-s[1])*1000 for l,s in zip(received,sent)]),
            from_paint_to_press_ms=stats([(l[0]-painted[s[2]])*1000 for l,s in zip(received,sent) if s[2] in painted]),
            from_send_to_visible_ack_ms=stats(ack),triplets='p50,p95,max',
            final_rss_mib=round(proc.memory_info().rss/1048576,1),handles=proc.num_handles())
        print(report)
        audit=dict(start=start,end=start+elapsed,sent=sent,visual_ack_ms=ack)
        (HERE/(tag+'-actions.json')).write_text(json.dumps(audit,indent=2))
        (HERE/(tag+'.json')).write_text(json.dumps(report,indent=2))
    finally:
        if cap:cap.close()
        if hwnd and safe():g.PostMessage(hwnd,c.WM_CLOSE,0,0)
        print('fixture exit',fixture.wait(timeout=10))
if __name__=='__main__':
    tag=sys.argv[1]
    sys.stdout=sys.stderr=(HERE/(tag+'.log')).open('w',encoding='utf8',buffering=1)
    try:main(tag,min(600,int(sys.argv[2])))
    except BaseException:traceback.print_exc()
