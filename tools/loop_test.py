"""Two Windows processes: display a random code, read pixels, classify parity and confirm feedback."""
from pathlib import Path
from types import SimpleNamespace
import json, math, os, random, re, statistics, subprocess, sys, threading, time, traceback
HERE=Path(__file__).resolve().parent
WD=Path(sys.executable).parents[1]/'working'
now=time.perf_counter
os.environ['OPENVINO_TELEMETRY_DISABLED']='1'
sys.dont_write_bytecode=True
def stats(xs):
    if not xs:return []
    a=sorted(xs)
    return [round(statistics.median(a),2),round(a[math.ceil(.95*len(a))-1],2),round(a[-1],2)]
def target(title,tag,w,h):
    from PySide6.QtCore import Qt,QRect,QTimer
    from PySide6.QtGui import QPainter,QColor,QFont
    from PySide6.QtWidgets import QApplication,QWidget
    app=QApplication([])
    events=(HERE/(tag+'.jsonl')).open('w',encoding='utf8',buffering=1)
    rng=random.SystemRandom()
    def record(**r):print(json.dumps(dict(t=now(),**r)),file=events)
    class Form(QWidget):
        def __init__(self):
            super().__init__(None,Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint)
            self.setWindowTitle(title)
            self.resize(w,h);self.move((1920-w)//2,(1080-h)//2)
            self.n=0;self.used=set()
            self.next_code()
        def next_code(self):
            while True:
                s=str(rng.randrange(10000000,100000000))
                if s not in self.used:break
            self.used.add(s);self.code=s
            self.update()
        def paintEvent(self,e):
            p=QPainter(self)
            p.fillRect(self.rect(),QColor('#102330'))
            font=QFont('Arial');font.setPixelSize(24)
            p.setFont(font);p.setPen(QColor('#79dfc4'))
            p.drawText(60,68,'OK-WW    /    LOCAL OCR + INPUT     /     %d x %d'%(w,h))
            p.setPen(QColor('#ffffff'))
            p.drawText(60,118,'Read the last digit, then select its parity.')
            box=QRect(w//2-320,h//2-155,640,160)
            p.fillRect(box,QColor('#ffffff'));p.setPen(QColor('#000000'))
            font.setPixelSize(82);p.setFont(font)
            p.drawText(box,Qt.AlignmentFlag.AlignCenter,self.code)
            for b in (0,1):
                r=QRect(w//2-305+320*b,h//2+60,290,100)
                p.fillRect(r,QColor(['#306ab3','#097562'][b]))
                p.setPen(QColor('#ffffff'));font.setPixelSize(30);p.setFont(font)
                p.drawText(r,Qt.AlignmentFlag.AlignCenter,['EVEN','ODD'][b])
            p.setPen(QColor('#b4ccdf'));font.setPixelSize(24);p.setFont(font)
            p.drawText(60,h-64,'Completed   %d       /       Offline test window      /      Esc to stop'%self.n)
            p.end()
            record(kind='paint',code=self.code,index=self.n)
        def mousePressEvent(self,e):
            x,y=round(e.position().x()),round(e.position().y())
            record(kind='press',code=self.code,x=x,y=y)
        def mouseReleaseEvent(self,e):
            x,y=round(e.position().x()),round(e.position().y())
            b=int(x>=w//2)
            hit=abs(x-(w//2-160+320*b))<145 and abs(y-(h//2+110))<50
            correct=hit and b==int(self.code[-1])%2
            record(kind='release',code=self.code,x=x,y=y,correct=correct)
            if correct:
                self.n+=1;self.next_code()
        def keyPressEvent(self,e):
            if e.key()==Qt.Key.Key_Escape:self.close()
    win=Form();win.show();win.raise_();win.activateWindow()
    QTimer.singleShot(150000,app.quit)
    app.exec();events.close()
def controller(title,tag,w,h,n):
    os.chdir(WD);sys.path.insert(0,str(WD))
    import win32gui as g,win32con as c,win32process as p
    import numpy as np,cv2
    from ok.device.capture_methods.hwnd_window import HwndWindow
    from ok.device.capture_methods import bitblt
    from ok.device.interaction_methods.post_message import PostMessageInteraction
    from onnxocr.onnx_paddleocr import ONNXPaddleOcr
    model=ONNXPaddleOcr(use_openvino=True,use_npu=True)
    proc=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),tag,str(w),str(n),'target'],cwd=HERE)
    hwnd=win=cap=None
    stop=threading.Event()
    try:
        for _ in range(120):
            hwnd=g.FindWindow(None,title)
            if hwnd or proc.poll() is not None:break
            time.sleep(.1)
        def own():
            return hwnd and g.IsWindow(hwnd) and g.GetWindowText(hwnd)==title and p.GetWindowThreadProcessId(hwnd)[1]==proc.pid
        if not own(): raise RuntimeError('test window missing')
        # Only the preferences and device manager are fixtures; actual HWND lookup runs in OK-Script.
        class Opt(dict):pass
        gc=SimpleNamespace(get_config=lambda key:Opt())
        dm=SimpleNamespace(config={'selected_hwnd':0},get_preferred_device=lambda:None,
                           in_child_session=False,executor=None,capture_method=None)
        cls=g.GetClassName(hwnd)
        win=HwndWindow(stop,title,Path(sys.executable).name,w,h,hwnd_class=cls,global_config=gc,device_manager=dm)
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
        # Wine can expose the HWND well before Qt paints the first frame.
        # Wait on two visible corners of the white code panel, never on the answer file.
        initial=now()
        while now()-initial<8:
            if not ready():raise RuntimeError('test window lost focus during warm-up')
            buf=cap.do_get_frame()
            if (buf is not None and buf.shape[:2]==(h,w)
                    and buf[h//2-148,w//2-312,:3].min()>235
                    and buf[h//2-3,w//2+312,:3].min()>235):
                break
            time.sleep(.04)
        else:raise RuntimeError('Qt did not paint a visible test code panel')
        print('first panel',round(now()-initial,3))
        codes=[];attempts=[];sent=[];feedback=[];last=None;bad=0
        start=now()
        while now()-start<95 and len(attempts)<n*4:
            t=now()
            if not ready():raise RuntimeError('test window lost focus')
            img=cap.do_get_frame()
            if img is None or img.shape[:2]!=(h,w):
                raise RuntimeError('frame unavailable')
            frame=now()
            if not attempts:cv2.imwrite(str(HERE/(tag+'.png')),img[:,:,:3])
            crop=np.ascontiguousarray(img[h//2-155:h//2+5,w//2-320:w//2+320,:3])
            result=model.ocr(crop)
            digits=''.join(l[1][0] for page in result if page for l in page).replace(' ','')
            t1=now()
            attempts.append(dict(start=t,captured=frame,read=t1,digits=digits))
            if not re.fullmatch('[0-9]{8}',digits):
                bad+=1
                if bad>5:break
                continue
            if digits==last:
                if now()-sent[-1]>2:break
                time.sleep(.01);continue
            if last is not None:feedback.append((t1-sent[-1])*1000)
            codes.append(digits)
            if len(sent)>=n:break
            px=w//2-160+320*(int(digits[-1])%2)
            if not ready():raise RuntimeError('unsafe input target')
            sent.append(now())
            inp.click(px,h//2+110,down_time=.012)
            last=digits
        end=now()
        time.sleep(.15)
        records=[json.loads(r) for r in (HERE/(tag+'.jsonl')).read_text().splitlines() if r.endswith('}')]
        downs=[r for r in records if r['kind']=='press']
        ups=[r for r in records if r['kind']=='release']
        source=list(dict.fromkeys(r['code'] for r in records if r['kind']=='paint'))
        correct=sum(a==b for a,b in zip(codes,source))
        a=dict(tag=tag,size=[w,h],title=title,class_name=cls,hwnd_matched=win.hwnd==hwnd,goal=n,
               seconds=round(end-start,3),sent=len(sent),presses=len(downs),releases=len(ups),correct_choices=sum(r['correct'] for r in ups),
               distinct_source=len(source),ocr_exact=correct,ocr_codes=len(codes),even=sum(int(s[-1])%2==0 for s in codes[:len(sent)]),
               exact_transitions=sum(codes[i:i+2]==source[i:i+2] for i in range(min(len(sent),len(codes)-1,len(source)-1))),
               invalid_reads=bad,attempts=len(attempts),capture_ms=stats([(a['captured']-a['start'])*1000 for a in attempts]),
               ocr_ms=stats([(a['read']-a['captured'])*1000 for a in attempts]),
               send_to_confirmed_text_ms=stats(feedback),triplets='p50,p95,max',complete=(source==codes and len(codes)==n+1 and len(ups)==len(downs)==n and all(r['correct'] for r in ups)))
        (HERE/(tag+'-reads.json')).write_text(json.dumps(dict(reads=attempts,sends=sent),indent=2))
        (HERE/(tag+'.json')).write_text(json.dumps(a,indent=2))
        print(a)
    finally:
        stop.set()
        if win:win.stop()
        if cap:cap.close()
        if hwnd and own():g.PostMessage(hwnd,c.WM_CLOSE,0,0)
        print('fixture exit',proc.wait(timeout=8))
if __name__=='__main__':
    tag=sys.argv[1]
    if not re.fullmatch('loop[a-zA-Z0-9]+',tag):raise ValueError(tag)
    w=int(sys.argv[2]);h={1280:720,1920:1080}[w];n=int(sys.argv[3])
    if not 1<=n<=200:raise ValueError(n)
    title='OKWW LOCAL OCR '+tag
    is_target=sys.argv[4:]==['target']
    sys.stdout=sys.stderr=(HERE/(tag+('-target' if is_target else '')+'.log')).open('w',encoding='utf8',buffering=1)
    try:
        if is_target:target(title,tag,w,h)
        else:controller(title,tag,w,h,n)
    except Exception:traceback.print_exc()
