"""Winlator-only, read-only measurements. Never serialize game pixels or OCR text."""
import json
import os
import sys
import time
from pathlib import Path

from stream_geometry import View

now=time.perf_counter


def emit(**kwargs):
    print(json.dumps(kwargs),flush=True)


def lookup(hwnd):
    from config import config,version
    from ok.util.window import find_hwnd
    cfg=config['windows']
    def match(exe,cls,selected=0):
        found=find_hwnd(None,exe,0,0,class_name=cls,selected_hwnd=selected)
        return bool(found[1]),found[1]==hwnd
    emit(version=version,stock=match(cfg['exe'],cfg['hwnd_class']),
         selected=match(cfg['exe'],cfg['hwnd_class'],hwnd),
         moon=match('Moonlight.exe','SDL_app',hwnd))


def title_labels(model,frame):
    import numpy as np
    labels={}
    for name,x1,y1,x2,y2 in [('menu',1720,90,1900,798),('connect',736,942,1184,1040)]:
        blocks=model.ocr(np.ascontiguousarray(frame[y1:y2,x1:x2,:3]))
        text=''.join(l[1][0] for page in blocks if page for l in page).replace(' ','')
        labels[name]=[token for token in ('退出','公告','工具','账号','设置','点击连接') if token in text]
    return labels


def run(h,cap,guard,mode,rect,start):
    import cv2
    import numpy as np
    view=View((2560,1600),(1920,1080),rect)
    emit(client=rect,crop=view.bounds)
    if mode=='roi':
        return regions(h,cap,guard,view,start)
    if mode!='view':
        sys.argv[0]=str(Path.cwd()/'main.py')
        lookup(h)
    if mode=='manager':
        import viewer_device
        with viewer_device.capture(h,guard) as native:
            emit(manager=type(native).__name__,method=native.get_name())
            return run(h,native,guard,'features',rect,start)
    if mode in ('labels','hover','compare'):
        os.environ['OPENVINO_TELEMETRY_DISABLED']='1'
        from onnxocr.onnx_paddleocr import ONNXPaddleOcr
        model=ONNXPaddleOcr(use_openvino=True,use_npu=True)
    deadline=min(now()+10,start+34)
    frames=black=changes=0
    last=None
    timings=[]
    t0=now()
    while now()<deadline:
        guard()
        t=now()
        frame=cap.do_get_frame()
        timings.append((now()-t)*1000)
        if frame is None:
            raise ValueError('missing frame')
        client=view.crop(frame)
        gray=cv2.cvtColor(cv2.resize(client,(160,90),interpolation=cv2.INTER_AREA),cv2.COLOR_BGRA2GRAY)
        if gray.max()<25 or gray.std()<3:
            black+=1
            time.sleep(.03)
            continue
        if last is not None and np.count_nonzero(cv2.absdiff(gray,last)>3)>20:
            changes+=1
        last=gray
        frames+=1
        if mode in ('labels','hover','compare'):
            image=cv2.resize(client[:,:,:3],(1920,1080),interpolation=cv2.INTER_CUBIC)
            labels=title_labels(model,image)
            emit(labels=labels)
            if mode in ('hover','compare'):
                if '设置' not in labels['menu'] or '点击连接' not in labels['connect']:
                    raise RuntimeError('title settings not verified')
                if frames==2:
                    hover(h,cap,guard,view)
                    if mode=='compare':
                        from stream_probe import decode
                        emit(switch_to_card=True)
                        while now()-start<31:
                            guard()
                            candidate=cap.do_get_frame()
                            if candidate is not None and decode(candidate,183)==(1728,0):
                                emit(card=True)
                                hover(h,cap,guard,view)
                                emit(mode=mode,finished=True)
                                return
                            time.sleep(.06)
                        raise RuntimeError('control not visible')
        if frames==1:
            emit(luma=round(float(gray.mean()),2),spread=round(float(gray.std()),2))
            if mode=='features':
                from config import config
                from ok.feature.FeatureSet import FeatureSet
                features=FeatureSet(False,None,**config['template_matching'])
                image=cv2.resize(client[:,:,:3],(1920,1080),interpolation=cv2.INTER_CUBIC)
                for name in ('esc_setting','char_1_text','char_2_text','char_3_text','login_account',
                             'login_close','team_close','map_my_location','gray_book_quest','btn_dialog_close'):
                    guard()
                    result=features.find_one_feature(image,name,limit=1,threshold=.001)
                    emit(feature=name,score=round(float(result[0].confidence),4) if result else None)
                # The title menu can shift vertically across client updates. Keep the
                # original score threshold and check only the rightmost strip.
                for name in ('login_account','esc_setting'):
                    boxes=features.find_one_feature(image,name,limit=1,x=.91,y=.1,to_x=.98,to_y=.72,
                                                    threshold=.001)
                    emit(strip=name,score=round(float(boxes[0].confidence),4) if boxes else None,
                         pos=[boxes[0].x,boxes[0].y] if boxes else None,
                         matched=bool(boxes and boxes[0].confidence>=features.default_threshold))
        if mode!='view' and frames>=4:
            break
    duration=now()-t0
    if not frames:
        raise RuntimeError('no usable frames')
    emit(mode=mode,frames=frames,rejected=black,seconds=round(duration,3),changes=changes,
         fps=round(frames/duration,2),bitblt_ms=np.percentile(timings,[50,95]).round(2).tolist(),
         finished=True)


def hover(hwnd,cap,guard,view):
    """Move only, in the paired viewer, after positive title detection."""
    import win32gui as g
    import win32api as api
    from ok.device.interaction_methods.post_message import PostMessageInteraction
    inp=PostMessageInteraction(cap,cap.hwnd_window)
    for x in (1716,1816):
        guard()
        point=view.to_stream(x,684)
        api.SetCursorPos(g.ClientToScreen(hwnd,point))
        time.sleep(.06)
        guard()
        inp.move(*point)
        emit(hover=point,local=g.ScreenToClient(hwnd,api.GetCursorPos()))
        time.sleep(.65)


def regions(hwnd,full,guard,view,start):
    import threading
    from types import SimpleNamespace
    import cv2
    import numpy as np
    from ok.device.capture_methods import bitblt
    x,y,r,b=view.bounds
    win=SimpleNamespace(hwnd=hwnd,hwnds=[],top_hwnd=0,x=0,y=0,width=1920,height=1080,
        window_width=1920,window_height=1080,real_x_offset=x,real_y_offset=y,
        real_width=r-x,real_height=b-y,visible=True,exists=True,visible_monitors=[])
    region=bitblt.BitBltCaptureMethod(win)
    region.exit_event=threading.Event()
    try:
        def measure(obj):
            guard()
            a=now()
            frame=obj.do_get_frame()
            ms=(now()-a)*1000
            if frame is None:
                raise ValueError('missing ROI')
            if obj is full:
                frame=view.crop(frame)
            if frame.shape[:2]!=(b-y,r-x):
                raise ValueError('bad region dimensions')
            return cv2.resize(frame[:,:,:3],(160,90),interpolation=cv2.INTER_AREA),ms
        times=[[],[]]
        differences=[]
        while now()-start<33 and len(differences)<80:
            order=(full,region) if len(differences)%2==0 else (region,full)
            (first,t1),(second,t2)=map(measure,order)
            if min(first.std(),second.std())<5:
                time.sleep(.04)
                continue
            differences.append(float(cv2.absdiff(first,second).mean()))
            times[int(order[0] is region)].append(t1)
            times[int(order[1] is region)].append(t2)
        if len(differences)<30:
            raise RuntimeError('insufficient pairs')
        emit(pairs=len(differences),full_ms=np.percentile(times[0],[50,95]).round(2).tolist(),
             roi_ms=np.percentile(times[1],[50,95]).round(2).tolist(),
             mae=np.percentile(differences,[50,95,100]).round(3).tolist(),finished=True)
    finally:
        region.close()
