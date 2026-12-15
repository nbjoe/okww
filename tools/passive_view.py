"""Time-limited, read-only Winlator sampling. No input object or action dispatch."""
import os
import time

now=time.perf_counter


def seconds_to_stop(until):
    value=until-time.time()
    if not 0<value<=6*3600:
        raise ValueError('invalid end time or clocks disagree')
    return value


def observe(hwnd,guard,view,until):
    import cv2
    import numpy as np
    from config import config
    from ok.feature.FeatureSet import FeatureSet
    from viewer_device import capture
    from game_probe import title_labels,emit

    os.environ['OPENVINO_TELEMETRY_DISABLED']='1'
    from onnxocr.onnx_paddleocr import ONNXPaddleOcr
    end=now()+seconds_to_stop(until)
    model=ONNXPaddleOcr(use_openvino=True,use_npu=True)
    features=FeatureSet(False,None,**config['template_matching'])
    with capture(hwnd,guard) as native:
        emit(manager=type(native).__name__,method=native.get_name(),stop_at=until)
        start=report=next_sample=next_ocr=now()
        n=changed=hits=reads=labels=perfect=connect=invalid=missed=0
        last=None
        last_change=now()
        buckets=[[],[],[]]
        def summary(done):
            def percentile(xs):
                return np.percentile(xs,[50,95,100]).round(2).tolist() if xs else []
            emit(mode='observe',seconds=round(now()-start,3),at=round(time.time(),3),
                 frames=n,changes=changed,hits=hits,reads=reads,labels=labels,perfect=perfect,
                 connect=connect,invalid=invalid,
                 capture_ms=percentile(buckets[0]),match_ms=percentile(buckets[1]),
                 ocr_ms=percentile(buckets[2]),finished=done)
            for group in buckets:
                group.clear()
        while now()<end and time.time()<until:
            guard()
            remaining=next_sample-now()
            if remaining>0:
                time.sleep(min(.2,remaining))
                continue
            next_sample=now()+.5
            t=now()
            frame=native.do_get_frame()
            t1=now()
            if frame is None:
                raise RuntimeError('no capture')
            client=view.crop(frame)
            small=cv2.cvtColor(cv2.resize(client,(160,90),interpolation=cv2.INTER_AREA),cv2.COLOR_BGRA2GRAY)
            if small.std()<5:
                invalid+=1
                if now()-last_change>10:
                    raise RuntimeError('review blank image')
                continue
            if last is not None and np.count_nonzero(cv2.absdiff(small,last)>3)>20:
                changed+=1
                last_change=now()
            if now()-last_change>30:
                raise RuntimeError('review static image')
            last=small
            n+=1
            image=cv2.resize(client[:,:,:3],(1920,1080),interpolation=cv2.INTER_CUBIC)
            match=features.find_one_feature(image,'login_account',limit=1,x=.91,y=.1,to_x=.98,to_y=.72)
            hit=bool(match and match[0].confidence>=.8)
            hits+=int(hit)
            missed=0 if hit else missed+1
            buckets[0].append((t1-t)*1000)
            buckets[1].append((now()-t1)*1000)
            if missed>=6:
                raise RuntimeError('review changed title screen')
            if now()>=next_ocr:
                next_ocr=now()+20
                t2=now()
                result=title_labels(model,image)
                buckets[2].append((now()-t2)*1000)
                reads+=1
                count=len(result['connect'])+len(result['menu'])
                labels+=count
                perfect+=int(count==6)
                connect+=int(bool(result['connect']))
            if n==1 or now()-report>=60:
                report=now()
                summary(False)
        guard()
        if not n or not reads:
            raise RuntimeError('no samples')
        summary(True)
