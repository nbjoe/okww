"""Run in the test Wine desktop; make a normal shortcut for the dedicated launcher."""
from pathlib import Path
import sys, traceback
HERE=Path(__file__).resolve().parent
sys.stdout=sys.stderr=(HERE/'desktop-check.txt').open('w',encoding='utf8',buffering=1)
try:
    import win32gui as gui, win32api, win32con, win32process, psutil
    from win32com.shell import shell, shellcon
    import pythoncom
    def show(h,_):
        if not gui.IsWindowVisible(h): return
        name=gui.GetWindowText(h)
        cls=gui.GetClassName(h)
        if name:
            p=psutil.Process(win32process.GetWindowThreadProcessId(h)[1])
            print(h,name,cls,gui.GetWindowRect(h),p.exe())
            if sys.argv[1:]==['close-ui'] and name.startswith('OK-WW') and cls.startswith('Qt') and Path(p.exe())==Path(sys.executable) and Path(sys.executable).name.lower()=='pythonw.exe':
                print('closing test UI')
                gui.PostMessage(h,win32con.WM_CLOSE,0,0)
    gui.EnumWindows(show,None)
    if sys.argv[1:]==['shortcut']:
        app=HERE/'OKWW.cmd'
        desk=Path(shell.SHGetFolderPath(0,shellcon.CSIDL_DESKTOPDIRECTORY,None,0))
        link=pythoncom.CoCreateInstance(shell.CLSID_ShellLink,None,pythoncom.CLSCTX_INPROC_SERVER,shell.IID_IShellLink)
        link.SetPath(r'C:\windows\system32\cmd.exe')
        link.SetArguments('/c '+str(app))
        link.SetWorkingDirectory(str(HERE))
        link.SetIconLocation(r'C:\ok-ww\data\apps\ok-ww\working\icons\icon.ico',0)
        link.SetDescription('OK-WW | MuMu x64')
        path=desk/'OK-WW (MuMu).lnk'
        link.QueryInterface(pythoncom.IID_IPersistFile).Save(str(path),0)
        print('created',path,path.stat().st_size)
except Exception:
    traceback.print_exc()
