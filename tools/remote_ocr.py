"""Guest-only, no access to the source digits. Read confirmed cards in order."""
import json,re,threading,time
from types import SimpleNamespace
from time import perf_counter as now

def press(inp,ready,mode,digit):
    # No system input. Release only through the original viewer interaction.
    chord=[digit] if mode=='digits' else [
        ['a'],['space'],['enter'],['left'],['right'],['b'],['c'],['d','f'],['shift','g'],['7']
    ][int(digit)]
    for i in range(3 if chord==['c'] else 1):
        if i:time.sleep(.045)
        held=[]
        try:
            for key in chord:
                if not ready():raise RuntimeError('viewer lost focus')
                inp.send_key_down(key)
                held.append(key)
                time.sleep(.35 if key=='b' else .035)
        finally:
            for key in reversed(held):
                inp.send_key_up(key)
                if len(chord)>1:time.sleep(.015)

def evaluate(mode,count,duration,hwnd,ready,full,inp):
    import numpy as np
    import win32api,win32gui
    from ok.device.capture_methods import bitblt
    from onnxocr.onnx_paddleocr import ONNXPaddleOcr
    model=ONNXPaddleOcr(use_openvino=True,use_npu=True)
    if mode=='matrix':
        # Local instance only. Distinguish the navigation cluster from keypad arrows.
        original=inp.make_lparam
        def extended(vk_code,is_up=False):
            param=original(vk_code,is_up=is_up)
            return param | (1<<24) if vk_code in (0x25,0x27) else param
        inp.make_lparam=extended
    roi=SimpleNamespace(hwnd=hwnd,hwnds=[],top_hwnd=0,x=0,y=0,width=1920,height=1080,
        window_width=1920,window_height=1080,real_x_offset=640,real_y_offset=300,
        real_width=640,real_height=192,visible=True,exists=True,visible_monitors=[])
    cap=full if mode=='full' else bitblt.BitBltCaptureMethod(roi)
    if cap!=full:cap.exit_event=threading.Event()
    def read():
        if not ready():raise RuntimeError('viewer lost focus')
        a=now();frame=cap.do_get_frame();b=now()
        if frame is None:raise ValueError('no frame')
        img=frame[300:492,640:1280] if mode=='full' else frame
        if img.shape[:2]!=(192,640):raise ValueError(img.shape)
        bits=img[170:183:12,15::40,0]>150
        seq=sum(int(v)<<j for j,v in enumerate(bits[0])) if (bits[0]^bits[1]).all() else -1
        return seq,img,(b-a)*1000
    def recognize(img):
        result=model.ocr(np.ascontiguousarray(img[:160,:,:3]))
        return ''.join(l[1][0] for page in result if page for l in page).replace(' ','')
    try:
        seq,img,_=read()
        print('warmup',mode,seq,img.shape,recognize(img),flush=True)
        start=post=now();previous=''
        for expected in range(count+1):
            polls=bad=0
            while True:
                if now()-post>5 or now()-start>duration:raise TimeoutError(('waiting for',expected))
                seq,img,capture=read();polls+=1
                if seq!=expected:
                    time.sleep(.004);continue
                a=now();digits=recognize(img);b=now()
                if digits!=previous and re.fullmatch('[0-9]{8}',digits):break
                bad+=1
            print(json.dumps(dict(index=expected,mode=mode,digits=digits,ms=(b-start)*1000,
                capture=capture,ocr=(b-a)*1000,feedback=(b-post)*1000,polls=polls,retries=bad)),flush=True)
            if expected==count:break
            if mode in ('digits','matrix'):
                previous=digits;post=now()
                press(inp,ready,mode,digits[-1])
                continue
            if not ready():raise RuntimeError('unsafe click')
            x=480+960*(int(digits[-1])%2)
            point=win32gui.ClientToScreen(hwnd,(x,810))
            if win32gui.WindowFromPoint(point)!=hwnd:raise RuntimeError('viewer covered')
            previous=digits;post=now()
            win32api.SetCursorPos(point)
            time.sleep(.012)
            if not ready() or win32api.GetCursorPos()!=point:raise RuntimeError('cursor displaced')
            inp.click(x,810,down_time=.012)
        print('ocr complete',count,flush=True)
    finally:
        if cap!=full:cap.close()
