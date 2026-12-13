"""Self-contained, moving Qt target for Winlator local capture tests."""
import os,sys,json,time,traceback
from pathlib import Path
HERE=Path(__file__).resolve().parent
BITS=('11111','10001','10111','11001','11101')
TITLE='OKWW LOCAL DISPLAY TEST'
def pos(frame,w,h):
    return 90+(frame*7)%(w-220),h//2+(frame//23%5-2)*24
def main(w,h,tag):
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QPainter, QColor, QFont, QPen
    from PySide6.QtWidgets import QWidget, QApplication
    app=QApplication([])
    app.setQuitOnLastWindowClosed(True)
    clock=time.perf_counter
    hz=30 if tag.endswith('slow') else 60
    def save(val):
        events.write(json.dumps([clock(),*val])+'\n')
    events=(HERE/(tag+'.jsonl')).open('w',encoding='utf8',buffering=1)
    class Target(QWidget):
        def __init__(self):
            super().__init__(None,Qt.WindowType.WindowStaysOnTopHint|Qt.WindowType.FramelessWindowHint)
            self.setWindowTitle(TITLE+' '+tag)
            self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
            self.resize(w,h);self.move((1920-w)//2,(1080-h)//2)
            self.count=0;self.t0=clock();self.nkeys=0;self.nmouse=0
            self.updateTimer=QTimer(self);self.updateTimer.setTimerType(Qt.TimerType.PreciseTimer)
            self.updateTimer.timeout.connect(self.tick);self.updateTimer.start(4)
            QTimer.singleShot(660000 if tag.startswith('stability') else 180000,app.quit)
        def tick(self):
            if (clock()-self.t0)*hz>=self.count:self.update()
        def paintEvent(self,event):
            self.count+=1
            k=self.count
            p=QPainter(self)
            p.fillRect(self.rect(),QColor('#102330'))
            p.fillRect(0,0,w,6,QColor('#54e2b9'))
            p.setPen(QColor('#8ddbc6'));p.setFont(QFont('Arial',14,QFont.Weight.Bold))
            p.drawText(62,72,'OK-WW   /   LOCAL DISPLAY CHECK')
            p.setFont(QFont('Arial',32,QFont.Weight.Bold));p.setPen(QColor('white'))
            p.drawText(62,146,'Frame  %05d'%k)
            p.setFont(QFont('Arial',16));p.setPen(QColor('#98b5c8'))
            p.drawText(62,188,'%d x %d    /    %d Hz target    /    Qt raster'%(w,h,hz))
            for j in range(16):
                for r in [0,1]:
                    light=((k>>j)&1)^r
                    p.fillRect(64+j*23,220+r*23,20,20,QColor('white' if light else 'black'))
                    p.fillRect(w-443+j*23,h-127+r*23,20,20,QColor('white' if light else 'black'))
            p.fillRect(52,h//2-72,w-104,188,QColor('#19394d'))
            if tag.startswith('trialroi') or tag.endswith('roi'):
                # For a fair comparison, both read paths use the same markers bounding
                # the same 170-row search band within a single 320-row crop.
                for j in range(16):
                    for r in (0,1):
                        col=QColor('white' if ((k>>j)&1)^r else 'black')
                        p.fillRect(64+j*23,392+r*23,20,20,col)
                        p.fillRect(w-443+j*23,652+r*23,20,20,col)
            # The local button changes colour after each complete synthetic click.
            p.fillRect(w-190,386 if tag.endswith('roi') else 82,80,80,QColor('#07cdb2' if (self.nmouse//2)%2 else '#fbb444'))
            x,y=pos(k,w,h)
            for v,row in enumerate(BITS):
                for u,c in enumerate(row):
                    p.fillRect(x+u*8,y+v*8,8,8,QColor('white' if c=='1' else 'black'))
            p.setPen(QColor('#e4ecf3'));p.setFont(QFont('Arial',17))
            p.drawText(62,h-116,'Key events    %d             Mouse events    %d'%(self.nkeys,self.nmouse))
            p.setPen(QColor('#87adbf'));p.setFont(QFont('Arial',13))
            p.drawText(62,h-63,'Offline test     /     No network or game connected     /     Esc to stop')
            p.end()
            save(['paint',k])
        def keyPressEvent(self,e):
            if e.key()==Qt.Key.Key_Escape: self.close();return
            self.nkeys+=1;save(['down',int(e.key())])
        def keyReleaseEvent(self,e):
            self.nkeys+=1;save(['up',int(e.key())])
        def mousePressEvent(self,e):
            self.nmouse+=1;save(['press',round(e.position().x()),round(e.position().y())])
        def mouseReleaseEvent(self,e):
            self.nmouse+=1;save(['release',round(e.position().x()),round(e.position().y())])
    view=Target();view.show();view.raise_();view.activateWindow()
    save(['hwnd',int(view.winId()),os.getpid()])
    app.exec();save(['done',view.count])
if __name__=='__main__':
    sys.stdout=sys.stderr=(HERE/'pattern.log').open('w',encoding='utf8',buffering=1)
    try:main(int(sys.argv[1]),int(sys.argv[2]),sys.argv[3])
    except Exception:traceback.print_exc()
