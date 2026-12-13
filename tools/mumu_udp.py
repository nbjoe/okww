"""Probe MuMu's host alias without a LAN listener."""
import os,socket,sys,time,statistics,pathlib,threading
port=25940
if 'ok-ww' in sys.executable.lower():
    with pathlib.Path(__file__).with_suffix('.txt').open('w',buffering=1) as out:
        for mode in [socket.SOCK_STREAM,socket.SOCK_DGRAM]:
            try:
                with socket.socket(type=mode) as s:
                    s.settimeout(1.5);s.connect(('10.0.2.2',port))
                    vals=[]
                    for _ in range(100):
                        payload=os.urandom(1200)
                        t=time.perf_counter();s.sendall(payload)
                        assert s.recv(1200)==payload
                        vals.append((time.perf_counter()-t)*1000)
                    print(mode.name,len(vals),statistics.median(vals),sorted(vals)[94],file=out)
            except Exception as e:print(mode.name,repr(e),file=out)
else:
    import guest
    guest.active_desktop()
    def udp(s):
        try:
            for _ in range(100):
                data,src=s.recvfrom(1200);s.sendto(data,src)
        except OSError:pass
    with socket.socket(type=socket.SOCK_DGRAM) as d,socket.socket() as t:
        for s in [d,t]:s.bind(('127.0.0.1',port));s.settimeout(7)
        t.listen(1)
        th=threading.Thread(target=udp,args=(d,),daemon=True);th.start()
        guest.script(__file__)
        try:
            conn,_=t.accept()
            with conn:
                conn.settimeout(4)
                for _ in range(100):conn.sendall(conn.recv(1200))
        except OSError:pass
        th.join(7);time.sleep(.5)
        print(guest.run('cat '+guest.TOOLS+'/mumu_udp.txt').decode())
