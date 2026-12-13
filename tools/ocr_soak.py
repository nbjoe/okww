"""Run inside the Winlator desktop. No target app, no network, deterministic test images."""
import os, sys, time, json, traceback, math, statistics, datetime, re
from pathlib import Path
HERE=Path(__file__).resolve().parent
os.chdir(HERE)
os.environ['OPENVINO_TELEMETRY_DISABLED']='1'
prefix=sys.argv[2] if len(sys.argv)>2 else 'ocr'
if not re.fullmatch('ocr(?:-[a-zA-Z0-9]+)?',prefix):raise ValueError(prefix)
sys.stdout=sys.stderr=(HERE/(prefix+'-run.log')).open('w',encoding='utf-8',buffering=1)
def ms_stats(t):
    s=sorted(t)
    return {k:round(v,2) for k,v in dict(p50=statistics.median(s),p95=s[math.ceil(.95*len(s))-1],max=max(s),mean=sum(t)/len(t)).items()}
def main():
    import cv2, numpy as np, psutil
    from PIL import Image,ImageDraw,ImageFont
    from onnxocr.onnx_paddleocr import ONNXPaddleOcr
    from openvino import Core
    np.set_printoptions(threshold=10)
    seconds=int(sys.argv[1]) if len(sys.argv)>1 else 1800
    rate=2
    stamp=datetime.datetime.now().isoformat(timespec='seconds')
    proc=psutil.Process()
    def mb():return round(proc.memory_info().rss/1048576,1)
    print('start',stamp,seconds,Core().available_devices,os.getpid())
    frames={}
    f=ImageFont.truetype(str(HERE/'noto.ttc'),66,index=2)
    for text in ['视觉测试','12345678','图像识别','19201080','OKWW 12345']:
        im=Image.new('RGB',(640,160),'white')
        ImageDraw.Draw(im).text((24,12),text,font=f,fill='black')
        frames[text]=np.array(im)[:,:,::-1].copy()
    model=ONNXPaddleOcr(use_openvino=True,use_npu=True)
    labels=list(frames)
    def run(i):
        label=labels[i%len(labels)]
        t=time.perf_counter()
        a=model.ocr(frames[label])
        dt=(time.perf_counter()-t)*1000
        text=''.join(line[1][0] for page in a if page for line in page)
        return label,text,dt
    def correct(label,text):return text.replace(' ','')==label.replace(' ','')
    for i in range(len(labels)):print('warm',run(i))
    fast=[run(i) for i in range(100)]
    summary=dict(start=stamp,burst_100=ms_stats([x[2] for x in fast]),burst_correct=sum(correct(a,b) for a,b,_ in fast),duration_goal=seconds,requested_hz=rate,images=list(labels))
    print(summary)
    summary['timed_start']=datetime.datetime.now().isoformat(timespec='milliseconds')
    t0=time.perf_counter()
    i=0
    stats={l:[0,0] for l in labels}
    dts=[];memory=[]; missed=0
    with (HERE/(prefix+'-intervals.jsonl')).open('w',encoding='utf-8',buffering=1) as log:
        while (t:=time.perf_counter()-t0)<seconds:
            label,text,dt=run(i)
            stats[label][0]+=int(correct(label,text))
            stats[label][1]+=1
            dts.append(dt)
            if not correct(label,text) and i<25:print('mismatch',label,text)
            i+=1
            if i==1 or i%60==0:
                memory.append(mb())
                row=dict(elapsed=round(time.perf_counter()-t0,2),count=i,stats=stats,rss_mib=memory[-1],ms_last60=ms_stats(dts[-60:]))
                print(json.dumps(row,ensure_ascii=False),file=log)
            remain=(i/rate)-(time.perf_counter()-t0)
            if remain>0:time.sleep(remain)
            else:missed+=1
    summary.update(elapsed=round(time.perf_counter()-t0,2),total=i,accuracy=stats,latency_ms=ms_stats(dts),rss_first_mib=memory[0],rss_last_mib=mb(),rss_peak_sampled_mib=max(memory),late_samples=missed,finished=datetime.datetime.now().isoformat(timespec='seconds'))
    print('finished',summary)
    (HERE/(prefix+'-final.json')).write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':
    try:main()
    except BaseException:traceback.print_exc();raise
