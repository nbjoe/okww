"""Synthetic-only cross-process Winlator validation. Does not locate any other app."""
import time,os,sys,json,statistics,traceback,subprocess,math
from pathlib import Path
from types import SimpleNamespace
from pattern import TITLE,BITS,pos
HERE=Path(__file__).resolve().parent
WD=Path(sys.executable).parents[1]/'working'
os.chdir(WD);sys.path.insert(0,str(WD))
os.environ['PYTHONDONTWRITEBYTECODE']='1'
sys.dont_write_bytecode=True
clock=time.perf_counter
def stats(v):
    if not v:return None
    a=sorted(v)
    return [round(statistics.median(a),2),round(a[math.ceil(len(a)*.95)-1],2)]
def run(w,h,tag,sec):
    import win32gui as g,win32con as con,win32process as processes,win32api,ctypes
    import numpy as np,cv2
    from ok.device.capture_methods import bitblt as blt
    title=TITLE+' '+tag
    if g.FindWindow(None,title):raise RuntimeError('test already running')
    proc=subprocess.Popen([sys.executable,str(HERE/'pattern.py'),str(w),str(h),tag],cwd=HERE)
    hwnd=None
    try:
        for _ in range(80):
            hwnd=g.FindWindow(None,title)
            if hwnd or proc.poll() is not None:break
            time.sleep(.125)
        if not hwnd:raise RuntimeError('fixture not created, see pattern.log')
        def valid():
            return g.IsWindow(hwnd) and g.GetWindowText(hwnd)==title and processes.GetWindowThreadProcessId(hwnd)[1]==proc.pid
        assert valid()
        time.sleep(1)
        x,y,r,b=g.GetWindowRect(hwnd)
        print('fixture',hwnd,proc.pid,(x,y,r,b),'client',g.GetClientRect(hwnd),'fg',g.GetForegroundWindow())
        if (r-x,b-y)!=(w,h):raise RuntimeError('bad fixture geometry')
        def foreground():return valid() and g.GetForegroundWindow()==hwnd
        target=SimpleNamespace(hwnd=hwnd,hwnds=[],top_hwnd=0,x=x,y=y,width=w,height=h,window_width=w,window_height=h,
            real_x_offset=0,real_y_offset=0,real_width=w,real_height=h,visible=True,exists=True,visible_monitors=[],
            is_foreground=foreground,get_abs_cords=lambda a,b: g.ClientToScreen(hwnd,(a,b)),
            get_top_window_cords=lambda a,b:(a,b))
        def events():
            lines=(HERE/(tag+'.jsonl')).read_text(encoding='utf8').splitlines()
            return [json.loads(l) for l in lines if l.endswith(']')]
        def decode(a):
            if a is None or a.shape[:2]!=(h,w):return -1
            bits=a[230:254:23,74:74+16*23:23,0]
            if not ((bits[0]>180)^(bits[1]>180)).all():return -1
            k=sum(int(t)<<j for j,t in enumerate(bits[0]>180))
            lower=a[h-117:h-93:23,w-433:w-433+16*23:23,0]
            if not np.array_equal(lower>180,bits>180):return -2
            return k
        tile=np.kron(np.array([[int(c) for c in row] for row in BITS],np.uint8),np.ones((8,8),np.uint8))*255
        def trial(mode,match='none',duration=sec):
            blt.render_full=mode=='BitBlt_RenderFull'
            obj=(blt.ForegroundBitBltCaptureMethod if mode=='ForegroundBitBlt' else blt.BitBltCaptureMethod)(target)
            try:
                a=obj.do_get_frame()
                if a is not None:cv2.imwrite(str(HERE/(tag+'-'+mode+'.png')),a[:,:,:3])
                good=bad=matches=torn=0;ids=[];times=[];total=[];seen=[];mismatches=[]
                start=clock()
                while clock()-start<duration:
                    t=clock()
                    if not valid():raise RuntimeError('test window closed')
                    a=obj.do_get_frame()
                    tt=clock()
                    times.append((tt-t)*1000)
                    k=decode(a)
                    if k<=0:
                        bad+=1
                        torn+=int(k==-2)
                    else:
                        good+=1
                        if not ids or ids[-1]!=k:ids.append(k);seen.append((k,tt))
                        if match!='none':
                            offset=h//2-65 if match=='band' else 0
                            frame=a[offset:offset+170] if match=='band' else a
                            img=cv2.cvtColor(frame,cv2.COLOR_BGRA2GRAY)
                            score=cv2.matchTemplate(img,tile,cv2.TM_CCOEFF_NORMED)
                            _,v,_,pt=cv2.minMaxLoc(score)
                            matches+=int(v>.94 and (pt[0],pt[1]+offset)==pos(k,w,h))
                            if len(mismatches)<5 and (v<=.94 or (pt[0],pt[1]+offset)!=pos(k,w,h)):
                                mismatches.append([k,pos(k,w,h),(pt[0],pt[1]+offset),round(v,3)])
                    total.append((clock()-t)*1000)
                    if bad>20 and not good:break
                    # Cap polling at 120/s. Do not count duplicate frames as new.
                    left=1/120-(clock()-t)
                    if left>0:time.sleep(left)
                end=clock()
                paints={l[2]:l[0] for l in events() if l[1]=='paint'}
                elapsed=end-start
                row=dict(mode=mode,matching=match,duration=round(elapsed,3),valid=good,invalid=bad,
                    source_fps=round(sum(start<=t<=end for t in paints.values())/elapsed,2),
                    pulls_per_s=round((good+bad)/elapsed,2),distinct=len(set(ids)),distinct_fps=round(len(set(ids))/elapsed,2),
                    capture_ms_p50_p95=stats(times),processing_ms_p50_p95=stats(total),
                    paint_to_read_ms_p50_p95=stats([(t-paints[k])*1000 for k,t in seen if k in paints]),
                    matched=matches if match!='none' else None,foreground=foreground(),
                    inconsistent=torn,mismatch_examples=mismatches)
                print(row);return row
            finally:obj.close()
        report=dict(size=[w,h],tag=tag,tests=[],input={})
        src=g.GetWindowDC(hwnd)
        import win32ui
        dc=win32ui.CreateDCFromHandle(src)
        dest=dc.CreateCompatibleDC()
        bmp=win32ui.CreateBitmap();bmp.CreateCompatibleBitmap(dc,w,h)
        old=dest.SelectObject(bmp)
        try:
            printed=ctypes.windll.user32.PrintWindow(hwnd,dest.GetSafeHdc(),2)
            pixels=np.frombuffer(bmp.GetBitmapBits(True),np.uint8).reshape(h,w,4)
            report['standalone_printwindow']={'return':printed,'frame':decode(pixels)}
            print('PrintWindow alone',report['standalone_printwindow'])
        finally:
            if old:dest.SelectObject(old)
            dest.DeleteDC();g.DeleteObject(bmp.GetHandle());g.ReleaseDC(hwnd,src)
        for mode in ['BitBlt','BitBlt_RenderFull','ForegroundBitBlt']:
            try:report['tests'].append(trial(mode))
            except Exception:traceback.print_exc()
        for kind in ['band','full']:
            try:report['tests'].append(trial('BitBlt_RenderFull',kind))
            except Exception:traceback.print_exc()
        # Input is limited to this process's own clearly identified foreground test window.
        from ok.device.interaction_methods.post_message import PostMessageInteraction
        from ok.device.interaction_methods.pynput import PynputInteraction
        for kind in [PostMessageInteraction,PynputInteraction]:
            obj=blt.BitBltCaptureMethod(target)
            try:
                inp=kind(obj,target)
                t=clock()
                mouse_ok=True
                for idx in range(10):
                    if not foreground():raise RuntimeError('focus moved, no more input')
                    inp.send_key('j',down_time=.025)
                    time.sleep(.025)
                    if not mouse_ok:continue
                    if not foreground():raise RuntimeError('focus moved, no click')
                    if kind is PynputInteraction:
                        point=target.get_abs_cords(180+idx*25,190)
                        win32api.SetCursorPos(point)
                        time.sleep(.065)
                        actual=win32api.GetCursorPos()
                        if g.WindowFromPoint(actual)!=hwnd or actual!=point:
                            print('Pynput cursor mismatch, skipped unsafe click',point,actual)
                            mouse_ok=False
                            continue
                    inp.click(180+idx*25,190,down_time=.025)
                    time.sleep(.06)
                time.sleep(.25)
                records=[l for l in events() if l[0]>=t and l[1] in ('down','up','press','release')]
                counts={k:sum(l[1]==k for l in records) for k in ('down','up','press','release')}
                counts['exact_positions']=sum(l[2:]==[180+j*25,190] for j,l in enumerate(v for v in records if v[1]=='press'))
                counts['correct_key']=sum(l[1]=='down' and l[2]==74 for l in records)
                report['input'][kind.__name__]=counts
                print(kind.__name__,counts)
            except Exception:traceback.print_exc()
            finally:obj.close()
        (HERE/(tag+'.json')).write_text(json.dumps(report,indent=2),encoding='utf8')
    finally:
        if hwnd and g.IsWindow(hwnd) and processes.GetWindowThreadProcessId(hwnd)[1]==proc.pid and g.GetWindowText(hwnd)==title:
            g.PostMessage(hwnd,con.WM_CLOSE,0,0)
        print('fixture exit',proc.wait(timeout=8))
if __name__=='__main__':
    tag=sys.argv[3]
    sys.stdout=sys.stderr=(HERE/(tag+'.log')).open('w',encoding='utf8',buffering=1)
    try:run(int(sys.argv[1]),int(sys.argv[2]),tag,int(sys.argv[4]))
    except BaseException:traceback.print_exc()
