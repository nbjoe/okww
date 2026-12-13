import win32gui as g,win32process as p
from pathlib import Path
with Path(__file__).with_suffix('.txt').open('w') as f:
    def show(h,_):
        if g.IsWindowVisible(h) and g.GetClassName(h)=='vncviewer':
            print(h,p.GetWindowThreadProcessId(h)[1],g.GetClassName(h),g.GetWindowText(h)[:65],g.GetClientRect(h),g.ClientToScreen(h,(0,0)),g.GetForegroundWindow()==h,file=f)
    g.EnumWindows(show,None)
