"""Read RFB counter pixels and check mouse feedback through OK-Script."""
from pathlib import Path
from types import SimpleNamespace
import json, math, os, statistics, sys, threading, time, traceback
HERE=Path(__file__).resolve().parent
WD=Path(sys.executable).parents[1]/'working'
now=time.perf_counter
os.environ['OPENVINO_TELEMETRY_DISABLED']='1'
sys.dont_write_bytecode=True
def stats(xs):
    if not xs:return []
    a=sorted(xs)
    return [round(statistics.median(a),2),round(a[math.ceil(.95*len(a))-1],2),round(a[-1],2)]
def test(tag,width,duration):
    os.chdir(WD);sys.path.insert(0,str(WD))
    import win32gui as g,win32process as p,win32con as c
    from ok.device.capture_methods.hwnd_window import HwndWindow
    from ok.device.capture_methods import bitblt
    from ok.device.interaction_methods.post_message import PostMessageInteraction
    hwnd=g.GetForegroundWindow()
    title=g.GetWindowText(hwnd)
    assert title.startswith('OKWW-RFB-LAB - TigerVNC') and g.GetClassName(hwnd)=='vncviewer',title
    pid=p.GetWindowThreadProcessId(hwnd)[1]
    w,h=1920,1080
    win=cap=None
    stop=threading.Event()
    try:
        def own():
            return hwnd and g.IsWindow(hwnd) and g.GetWindowText(hwnd)==title and p.GetWindowThreadProcessId(hwnd)[1]==pid
        if not own(): raise RuntimeError('test window missing')
        # Only the preferences and device manager are fixtures; actual HWND lookup runs in OK-Script.
        class Opt(dict):pass
        gc=SimpleNamespace(get_config=lambda key:Opt())
        dm=SimpleNamespace(config={'selected_hwnd':0},get_preferred_device=lambda:None,
                           in_child_session=False,executor=None,capture_method=None)
        cls=g.GetClassName(hwnd)
        win=HwndWindow(stop,title,'TigerVNC.exe',w,h,hwnd_class=cls,global_config=gc,device_manager=dm)
        for _ in range(30):
            if win.hwnd==hwnd and win.width==w and win.height==h:break
            time.sleep(.1)
        print('requested',title,cls,hwnd,'resolved',win.hwnd,win.width,win.height,win.x,win.y,win.top_hwnd)
        def ready():
            return own() and win.hwnd==hwnd and win.top_hwnd in (0,hwnd) and g.GetForegroundWindow()==hwnd and win.width==w and win.height==h
        if not ready():raise RuntimeError('unsafe or mismatched window')
        bitblt.render_full=True
        cap=bitblt.BitBltCaptureMethod(win)
        dm.capture_method=cap
        inp=PostMessageInteraction(cap,win)
        if len(sys.argv)==6:
            from remote_ocr import evaluate
            return evaluate(sys.argv[4],int(sys.argv[5]),duration,hwnd,ready,cap,inp)
        x=(w-width)//2;y=(h-width*9//16)//2
        ticks=frames=ack=sent=invalid=0
        last=None;feedback=[];captures=[]
        begin=report=now()
        while now()-begin<duration:
            if not ready():raise RuntimeError('viewer lost focus')
            a=now();buf=cap.do_get_frame();b=now()
            if buf is None:raise ValueError('empty frame')
            if not frames:print(buf.shape,buf[y+width*27//64,x+width//4],buf[y+width*27//64,x+width*3//4])
            assert buf.shape[:2]==(h,w)
            row=buf[y+60,x+44:x+44+32*32:32,0]
            num=sum(int(v>160)<<j for j,v in enumerate(row))
            tick=num&65535;count=num>>16
            ticks+=int(tick!=last);last=tick;frames+=1;captures.append((b-a)*1000)
            if sent!=ack and b-post>3:raise TimeoutError(('missing feedback',ack,sent))
            if count not in (ack,sent):
                # A repaint can span several RFB rectangles. Never act on a partial code.
                invalid+=1
                if invalid<=10:print('discarded feedback',count,ack,sent)
                time.sleep(.004)
                continue
            if count!=ack:
                feedback.append((b-post)*1000);ack=count
            if sent==ack and sent<100 and ticks>=3:
                if not ready():break
                post=now()
                inp.click(x+width*(1+2*(sent%2))//4,y+width*27//64,down_time=.012)
                sent+=1
                if sent<=10:inp.send_key('a')
            if b-report>10:
                print(json.dumps(dict(seconds=round(b-begin,3),frames=frames,changes=ticks,ack=ack,sent=sent,tick=tick,capture=stats(captures),feedback=stats(feedback))))
                report=b
            time.sleep(.004)
        print(json.dumps(dict(seconds=round(now()-begin,3),frames=frames,changes=ticks,ack=ack,sent=sent,tick=tick,capture=stats(captures),feedback=stats(feedback),finished=True,invalid=invalid)))
    finally:
        stop.set()
        if win:win.stop()
        if cap:cap.close()
        if own():g.PostMessage(hwnd,c.WM_CLOSE,0,0)
if __name__=='__main__':
    tag=sys.argv[1]
    sys.stdout=sys.stderr=(HERE/(tag+'.txt')).open('w',buffering=1)
    try:test(tag,int(sys.argv[2]),int(sys.argv[3]))
    except:traceback.print_exc()
