"""Local foreground input receiver. No global hooks or background keyboard logging."""
import ctypes
import json
import sys
import time
import tkinter as tk

import win32api as a
import win32gui as g


def main(nonce):
    ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    root.title('OKWW-LAB local input')
    root.protocol('WM_DELETE_WINDOW',root.quit)
    root.attributes('-fullscreen', True)
    root.attributes('-topmost', True)
    w, h = root.winfo_screenwidth(), root.winfo_screenheight()
    canvas = tk.Canvas(root, bg='#132634', highlightthickness=0)
    canvas.pack(fill='both', expand=True)
    canvas.create_text(w*.1, h*.16, anchor='w', text='OK-WW   /   Moonlight     ·     Local input test',
                       fill='white', font=('Arial', 34, 'bold'))
    canvas.create_text(w*.1, h*.27, anchor='w', text='Esc to stop', fill='#77e7cb', font=('Arial', 24))
    label = canvas.create_text(w*.1, h*.62, anchor='w', fill='white', font=('Arial', 28))
    bits = [[canvas.create_rectangle(w*(.1+i*.05), h*y, w*(.145+i*.05), h*(y+.06),
                                     outline='') for i in range(16)] for y in (.38, .46)]
    for x in (.25, .75):
        canvas.create_oval(w*x-60, h*.75-60, w*x+60, h*.75+60, outline='#79dacc', width=5)
    begin = time.perf_counter()
    count = 0
    held = set()
    expected = {87:'w',65:'a',83:'s',68:'d',16:'shift',32:'space',66:'b',71:'g'}

    def emit(kind, **data):
        print(json.dumps(dict(t=round(time.perf_counter()-begin, 4), kind=kind, **data)), flush=True)

    def paint():
        for j, row in enumerate(bits):
            for i, item in enumerate(row):
                white = bool(((nonce << 8) | count) & (1 << i)) != bool(j)
                canvas.itemconfigure(item, fill='white' if white else 'black')
        canvas.itemconfigure(label, text='Events  %d     /     Held  %s' % (count, ', '.join(sorted(held)) or '–'))

    def event(key, down):
        nonlocal count
        repeat = down and key in held
        if down:
            held.add(key)
        else:
            held.discard(key)
        if not repeat:
            count += 1
        emit('event', key=key, down=down, repeat=repeat, count=count,
             pos=a.GetCursorPos(), held=sorted(held))
        paint()

    def keyboard(e,down):
        if e.keycode in expected:
            event(expected[e.keycode],down)
        else:
            emit('unexpected',vk=e.keycode,down=down)
    root.bind('<KeyPress>', lambda e: keyboard(e,True))
    root.bind('<KeyRelease>', lambda e: keyboard(e,False))
    for i, key in [(1,'left'), (3,'right')]:
        root.bind('<ButtonPress-%d>' % i, lambda e, k=key: event(k, True))
        root.bind('<ButtonRelease-%d>' % i, lambda e, k=key: event(k, False))
    markers=[canvas.create_rectangle(w*(x-.02),h*.73,w*(x+.02),h*.77,fill='black',outline='')
             for x in (.45,.55)]
    def motion(e):
        emit('move',pos=[e.x_root,e.y_root])
        for item,x in zip(markers,(w*.25,w*.75)):
            hit=abs(e.x_root-x)<=6 and abs(e.y_root-h*.75)<=6
            canvas.itemconfigure(item,fill='white' if hit else 'black')
    root.bind('<Motion>',motion)
    root.bind('<Escape>', lambda e: root.quit())
    paint()
    root.update()
    root.focus_force()
    root.update()
    hwnd = g.GetAncestor(root.winfo_id(), 2)
    # Avoid WM_IME_* composition in our own receiver. Never change the user's IME globally.
    ctypes.windll.imm32.ImmAssociateContextEx(hwnd,None,1)
    ctypes.windll.imm32.ImmAssociateContext(root.winfo_id(),None)

    def check():
        if time.perf_counter()-begin > 130 or g.GetForegroundWindow()!=hwnd:
            emit('stop', held=sorted(held))
            root.quit()
            return
        root.after(20, check)

    root.after(350, check)
    root.after(400, lambda: emit('ready', hwnd=hwnd, width=w, height=h, nonce=nonce))
    root.mainloop()
    emit('end', count=count, held=sorted(held))
    root.destroy()


if __name__ == '__main__':
    main(int(sys.argv[1]))
