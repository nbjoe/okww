"""Wine-side feedback check for the stage 4 local input card."""
from contextlib import ExitStack
import ctypes
import json
import os
from pathlib import Path
import sys
import threading
import time
import traceback
from types import SimpleNamespace

here=Path(__file__).parent
wd=Path(sys.executable).parents[1]/'working'
now=time.perf_counter


def decode(frame,nonce):
    # 2560x1600 display, pillarboxed in a 1920x1080 stream.
    for width in (1728,1920):
        xs=[round(960+width*(.1225+i*.05-.5)) for i in range(16)]
        a=frame[443,xs,0]
        b=frame[529,xs,0]
        if not (((a>190)&(b<60))|((a<60)&(b>190))).all():
            continue
        word=sum(int(v>190)<<i for i,v in enumerate(a))
        if word>>8==nonce:
            return width,word&255
    return None


def main(pid,mode,nonce):
    start=now()
    until=int(sys.argv[-1]) if mode=='observe' else 0
    limit=start+35
    if until:
        from passive_view import seconds_to_stop
        limit=start+seconds_to_stop(until)+3
    os.chdir(wd)
    sys.path.insert(0,str(wd))
    sys.dont_write_bytecode=True
    import win32api as api
    import win32gui as g
    import win32process as p
    from ok.device.capture_methods import bitblt
    from ok.device.capture_methods.hwnd_window import HwndWindow

    def owned(h):
        return (h and g.IsWindow(h) and p.GetWindowThreadProcessId(h)[1]==pid
                and g.GetClassName(h)=='SDL_app' and g.GetClientRect(h)==(0,0,1920,1080))
    while now()-start<27:
        h=g.GetForegroundWindow()
        if owned(h):
            break
        time.sleep(.07)
    else:
        raise RuntimeError('SDL foreground missing')
    class Opt(dict):pass
    gc=SimpleNamespace(get_config=lambda key:Opt())
    dm=SimpleNamespace(config={'selected_hwnd':0},get_preferred_device=lambda:None,
                       in_child_session=False,executor=None,capture_method=None)
    stop=threading.Event()
    win=HwndWindow(stop,g.GetWindowText(h),'Moonlight.exe',1920,1080,hwnd_class='SDL_app',
                   global_config=gc,device_manager=dm)
    cap=None
    try:
        def ready():
            return (owned(h) and g.GetForegroundWindow()==h and win.hwnd==h
                    and win.top_hwnd in (0,h) and (win.width,win.height)==(1920,1080))
        for _ in range(40):
            if ready():break
            time.sleep(.05)
        if not ready():
            raise RuntimeError('unmatched viewer')
        bitblt.render_full=True
        cap=bitblt.BitBltCaptureMethod(win)
        dm.capture_method=cap
        def guard():
            if not ready() or now()>limit:
                raise RuntimeError('viewer focus or time limit')
        if mode=='observe':
            from passive_view import observe
            from stream_geometry import View
            sys.argv[0]=str(wd/'main.py')
            return observe(h,guard,View((2560,1600),(1920,1080),tuple(map(int,nonce.split(',')))),until)
        if mode in ('view','lookup','features','labels','roi','hover','manager','compare'):
            import game_probe
            return game_probe.run(h,cap,guard,mode,tuple(map(int,nonce.split(','))),start)
        nonce=int(nonce)
        from ok.device.interaction_methods.post_message import PostMessageInteraction
        inp=PostMessageInteraction(cap,win)
        def ack(n,timeout=1.2):
            begin=now()
            last=None
            while now()-begin<timeout:
                guard()
                frame=cap.do_get_frame()
                if frame is not None:
                    last=decode(frame,nonce)
                    if last and last[1]==n:
                        print(json.dumps(dict(ack=n,width=last[0],elapsed=round(now()-start,4),
                                              wait_ms=round((now()-begin)*1000,2))))
                        return last[0]
                time.sleep(.015)
            if frame is not None:
                print('sample',frame[443,100:1900:45,0].tolist(),frame[529,100:1900:45,0].tolist())
            raise TimeoutError(('feedback',n,last))
        width=ack(0,6)
        time.sleep(.3)
        left,right=960-width//4,960+width//4
        def aim(x):
            guard()
            if mode=='scan':
                api.SetCursorPos(g.ClientToScreen(h,(x+24,810)))
                time.sleep(.08)
            if mode!='post':
                pt=g.ClientToScreen(h,(x,810))
                api.SetCursorPos(pt)
                time.sleep(.06)
                if max(abs(v-u) for v,u in zip(api.GetCursorPos(),pt))>3:
                    raise RuntimeError('cursor did not align')
            inp.move(x,810)
            time.sleep(.1)
            if mode=='scan':
                end=now()+1
                while now()<end:
                    guard()
                    frame=cap.do_get_frame()
                    if frame is not None and decode(frame,nonce)==(width,count):
                        spots=frame[810,[round(960-width*.05),round(960+width*.05)],0]
                        if spots[int(x==right)]>190 and spots[int(x!=right)]<60:
                            print('aim confirmed',x,count)
                            break
                    time.sleep(.02)
                else:
                    raise RuntimeError('host cursor not confirmed')
        def release(action):
            if owned(h):
                action()
            if mode!='post':
                time.sleep(.05)
        def press(undo,key,x=None):
            guard()
            if key=='shift' and mode=='scan':
                from shift_window import scan
                g.PumpWaitingMessages()
                undo.callback(scan,False)
                scan(True)
                for _ in range(10):
                    g.PumpWaitingMessages()
                    time.sleep(.01)
                print('scan shift',api.GetAsyncKeyState(16),api.GetAsyncKeyState(0xa0))
            elif key=='shift' and mode!='post':
                undo.callback(api.keybd_event,16,42,2,0)
                undo.callback(release,lambda: inp.send_key_up(key))
                api.keybd_event(16,42,0,0)
                time.sleep(.04)
                print('shift async',api.GetAsyncKeyState(16),api.GetAsyncKeyState(0xa0))
                inp.send_key_down(key)
            elif x is None:
                undo.callback(release,lambda: inp.send_key_up(key))
                inp.send_key_down(key)
            else:
                undo.callback(release,lambda: inp.mouse_up(key))
                inp.mouse_down(x,810,key=key)
            time.sleep(.055)
        if mode=='relative':
            for dx,dy in [(70,0),(0,50),(-70,0),(0,-50)]:
                guard()
                api.mouse_event(1,dx,dy,0,0)
                print('relative',dx,dy,api.GetCursorPos())
                time.sleep(.24)
            ack(0)
        elif mode in ('focus','drop'):
            aim(left)
            with ExitStack() as undo:
                press(undo,'g')
                press(undo,'left',left)
                ack(2)
                if mode=='drop':
                    guard()
                    print('disconnect',pid,flush=True)
                    os.kill(pid,9)
                    return
                panel=g.CreateWindowEx(8,'STATIC','Lab focus',0x80000000,20,20,240,80,0,0,0,None)
                try:
                    g.ShowWindow(panel,5)
                    g.SetForegroundWindow(panel)
                    time.sleep(.35)
                    if g.GetForegroundWindow()!=panel:
                        raise RuntimeError('focus did not switch')
                    print('focus changed')
                finally:
                    g.DestroyWindow(panel)
                    if owned(h):g.SetForegroundWindow(h)
            time.sleep(.2)
            ack(4)
        elif mode in ('post','aligned','scan'):
            count=0
            for chord in [('w',),('a',),('s',),('d',),('shift','space'),('b',)]:
                with ExitStack() as undo:
                    for key in chord:
                        press(undo,key)
                    if key=='b':time.sleep(.25)
                count+=len(chord)*2
                ack(count)
            for key,x in [('left',left),('right',right),('left',right)]:
                aim(x)
                with ExitStack() as undo:
                    if count==18:
                        press(undo,'w')
                        count+=2
                    press(undo,key,x)
                    time.sleep(.15)
                count+=2
                ack(count)
        else:
            raise ValueError(mode)
        print('complete',mode)
    finally:
        stop.set()
        win.stop()
        if cap:cap.close()


if __name__=='__main__':
    pid,name,mode,nonce=sys.argv[1:5]
    sys.stdout=sys.stderr=(here/(name.removesuffix('_stream')+'_probe.txt')).open('x',buffering=1)
    try:
        main(int(pid),mode,nonce)
    except Exception:
        traceback.print_exc()
        sys.exit(1)
