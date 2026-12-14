"""Foreground-only temporary test card for a single local stream."""
import ctypes,time,tkinter as tk,sys,random
ctypes.windll.user32.SetProcessDPIAware()
app=tk.Tk()
app.title('OKWW-LAB')
app.attributes('-fullscreen',True)
app.attributes('-topmost',True)
w=app.winfo_screenwidth();h=app.winfo_screenheight()
panel=tk.Canvas(app,bg='#102335',highlightthickness=0)
panel.pack(fill='both',expand=True)
panel.create_rectangle(0,h*.6,w*.5,h,fill='#2464bd',outline='')
panel.create_rectangle(w*.5,h*.6,w,h,fill='#12ad65',outline='')
panel.create_text(w*.08,h*.15,anchor='w',text='OK-WW    /    MOONLIGHT     +     QUICK SYNC',font=('Arial',34,'bold'),fill='white')
text=panel.create_text(w*.08,h*.26,anchor='w',font=('Arial',25),fill='#80dfce')
bar=panel.create_rectangle(0,h*.4,100,h*.5,fill='white',outline='')
bits=[panel.create_rectangle(w*(.2+i*.05),h*.305,w*(.247+i*.05),h*.395,outline='') for i in range(12)]
ocr='ocr' in sys.argv
if ocr:
    cards=random.SystemRandom().sample(range(10000000,100000000),200)
    panel.create_rectangle(.344*w,.425*h,.656*w,.575*h,fill='white',outline='')
    number=panel.create_text(w*.5,h*.5,font=('Arial',-round(h*.076)),fill='black')
    markers=[panel.create_rectangle(w*(.344+i*.039),h*.578,w*(.344+i*.039+.037),h*.60,outline='') for i in range(8)]
    seq=-1
panel.create_text(w*.08,h*.82,anchor='w',text='ESC    /    Stop test',font=('Arial',24),fill='white')
app.bind('<Escape>',lambda e:app.destroy())
app.update();app.focus_force()
start=time.monotonic()
def draw():
    global seq
    sec=time.monotonic()-start
    if sec>=36 or (sec>1 and app.focus_displayof() is None):
        app.destroy();return
    panel.itemconfigure(text,text='Local video test      /      %02d seconds remaining'%int(36-sec))
    x=(sec%2)*.45*w
    tick=int(sec*60)
    gray=tick^(tick>>1)
    for i,rect in enumerate(bits):panel.itemconfigure(rect,fill='white' if gray&(1<<i) else 'black')
    panel.coords(bar,x,h*.4,x+.1*w,h*.5)
    if ocr and seq!=int(sec*5):
        seq=int(sec*5)
        panel.itemconfigure(number,text=str(cards[seq]))
        for i,rect in enumerate(markers):panel.itemconfigure(rect,fill='white' if seq&(1<<i) else 'black')
        print('code',seq,cards[seq],flush=True)
    app.after(16,draw)
if ocr:app.after(550,draw)
else:draw()
app.after(500,lambda:print('ready',flush=True) if app.focus_displayof() else app.destroy())
app.mainloop()
