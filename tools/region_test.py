"""Matched A/B test. Only the local 1920x1080 fixture in the same Wine desktop."""
import os,sys,time,threading,json,subprocess,math,statistics,traceback
from pathlib import Path
from types import SimpleNamespace
from pattern import TITLE,BITS,pos
HERE=Path(__file__).resolve().parent
WD=Path(sys.executable).parents[1]/'working'
os.chdir(WD);sys.path.insert(0,str(WD));sys.dont_write_bytecode=True
clock=time.perf_counter
def stats(ms):
    if not ms:return []
    a=sorted(ms)
    return [round(statistics.median(a),2),round(a[math.ceil(len(a)*.95)-1],2)]
def main():
    import win32gui as g, win32con as c, win32process as proc
    import cv2,numpy as np
    from ok.device.capture_methods import bitblt
    bitblt.render_full=True
    tile=np.kron(np.array([[int(c) for c in row] for row in BITS],np.uint8),np.ones((8,8),np.uint8))*255
    def valid_id(img):
        if img is None or img.shape[:2]!=(320,1920):return -1
        a=img[22:46:23,74:74+16*23:23,0]>180
        b=img[282:306:23,1920-433:1920-433+16*23:23,0]>180
        if not (a[0]^a[1]).all() or not np.array_equal(a,b):return -2
        return sum(int(t)<<j for j,t in enumerate(a[0]))
    def one(mode,index):
        tag='trialroi'+str(index)
        title=TITLE+' '+tag
        if g.FindWindow(None,title):raise RuntimeError('active fixture')
        child=subprocess.Popen([sys.executable,str(HERE/'pattern.py'),'1920','1080',tag],cwd=HERE)
        h=cap=None
        def own():
            return h and g.IsWindow(h) and proc.GetWindowThreadProcessId(h)[1]==child.pid and g.GetWindowText(h)==title
        try:
            for _ in range(90):
                h=g.FindWindow(None,title)
                if own():break
                time.sleep(.1)
            time.sleep(2.5)
            if not own() or g.GetForegroundWindow()!=h or g.GetWindowRect(h)!=(0,0,1920,1080):
                raise RuntimeError('unexpected foreground fixture')
            if mode!='idle':
                window=SimpleNamespace(hwnd=h,hwnds=[],top_hwnd=0,x=0,y=0,width=1920,height=1080,window_width=1920,window_height=1080,
                    real_x_offset=0,real_y_offset=380 if mode=='roi' else 0,real_width=1920,
                    real_height=320 if mode=='roi' else 1080,visible=True,exists=True,visible_monitors=[])
                cap=bitblt.BitBltCaptureMethod(window);cap.exit_event=threading.Event()
                def read():
                    raw=cap.get_frame()
                    if raw is None:return None
                    if raw.shape!=(window.real_height,1920,3):raise ValueError(raw.shape)
                    return raw[380:700] if mode=='full' else raw
                first=read()
                if first is not None:cv2.imwrite(str(HERE/(tag+'.png')),first)
            ids=set();ms=[];iterations=[];matches=bad=0
            start=clock()
            while clock()-start<12:
                if not own() or g.GetForegroundWindow()!=h:raise RuntimeError('fixture lost focus')
                if mode=='idle':
                    time.sleep(.05)
                    continue
                t=clock();img=read()
                ms.append((clock()-t)*1000)
                k=valid_id(img)
                if k<=0:bad+=1
                elif k not in ids:
                    ids.add(k)
                    gray=cv2.cvtColor(img[95:265],cv2.COLOR_BGR2GRAY)
                    _,score,_,p=cv2.minMaxLoc(cv2.matchTemplate(gray,tile,cv2.TM_CCOEFF_NORMED))
                    matches+=int(score>.94 and (p[0],p[1]+475)==pos(k,1920,1080))
                iterations.append((clock()-t)*1000)
                left=1/90-(clock()-t)
                if left>0:time.sleep(left)
            end=clock();seconds=end-start
            rows=[json.loads(s) for s in (HERE/(tag+'.jsonl')).read_text().splitlines() if s.endswith(']')]
            paints=sum(e[1]=='paint' and start<=e[0]<end for e in rows)
            result=dict(mode=mode,tag=tag,start=start,end=end,duration=round(seconds,4),paints=paints,
                source_fps=round(paints/seconds,2),pulls=len(ms),invalid=bad,distinct=len(ids),
                matched=matches,distinct_fps=round(len(ids)/seconds,2),matched_fps=round(matches/seconds,2),
                capture_ms=stats(ms),iteration_ms=stats(iterations))
            print(result)
            return result
        finally:
            if cap:cap.close()
            if own():g.PostMessage(h,c.WM_CLOSE,0,0)
            child.wait(timeout=8)
    data=[]
    for i,mode in enumerate(['idle','full','roi','roi','full','idle']):
        data.append(one(mode,i))
        (HERE/'trialroi.json').write_text(json.dumps(data,indent=2))
    print('done')
if __name__=='__main__':
    sys.stdout=sys.stderr=(HERE/'trialroi.log').open('w',encoding='utf8',buffering=1)
    try:main()
    except Exception:traceback.print_exc()
