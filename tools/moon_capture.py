"""Read only the designated Moonlight SDL client. Never save desktop pixels."""
import sys,os,threading,time,statistics,json,traceback
from types import SimpleNamespace
from pathlib import Path
HERE=Path(__file__).parent
WD=Path(sys.executable).parents[1]/'working'
now=time.monotonic
sys.stdout=sys.stderr=(HERE/'moon_capture.txt').open('w',buffering=1)
sys.dont_write_bytecode=True
def main(pid):
    start=now()
    os.chdir(WD);sys.path.insert(0,str(WD))
    import win32gui as g,win32process as p,numpy as np
    from ok.device.capture_methods import bitblt
    from ok.device.capture_methods.hwnd_window import HwndWindow
    if 'ocr' in sys.argv:
        from moon_digits import load_model,observe
        model=load_model()
    def owned(h):
        return h and g.IsWindow(h) and p.GetWindowThreadProcessId(h)[1]==pid and g.GetClassName(h)=='SDL_app' and g.GetForegroundWindow()==h
    while now()-start<23:
        hwnd=g.GetForegroundWindow()
        if owned(hwnd) and g.GetClientRect(hwnd)==(0,0,1920,1080):break
        time.sleep(.08)
    else:raise RuntimeError('SDL foreground timeout')
    title=g.GetWindowText(hwnd)
    class Opt(dict):pass
    gc=SimpleNamespace(get_config=lambda key:Opt())
    dm=SimpleNamespace(config={'selected_hwnd':0},get_preferred_device=lambda:None,
        in_child_session=False,executor=None,capture_method=None)
    stop=threading.Event()
    win=HwndWindow(stop,title,'Moonlight.exe',1920,1080,hwnd_class='SDL_app',global_config=gc,device_manager=dm)
    cap=None
    try:
        for _ in range(30):
            if win.hwnd==hwnd and win.width==1920 and win.height==1080:break
            time.sleep(.05)
        print('matched',win.hwnd==hwnd,win.width,win.height)
        bitblt.render_full=True
        if 'ocr' in sys.argv:
            return observe(model,hwnd,lambda: owned(hwnd) and win.hwnd==hwnd,start+27.8)
        cap=bitblt.BitBltCaptureMethod(win);dm.capture_method=cap
        begin=report=now();n=valid=changes=0;last=None;timings=[];first=None
        def summary():
            elapsed=now()-begin
            print(json.dumps(dict(seconds=round(elapsed,3),samples=n,valid=valid,changes=changes,
                samples_per_second=round(n/elapsed,2),changes_per_second=round(changes/elapsed,2),
                bitblt_ms=np.percentile(timings,[50,95,100]).round(2).tolist() if timings else [],
                first=first,last=last)))
        while now()-start<27.8 and owned(hwnd) and win.hwnd==hwnd:
            a=now();buf=cap.do_get_frame();b=now()
            if buf is None or buf.shape[:2]!=(1080,1920):raise RuntimeError('bad frame')
            n+=1;timings.append((b-a)*1000)
            if n==1:print('shape',buf.shape)
            row=buf[780]
            if row[480,0]>140 and row[480,2]<100 and row[1440,1]>125 and row[1440,2]<100:
                valid+=1
                left=int(np.argmax((row[:,0]>140)&(row[:,2]<100)))
                right=1920-int(np.argmax((row[::-1,1]>125)&(row[::-1,2]<100)))
                bits=[int(buf[380,int(left+(right-left)*(.2+.05*(i+.5))),2]>140) for i in range(12)]
                code=sum(v<<i for i,v in enumerate(bits))
                num=0
                while code:num^=code;code>>=1
                if last is None:first=num
                elif num!=last:changes+=1
                last=num
            if b-report>3:summary();report=b
            time.sleep(.001)
        summary()
    finally:
        stop.set();win.stop()
        if cap:cap.close()
try:main(int(sys.argv[1]))
except Exception:traceback.print_exc()
