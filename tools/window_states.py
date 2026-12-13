"""Foreground, occlusion, minimize and recovery, only on the local Qt test window."""
import os,sys,subprocess,time,json,traceback
from pathlib import Path
from types import SimpleNamespace
from pattern import TITLE
HERE=Path(__file__).resolve().parent
WD=Path(sys.executable).parents[1]/'working'
os.chdir(WD);sys.path.insert(0,str(WD));sys.dont_write_bytecode=True
def check(tag):
    import win32gui as g, win32con as c, win32api, win32process as p
    from ok.device.capture_methods import bitblt as blt
    import numpy as np, cv2
    w,h=1280,720
    title=TITLE+' '+tag
    if g.FindWindow(None,title):raise RuntimeError('already running')
    proc=subprocess.Popen([sys.executable,str(HERE/'pattern.py'),str(w),str(h),tag],cwd=HERE)
    hwnd=mask=None
    caps={}
    def valid():
        return hwnd and g.IsWindow(hwnd) and g.GetWindowText(hwnd)==title and p.GetWindowThreadProcessId(hwnd)[1]==proc.pid
    try:
        for i in range(100):
            hwnd=g.FindWindow(None,title)
            if valid():break
            time.sleep(.12)
        assert valid()
        time.sleep(1.4)
        x,y,r,b=g.GetWindowRect(hwnd)
        assert (w,h)==(r-x,b-y)
        window=SimpleNamespace(hwnd=hwnd,top_hwnd=0,hwnds=[],width=w,height=h,window_width=w,window_height=h,
            real_x_offset=0,real_y_offset=0,real_width=w,real_height=h,x=x,y=y,exists=True,visible=True,
            is_foreground=lambda:g.GetForegroundWindow()==hwnd)
        for name in ['BitBlt','BitBlt_RenderFull','ForegroundBitBlt']:
            caps[name]=(blt.ForegroundBitBltCaptureMethod if name=='ForegroundBitBlt' else blt.BitBltCaptureMethod)(window)
        def read(a):
            if a is None:return -1
            q=a[230:254:23,74:74+16*23:23,0]>180
            s=a[h-117:h-93:23,w-433:w-433+16*23:23,0]>180
            if not (q[0]^q[1]).all() or not np.array_equal(q,s):return -2
            return sum(int(t)<<j for j,t in enumerate(q[0]))
        report={}
        def sample(state):
            assert valid()
            time.sleep(.55)
            rows={}
            initial=time.perf_counter()
            for name,cap in caps.items():
                ids=[];blt.render_full=name=='BitBlt_RenderFull'
                for i in range(40):
                    g.PumpWaitingMessages()
                    a=cap.do_get_frame()
                    if i==1 and a is not None and name=='BitBlt_RenderFull':
                        cv2.imwrite(str(HERE/(tag+'-'+state+'.png')),a[:,:,:3])
                    ids.append(read(a))
                    time.sleep(.017)
                rows[name]={'valid':sum(k>0 for k in ids),'unique':len({k for k in ids if k>0}),
                            'no_frame':ids.count(-1),'incomplete':ids.count(-2)}
            paints=[json.loads(l) for l in (HERE/(tag+'.jsonl')).read_text().splitlines() if l.endswith(']')]
            rows['source_paints']=sum(e[1]=='paint' and e[0]>=initial for e in paints)
            rows['minimized']=bool(g.IsIconic(hwnd))
            rows['foreground']=window.is_foreground()
            report[state]=rows
            print(state,rows)
        sample('normal')
        mask_class=g.WNDCLASS()
        mask_class.hInstance=win32api.GetModuleHandle(None)
        mask_class.lpszClassName='OKWW_Test_Occluder'
        mask_class.lpfnWndProc=g.DefWindowProc
        mask_class.hbrBackground=g.GetStockObject(c.GRAY_BRUSH)
        g.RegisterClass(mask_class)
        mask=g.CreateWindowEx(c.WS_EX_TOPMOST|c.WS_EX_NOACTIVATE,mask_class.lpszClassName,'LOCAL TEST MASK',
            c.WS_VISIBLE|c.WS_POPUP,x+25,y+170,510,150,0,0,mask_class.hInstance,None)
        g.SetWindowPos(mask,c.HWND_TOPMOST,x+25,y+170,510,150,c.SWP_NOACTIVATE|c.SWP_SHOWWINDOW)
        g.UpdateWindow(mask)
        for _ in range(12):
            g.PumpWaitingMessages()
            time.sleep(.04)
        print('cover',mask,g.GetWindowRect(mask),'hit',g.WindowFromPoint((x+74,y+230)))
        assert g.WindowFromPoint((x+74,y+230))==mask
        sample('covered')
        g.DestroyWindow(mask);mask=None
        assert valid()
        g.ShowWindow(hwnd,c.SW_MINIMIZE)
        sample('minimized')
        assert valid()
        g.ShowWindow(hwnd,c.SW_RESTORE)
        try:g.SetForegroundWindow(hwnd)
        except Exception:pass
        sample('restored')
        (HERE/(tag+'.json')).write_text(json.dumps(report,indent=2))
    finally:
        if mask and g.IsWindow(mask):g.DestroyWindow(mask)
        for cap in caps.values():cap.close()
        if valid():g.PostMessage(hwnd,c.WM_CLOSE,0,0)
        print('test exit',proc.wait(timeout=10))
if __name__=='__main__':
    tag=sys.argv[1]
    sys.stderr=sys.stdout=(HERE/(tag+'.log')).open('w',encoding='utf8',buffering=1)
    try:check(tag)
    except Exception:traceback.print_exc()
