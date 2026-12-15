"""Wine-side Moonlight process watchdog. Never store pairing data."""
import pathlib,subprocess,sys,os,time,threading,re
import win32gui as g,win32process as p,win32con as c
here=pathlib.Path(__file__).parent
folder=pathlib.Path(r'C:\Moonlight')
host='127.0.0.1' if 'reverse' in sys.argv else '10.0.2.2'
action=sys.argv[1]
session=next((s for s in sys.argv[3:] if re.fullmatch(r'stage4_\d+_[a-z]+',s)),None)
sys.stdout=sys.stderr=(here/((session or 'moon_status')+'.txt')).open('x' if session else 'w',encoding='utf8',buffering=1)
def execute(args,seconds):
    env=dict(os.environ,QT_QUICK_BACKEND='software',QT_OPENGL='software',SDL_AUDIODRIVER='dummy',SDL_AUDIO_DRIVER='dummy',SDL_RENDER_DRIVER='software')
    proc=subprocess.Popen([str(folder/'Moonlight.exe'),*args],cwd=folder,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    data=bytearray()
    def drain():
        for line in proc.stdout:
            if len(data)<500000:data.extend(line)
            if any(k in line.lower() for k in [b'ssl',b'tls',b'failed to',b'network error',b'pairing failed',b'authentication',b'handshake failed']) and b'?' not in line and b'pin' not in line.lower():
                print('notice',re.sub(r'[0-9a-fA-F]{4,}','...',line[:180].decode(errors='replace').strip()))
            for label in (b'getservercert',b'clientchallenge',b'serverchallengeresp',b'clientpairingsecret',b'pairchallenge',b'Failed to',b'SSL errors',b'RTSP handshake'):
                if label in line:print('phase',label.decode())
    reader=threading.Thread(target=drain,daemon=True)
    reader.start()
    print('start',action,proc.pid)
    if action=='stream' and session:
        probe=subprocess.Popen([sys.executable,str(here/'stream_probe.py'),str(proc.pid),*sys.argv[3:]],cwd=here)
    elif action=='stream' and '1080' in sys.argv:
        probe=subprocess.Popen([sys.executable,str(here/'moon_capture.py'),str(proc.pid),*sys.argv[3:]],cwd=here)
    def windows():
        found=[]
        def collect(h,_):
            if g.IsWindowVisible(h) and p.GetWindowThreadProcessId(h)[1]==proc.pid:
                found.append((h,g.GetClassName(h),g.GetClientRect(h)))
        g.EnumWindows(collect,None)
        return found
    end=time.monotonic()+seconds;old=[]
    frames=valid=changes=0;last=None
    while proc.poll() is None and time.monotonic()<end:
        current=windows()
        if current!=old:print('windows',current);old=current
        if action=='stream' and session:
            if probe.poll() is not None:
                print('probe exited',probe.returncode)
                break
            time.sleep(.05)
            continue
        if action=='stream' and current:
            h=g.GetForegroundWindow()
            if any(t[0]==h and t[2][2]>=900 for t in current):
                dc=g.GetDC(h)
                try:
                    import ctypes
                    _,_,w,height=g.GetClientRect(h)
                    color=ctypes.windll.gdi32.GetPixel
                    a=color(dc,w//4,height*7//10);b=color(dc,w*3//4,height*7//10)
                    frames+=1
                    if (a>>16)>140 and (a&255)<100 and ((b>>8)&255)>125 and (b&255)<100:
                        valid+=1
                        mark=tuple(i for i in range(10,90,2) if (color(dc,w*i//100,height*46//100)&255)>180)
                        if mark and mark!=last:changes+=1;last=mark
                finally:g.ReleaseDC(h,dc)
                time.sleep(.025)
                continue
        time.sleep(.4)
    if action=='stream':print('GDI samples, matched colors, motion changes',frames,valid,changes)
    if proc.poll() is None:
        print('watchdog')
        for h,_,_ in windows():g.PostMessage(h,c.WM_CLOSE,0,0)
        try:proc.wait(3)
        except subprocess.TimeoutExpired:proc.kill()
    proc.wait(timeout=4);reader.join(2)
    print('output bytes',len(data))
    if action in ('list','version'):print('output',data[:300].decode(errors='replace'))
    for line in data.decode(errors='replace').splitlines():
        if any(x in line for x in ['STUN failed','Failed to resolve','Failed to connect','decoder','renderer','Failed to initialize']):
            print('diagnostic',re.sub('[0-9]{4,}','...',line[:160]))
    print('exit',hex(proc.returncode&0xffffffff))
try:
    if action=='version':execute(['--version'],8)
    elif action=='list':execute(['list',host],33)
    elif action=='pair':
        assert re.fullmatch('[0-9]{4}',sys.argv[2])
        execute(['pair',host,'--pin',sys.argv[2]],38 if session else 28)
    elif action=='gui':execute([],15)
    elif action=='stream':
        high='1080' in sys.argv
        extra=['--absolute-mouse'] if session and 'absolute' in sys.argv else []
        timeout=39 if session else 30
        if session and sys.argv[4]=='observe':
            timeout=min(21610,max(1,int(sys.argv[-1])-time.time()+9))
        execute(['stream',host,'OKWW-LAB','--1080' if high else '--720','--fps','60','--bitrate','15000' if high else '8000','--video-codec','H.264','--video-decoder','software','--display-mode','borderless',*extra],timeout)
except Exception as e:print('error',type(e).__name__)
print('finished')
