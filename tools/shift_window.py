"""Exercise Shift inside a private foreground Wine window only, without any viewer."""
import ctypes as ct
import sys
import time
from pathlib import Path
import win32api as a
import win32gui as g
import win32con as c


def scan(down):
    # Win64 INPUT union is 32 bytes and starts at offset 8.
    class Key(ct.Structure):
        _fields_=[('kind',ct.c_uint),('align',ct.c_uint),('vk',ct.c_ushort),('scan',ct.c_ushort),
                  ('flags',ct.c_uint),('time',ct.c_uint),('extra',ct.c_void_p),('pad',ct.c_uint64)]
    if ct.sizeof(Key)!=40:
        raise RuntimeError('Win64 only')
    item=Key(1,0,0,42,8 if down else 10)
    if ct.windll.user32.SendInput(1,ct.byref(item),40)!=1:
        raise RuntimeError('Shift input unavailable')


def test():
    expected=[]
    def proc(h,msg,w,l):
        if msg in (c.WM_KEYDOWN,c.WM_KEYUP):
            expected.append([msg,w,hex(l&0xffffffff)])
        return g.DefWindowProc(h,msg,w,l)
    wc=g.WNDCLASS()
    wc.lpszClassName='LocalShiftFixture'
    wc.lpfnWndProc=proc
    atom=g.RegisterClass(wc)
    h=g.CreateWindowEx(c.WS_EX_TOPMOST,atom,'OKWW private Shift test',c.WS_POPUP,
                       100,100,200,100,0,0,0,None)
    try:
        g.ShowWindow(h,5)
        g.SetForegroundWindow(h)
        def sample():
            for _ in range(10):
                g.PumpWaitingMessages()
                time.sleep(.01)
            print([a.GetAsyncKeyState(i) for i in (16,160,161)],a.GetKeyState(16),expected)
            expected.clear()
        sample()
        for fn in (lambda d:a.keybd_event(16,42,0 if d else 2,0),
                   lambda d:a.keybd_event(160,42,0 if d else 2,0),scan):
            if g.GetForegroundWindow()!=h:
                raise RuntimeError('lost foreground')
            try:
                fn(True)
                sample()
            finally:
                fn(False)
            sample()
    finally:
        g.DestroyWindow(h)


if __name__=='__main__':
    sys.stdout=sys.stderr=(Path(__file__).parent/(sys.argv[1]+'.txt')).open('x',buffering=1)
    test()
    print('done')
