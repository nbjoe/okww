"""Read-only checks by default. The separate hover mode only moves the pointer."""
import contextlib
import ctypes
import json
import subprocess
from pathlib import Path
import sys
import threading
import time

from PIL import ImageGrab
from stage4 import EVIDENCE, a, c, g, game, keys_down, wp
from notice import reader


def geometry(hwnd):
    if not hwnd or not g.IsWindow(hwnd) or g.IsIconic(hwnd):
        raise RuntimeError('game window unavailable')
    if g.GetClientRect(hwnd)!=(0,0,1920,1080) or (a.GetSystemMetrics(0),a.GetSystemMetrics(1))!=(2560,1600):
        raise RuntimeError('unsupported client or display size')
    x,y=g.ClientToScreen(hwnd,(0,0))
    if not (0<=x<=640 and 0<=y<=520):
        raise RuntimeError('game client outside screen')
    return x,y,x+1920,y+1080


def visible(hwnd,rect):
    return (g.GetForegroundWindow()==hwnd and geometry(hwnd)==rect and
            all(g.GetAncestor(g.WindowFromPoint((x,y)),2)==hwnd
                for x in range(rect[0]+40,rect[2],300) for y in range(rect[1]+30,rect[3],170)))


def grab(hwnd,rect):
    if not visible(hwnd,rect):
        raise RuntimeError('target not foreground or covered')
    image=ImageGrab.grab(bbox=rect)
    if not visible(hwnd,rect):
        raise RuntimeError('foreground changed')
    return image


def inspect(check,frame):
    # OCR is for stop conditions only. The Winlator probe handles application vision.
    return check(frame.crop((140,100,1780,960)))


@contextlib.contextmanager
def foreground():
    ctypes.windll.user32.SetProcessDPIAware()
    h=game()
    rect=geometry(h)
    prev=g.GetForegroundWindow()
    old=a.GetCursorPos()
    if keys_down():
        raise RuntimeError('host input busy')
    try:
        if prev!=h:
            g.SetForegroundWindow(h)
            time.sleep(.9)
        if not visible(h,rect):
            raise RuntimeError('game is not fully visible')
        yield h,rect
    finally:
        if prev and prev!=h and g.IsWindow(prev) and g.GetForegroundWindow()==h:
            with contextlib.suppress(Exception):
                g.SetForegroundWindow(prev)
                time.sleep(.25)
                if g.GetForegroundWindow()==prev and not keys_down():
                    a.SetCursorPos(old)


def review():
    from PIL import ImageDraw
    with reader() as check, foreground() as (hwnd,rect):
        frame=grab(hwnd,rect)
        # Local, downsampled preview, with lower edge hidden to avoid including player IDs.
        preview=frame.resize((960,540))
        ImageDraw.Draw(preview).rectangle((0,512,960,540),fill='black')
        name='review_'+str(time.time_ns())+'.jpg'
        with (EVIDENCE/name).open('xb') as output:
            preview.save(output,format='JPEG',quality=85)
        print(name,rect,flush=True)
        print('notice characters',inspect(check,frame),flush=True)


def stream(mode,until=None):
    from stage4 import prepare, pair, client, collect, sunshine
    if mode=='observe':
        if not until or not 120<=until-time.time()<=21600:
            raise ValueError('supply a local cutoff in 2 minutes to 6 hours')
    elif until is not None:
        raise ValueError('only read-only observation accepts a cutoff')
    tag=prepare(mode,('game_probe.py','stream_geometry.py','viewer_device.py','passive_view.py'))
    with reader() as check, contextlib.ExitStack() as stack:
        movement=mode in ('hover','compare')
        control=None
        if movement:
            hwnd,rect=stack.enter_context(foreground())
            inspect(check,grab(hwnd,rect))
        def valid():
            if keys_down():
                return False
            fg=g.GetForegroundWindow()
            if control:
                # The card can already cover the game while the game still has focus.
                # Only these two windows are allowed during this deliberate transition.
                if control.poll() is not None or not fg:
                    return False
                if fg!=hwnd:
                    return wp.GetWindowThreadProcessId(fg)[1]==control.pid
                return all(wp.GetWindowThreadProcessId(g.WindowFromPoint(pt))[1] in
                           (control.pid,wp.GetWindowThreadProcessId(hwnd)[1])
                           for pt in ((2036,908),(2136,908),(1280,800)))
            return visible(hwnd,rect)
        host=stack.enter_context(sunshine('quicksync',True,retain=tag,
                fixture_guard=valid if movement else None,mouse_only=movement,fast_disconnect=movement))
        pair(tag,host)
        with (contextlib.nullcontext((hwnd,rect)) if movement else foreground()) as (hwnd,rect):
            errors=[]
            stop=threading.Event()
            with (EVIDENCE/(tag+'.watch')).open('x',buffering=1) as log:
                def sample():
                    frame=grab(hwnd,rect)
                    n=inspect(check,frame)
                    print(json.dumps(dict(at=time.time(),chars=n)),file=log)
                    if until and (n>12 or time.time()>until+8):
                        raise RuntimeError('review central text or deadline')
                sample()
                def cursor():
                    with (EVIDENCE/(tag+'.cursor')).open('x',buffering=1) as out:
                        old=None
                        try:
                            while not stop.wait(.025):
                                if not valid():
                                    raise RuntimeError('unexpected foreground or input')
                                point=a.GetCursorPos()
                                phase='game' if g.GetForegroundWindow()==hwnd else 'card'
                                if (phase,point)!=old:
                                    print(json.dumps(dict(at=time.time(),pos=point,phase=phase)),file=out)
                                    old=phase,point
                        except Exception as exc:
                            errors.append(exc)
                            if host.poll() is None:
                                host.terminate()
                def watch():
                    nonlocal control
                    import guest
                    try:
                        checkpoint=0
                        while not stop.wait(1.5 if until else .3):
                            if control is not None:
                                continue
                            sample()
                            if until and time.monotonic()>=checkpoint:
                                checkpoint=time.monotonic()+60
                                file=guest.TOOLS+'/'+tag+'_probe.txt'
                                tail=guest.run('if test -f '+file+'; then tail -8 '+file+'; fi',timeout=5)
                                records=[s for s in tail.splitlines() if s.startswith(b'{"mode": "observe"') and s.endswith(b'}')]
                                if records:
                                    with (EVIDENCE/(tag+'.progress')).open('ab') as progress:
                                        progress.write(records[-1]+b'\n')
                            if mode=='compare':
                                file=guest.TOOLS+'/'+tag+'_probe.txt'
                                if b'"switch_to_card": true' in guest.run('if test -f '+file+'; then tail -8 '+file+'; fi',timeout=3):
                                    if stop.is_set() or not valid():
                                        return
                                    with (EVIDENCE/(tag+'.control')).open('xb') as events:
                                        control=subprocess.Popen([sys.executable,'tools/input_card.py','183'],
                                                stdout=events,creationflags=subprocess.CREATE_NO_WINDOW)
                    except Exception as exc:
                        errors.append(exc)
                        if host.poll() is None:
                            host.terminate()
                worker=threading.Thread(target=watch,daemon=True)
                worker.start()
                if movement:
                    tracker=threading.Thread(target=cursor,daemon=True)
                    tracker.start()
                try:
                    options=['absolute'] if movement else ([str(until)] if until else [])
                    client(tag,'stream','stream',mode,','.join(map(str,rect)),'1080',*options,until=until)
                finally:
                    stop.set()
                    if movement:
                        tracker.join(1)
                    worker.join(10)
                    if host.poll() is None:
                        host.terminate()
                    if control and control.poll() is None:
                        control.terminate()
                        control.wait(3)
                        time.sleep(.4)
                    raw=collect(tag)
                if errors:
                    raise errors[0]
                sample()
                if b'"finished": true' not in raw or b'Traceback' in raw:
                    raise RuntimeError('incomplete viewer measurement')


if __name__=='__main__':
    if sys.argv[1:]==['review']:
        review()
    elif len(sys.argv)==3 and sys.argv[1]=='observe':
        from datetime import datetime
        stream('observe',int(datetime.strptime(sys.argv[2],'%Y-%m-%dT%H:%M:%S').timestamp()))
    elif sys.argv[1:] in (['view'],['lookup'],['features'],['labels'],['roi'],['hover'],['manager'],['compare']):
        stream(sys.argv[1])
    else:
        raise SystemExit('game_view.py review | view | lookup | features | labels | roi | hover | manager | compare')
