"""Run separate diagnostics under the ZIP's Python. Run while OKWW-Test-01 is open."""
from device import *
import time, datetime
WD=r'C:\ok-ww\data\apps\ok-ww'
PREP=r'''cd "$WINEPREFIX/drive_c/ok-ww/data/apps/ok-ww/working" || exit 2
export PYAPPIFY_APP_PROFILE=China PYAPPIFY_APP_JSON_PATH='C:\ok-ww\data\apps\ok-ww\app.json' PYAPPIFY_UPGRADEABLE=0 PYTHONIOENCODING=utf-8 PYTHONUNBUFFERED=1 PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export OPENVINO_TELEMETRY_DISABLED=1
'''
def test(name, cmd, seconds=25):
    script='. "$L/wine-env.sh"; '+PREP+cmd
    r=run('timeout -k 3 '+str(seconds)+' sh -c '+shlex.quote('L='+LAB+'; '+script)+' 2>&1; echo probe_rc=$?',timeout=seconds+15)
    s=r.decode('utf8','replace').replace('\r','')
    print(f'\n--- {name} ---\n'+s,flush=True)
    return s
def python(code):
    return 'wine ../python/python.exe -X faulthandler -u -c '+shlex.quote(code)
CASES={
'python':r'''import sys, struct, os; print(sys.version,struct.calcsize("P")*8,sys.executable,os.getcwd(),sys.path)''',
'numpy':'import numpy as n; print(n.__version__,(n.eye(3)@n.arange(3)).tolist())',
'cv2':'''import cv2,numpy as n; print(cv2.__version__); a=n.zeros((720,1280,3),n.uint8); print(cv2.cvtColor(a,cv2.COLOR_BGR2GRAY).shape)''',
'win32':'''import win32gui as w; print("desktop",w.GetDesktopWindow()); w.EnumWindows(lambda h,x: print(h,w.GetClassName(h),w.GetWindowText(h)[:60]) if w.IsWindowVisible(h) else None, None)''',
'pynput':'import pynput; print(pynput.__file__)',
'qt':'from PySide6 import QtCore,QtGui,QtWidgets; print(QtCore.qVersion())',
'openvino':'import openvino as ov; print(ov.__version__); print(ov.Core().available_devices)',
'onnxocr':'from onnxocr.onnx_paddleocr import ONNXPaddleOcr; print(ONNXPaddleOcr)',
'ok':'from ok import OK; print(OK)',
'config':'from config import config; print(config["ocr"])',
'qtwin':'''from PySide6.QtWidgets import QApplication,QLabel
from PySide6.QtCore import QTimer
a=QApplication([]);w=QLabel("OKWW-Test-01     /     PySide6 Qt    /    中文测试")
w.setWindowTitle("Offline UI test")
w.resize(600,130);w.setStyleSheet("background:#1c3c49;color:white;font-size:23px;padding:24px;")
w.show(); print("HWND",w.winId());QTimer.singleShot(12000,a.quit);print("Qt exit",a.exec())''',
}
if __name__=='__main__':
    connect()
    cases=sys.argv[1:] or [x for x in CASES if x!='qtwin']
    for name in cases:
        test(name,python(CASES[name]))
