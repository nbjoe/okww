"""One local, timed Sunshine session. Keyboard and mouse require the dedicated input card."""
import argparse
import contextlib
import ctypes
import json
import secrets
import shlex
import subprocess
import sys
import threading
import time

import psutil
import win32api as a
import win32con as c
import win32gui as g
import win32process as wp

import guest
from moon_host import confirm
from sun_probe import sunshine

EVIDENCE = guest.ROOT / 'logs/evidence'
KEYS = {1:'left', 2:'right', 16:'shift', 32:'space', 65:'a', 66:'b', 68:'d', 71:'g', 83:'s', 87:'w'}


def game():
    matches = []
    def collect(h, _):
        if (g.IsWindowVisible(h) and g.GetClassName(h)=='UnrealWindow'
                and g.GetWindowText(h).strip()=='鸣潮'
                and psutil.Process(wp.GetWindowThreadProcessId(h)[1]).name().lower()=='client-win64-shipping.exe'):
            matches.append(h)
    g.EnumWindows(collect, None)
    if len(matches)>1:
        raise RuntimeError('ambiguous game window')
    return matches[0] if matches else None


def keys_down():
    return [k for k in (*KEYS, 17, 18, 91, 92) if a.GetAsyncKeyState(k)<0]


def write(tag, suffix, data):
    with (EVIDENCE / (tag+suffix)).open('xb') as output:
        output.write(data)


@contextlib.contextmanager
def fixture(tag, nonce, mode):
    target = game()
    if keys_down():
        raise RuntimeError('host input busy')
    if target and not g.IsIconic(target):
        ctypes.windll.user32.ShowWindowAsync(target, c.SW_SHOWMINNOACTIVE)
        time.sleep(.6)
    if target and not g.IsIconic(target):
        print('game did not minimize, require full coverage by test window',flush=True)
    old = a.GetCursorPos()
    path = EVIDENCE/(tag+'.jsonl')
    with path.open('xb') as out:
        card = subprocess.Popen([sys.executable,'tools/input_card.py',str(nonce)], stdout=out,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        hwnd = None
        try:
            for _ in range(70):
                time.sleep(.08)
                if card.poll() is not None:
                    break
                rows = path.read_bytes().splitlines()
                for line in rows:
                    if line.endswith(b'}'):
                        row = json.loads(line)
                        if row['kind']=='ready':
                            hwnd = row['hwnd']
                            break
                if hwnd:
                    break
            def safe():
                return (hwnd and card.poll() is None and g.GetForegroundWindow()==hwnd
                        and wp.GetWindowThreadProcessId(hwnd)[1]==card.pid
                        and g.GetWindowRect(hwnd)==(0,0,2560,1600)
                        and all(g.GetAncestor(g.WindowFromPoint(pt),2)==hwnd for pt in
                                (a.GetCursorPos(),(640,1200),(1920,1200),(1280,800),(30,30),(2530,1570))))
            if not safe() or keys_down():
                raise RuntimeError('input fixture unavailable')
            yield safe
        finally:
            time.sleep(.4)
            stuck = keys_down()
            print('host held after stream', stuck, flush=True)
            write(tag,'.state',json.dumps(dict(held=stuck)).encode())
            # Even an input window that closed unexpectedly may leave an OS-level key down.
            allowed={'post':{87,65,83,68,16,32,66,1,2},'focus':{71,1},'drop':{71,1},'fastdrop':{71,1}}
            for k in stuck:
                if k not in allowed.get('post' if mode in ('aligned','scan') else mode,set()) or not (EVIDENCE/(tag+'_probe.txt')).exists():
                    continue
                if k in (1,2):
                    a.mouse_event(c.MOUSEEVENTF_LEFTUP if k==1 else c.MOUSEEVENTF_RIGHTUP,0,0)
                else:
                    a.keybd_event(k,0,c.KEYEVENTF_KEYUP,0)
            time.sleep(.12)
            print('after cleanup',keys_down(),flush=True)
            write(tag,'.cleanup',json.dumps(dict(held=keys_down())).encode())
            if hwnd and g.GetForegroundWindow()==hwnd and card.poll() is None:
                time.sleep(.12)
                if not keys_down():
                    a.SetCursorPos(old)
                g.PostMessage(hwnd,c.WM_CLOSE,0,0)
            if card.poll() is None:
                try:
                    card.wait(2)
                except subprocess.TimeoutExpired:
                    card.terminate()
                    card.wait(3)


def client(tag, phase, mode, *args, pin='-', until=None):
    if until is not None and (mode!='stream' or args[0]!='observe' or not 0<until-time.time()<=21600):
        raise ValueError('extended timer requires read-only observe mode')
    name = tag+'_'+phase
    file = guest.TOOLS+'/'+name+'.txt'
    guest.start(shlex.join([
        r'C:\ok-ww\data\apps\ok-ww\python\pythonw.exe',r'C:\OKWW-Test\moon_wine.py',
        mode,pin,name,*args]))
    deadline = time.monotonic()+(until-time.time()+22 if until else 48)
    while time.monotonic()<deadline:
        time.sleep(3 if until else .45)
        raw = guest.run('if test -f '+file+'; then cat '+file+'; fi',timeout=6)
        if b'finished' in raw.splitlines():
            break
    else:
        raise TimeoutError(phase)
    if mode=='pair':
        raw = raw.replace(pin.encode(), b'****')
    write(name,'.txt',raw)
    print(phase, raw.decode(errors='replace')[-450:], flush=True)
    return raw


def pair(tag, host):
    client(tag,'warm','list')
    pin = str(secrets.randbelow(9000)+1000)
    thread = threading.Thread(target=confirm,args=(host,pin),daemon=True)
    thread.start()
    client(tag,'pair','pair',pin=pin)
    thread.join(25)
    result = client(tag,'list','list')
    if b'OKWW-LAB' not in result or b'exit 0x0' not in result:
        raise RuntimeError('pairing not confirmed')


def prepare(mode,files=()):
    ctypes.windll.user32.SetProcessDPIAware()
    if guest.active_desktop()!='nogui,1920x1080':
        raise RuntimeError('wrong desktop')
    if guest.run('ps -A -o ARGS | grep -iE "^C:.*(Moonlight.exe|moon_wine.py|stream_probe.py)" || true').strip():
        raise RuntimeError('previous stream still running')
    tag='stage4_'+str(time.time_ns())
    print(tag,mode,flush=True)
    for f in ('moon_wine.py','stream_probe.py','shift_window.py',*files):
        guest.copy(f,(guest.ROOT/'tools'/f).read_bytes())
    guest.run('set -e; cd '+guest.C+'/Moonlight; test -e portable.dat; f="Moonlight Game Streaming Project/Moonlight.ini"; '
              'if test -f "$f"; then test ! -e "$f.'+tag+'"; mv "$f" "$f.'+tag+'"; fi')
    return tag


def collect(tag):
    path=guest.TOOLS+'/'+tag+'_probe.txt'
    raw=guest.run('if test -f '+path+'; then cat '+path+'; fi')
    write(tag,'_probe.txt',raw)
    print(raw.decode(errors='replace')[-1400:],flush=True)
    return raw


def run(mode):
    tag=prepare(mode)
    nonce=secrets.randbelow(254)+1
    with fixture(tag,nonce,mode) as guard, sunshine('quicksync',True,retain=tag,fixture_guard=guard,
                                                    fast_disconnect=mode=='fastdrop') as host:
        stop=threading.Event()
        def watch():
            deadline=time.monotonic()+123
            while not stop.wait(.015):
                if not guard() or time.monotonic()>deadline:
                    print('safety stop',flush=True)
                    if host.poll() is None:
                        host.terminate()
                    return
        thread=threading.Thread(target=watch,daemon=True)
        thread.start()
        try:
            pair(tag,host)
            if not guard() or keys_down():
                raise RuntimeError('focus or input changed')
            client(tag,'stream','stream','drop' if mode=='fastdrop' else mode,str(nonce),'1080',
                   'relative' if mode.startswith('relative') else 'absolute')
            if mode in ('drop','fastdrop'):
                deadline=time.monotonic()+(3.5 if mode=='fastdrop' else 2)
                while guard() and keys_down() and time.monotonic()<deadline:
                    time.sleep(.04)
                write(tag,'.disconnect',json.dumps(dict(held=keys_down())).encode())
        finally:
            stop.set()
            thread.join(1)
            collect(tag)
    from stream_check import replay
    print(replay(tag,mode))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['post','aligned','scan','relative','focus','drop','fastdrop'])
    run(parser.parse_args().mode)
