"""Launch local RFB fixture and TigerVNC in the checked development container."""
import guest as g, subprocess,sys,time,shlex,hashlib,pathlib
w,seconds=map(int,sys.argv[1:3])
assert w in (1280,1920) and 20<=seconds<=900
print(g.active_desktop(),flush=True)
ocr='ocr' in sys.argv
extra=[]
if ocr:
    mode,count,seed=sys.argv[-3:]
    if w!=1920 or mode not in ('roi','full','digits','matrix') or not 1<=int(count)<=1000 or not 0<int(seed)<2**31:raise ValueError('OCR arguments')
    extra=[count,seed]
    if mode in ('digits','matrix'):extra.append(mode)
    g.copy('remote_ocr.py',(g.ROOT/'tools/remote_ocr.py').read_bytes())
if 'install' in sys.argv:
    data=(g.ROOT/'cache/TigerVNC.exe').read_bytes()
    if hashlib.sha256(data).hexdigest()!='58396d99556026da6b906c9ed51ad6cb5c840cc3fb65e53653c52ca5a80bfad9':raise ValueError()
    g.copy('TigerVNC.exe',data)
port='tcp:25939'
tag='rfb'+str(w)+'_'+str(int(time.time()))
if ocr:tag='ocr_'+mode+'_'+str(int(time.time()))
print(tag,flush=True)
with (g.ROOT/'logs/evidence'/(tag+'.log')).open('x') as output:
    exe='VncKeyFixture.exe' if len(extra)==3 else ('VncOcrFixture.exe' if ocr else 'VncFixture.exe')
    proc=subprocess.Popen([str(pathlib.Path(r'E:\app itself\RemoteViewing')/exe),str(w),str(seconds),*extra],stdout=output,stderr=subprocess.STDOUT)
    try:
        time.sleep(.5)
        if proc.poll()!=None:raise RuntimeError('fixture exited')
        direct='direct' in sys.argv
        host='10.0.2.2' if direct else '127.0.0.1'
        if not direct:g.adb('reverse','--no-rebind',port,port)
        try:
            print(g.start(shlex.join([r'C:\OKWW-Test\TigerVNC.exe','-SecurityTypes=None','-AutoSelect=0','-PreferredEncoding=Hextile','-AcceptClipboard=0','-SendClipboard=0','-FullScreen=1',host+'::25939'])),flush=True)
            if 'probe' in sys.argv or ocr:
                time.sleep(5)
                print(g.script('tools/rfb_probe.py',tag,str(w),str(seconds-15),*([mode,count] if ocr else [])),flush=True)
            proc.wait(timeout=seconds+55)
        finally:
            if not direct:g.adb('reverse','--remove',port)
            if 'probe' in sys.argv or ocr:
                time.sleep(.5)
                (g.ROOT/'logs/evidence'/(tag+'.txt')).write_bytes(g.run('cat '+g.TOOLS+'/'+tag+'.txt'))
    finally:
        if proc.poll()==None:proc.kill()
if ocr:
    from remote_check import check
    check(int(count),[tag])
