"""Winlator: read only a marked, centered test panel. Store no screenshots."""
from types import SimpleNamespace
import hashlib,json,re,threading,time,os

def load_model():
    os.environ['OPENVINO_TELEMETRY_DISABLED']='1'
    from onnxocr.onnx_paddleocr import ONNXPaddleOcr
    return ONNXPaddleOcr(use_openvino=True,use_npu=True)

def observe(model,hwnd,ready,end):
    import numpy as np
    from ok.device.capture_methods import bitblt
    roi=SimpleNamespace(hwnd=hwnd,hwnds=[],top_hwnd=0,x=0,y=0,width=1920,height=1080,
        window_width=1920,window_height=1080,real_x_offset=640,real_y_offset=424,
        real_width=640,real_height=240,visible=True,exists=True,visible_monitors=[])
    cap=bitblt.BitBltCaptureMethod(roi);cap.exit_event=threading.Event()
    now=time.monotonic
    start=now();frames=reads=0
    try:
        while now()<end and ready():
            a=time.perf_counter()
            img=cap.do_get_frame()
            b=time.perf_counter()
            if img is None or img.shape[:2]!=(240,640):raise ValueError('invalid ROI')
            frames+=1
            edges=np.flatnonzero(img[46,:,:3].min(axis=1)>220)
            if len(edges)<500 or len(edges)>620 or abs(int(edges[0])+int(edges[-1])-640)>12:
                time.sleep(.01);continue
            left,right=int(edges[0]),int(edges[-1])+1
            bits=[int(img[212,int(left+(right-left)*(i+.5)/8),2]>140) for i in range(8)]
            seq=sum(v<<i for i,v in enumerate(bits))
            c=time.perf_counter()
            result=model.ocr(np.ascontiguousarray(img[36:196,left:right,:3]))
            digits=''.join(l[1][0] for page in result if page for l in page).replace(' ','')
            digest=hashlib.sha256(digits.encode()).hexdigest() if re.fullmatch('[0-9]{8}',digits) else None
            d=time.perf_counter()
            reads+=1
            print(json.dumps(dict(seq=seq,digest=digest,capture=(b-a)*1000,ocr=(d-c)*1000,t=now()-start)))
        print(json.dumps(dict(finished=True,frames=frames,reads=reads,seconds=now()-start)))
    finally:cap.close()
