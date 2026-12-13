"""Echo nonce from Wine over a temporary ADB reverse."""
import socket, sys, pathlib, time
if sys.platform=='win32' and 'ok-ww' in sys.executable.lower():
    with socket.create_connection(('127.0.0.1',25938),5) as s:
        for i in range(51):s.sendall(s.recv(16))
else:
    import guest,os,statistics
    guest.active_desktop()
    with socket.socket() as server:
        server.bind(('127.0.0.1',25938));server.listen();server.settimeout(20)
        guest.adb('reverse','--no-rebind','tcp:25938','tcp:25938')
        try:
            guest.script(__file__)
            conn,_=server.accept()
            with conn:
                conn.settimeout(5)
                samples=[]
                for i in range(51):
                    data=os.urandom(16)
                    start=time.perf_counter();conn.sendall(data)
                    assert conn.recv(16)==data
                    samples.append((time.perf_counter()-start)*1000)
                print('50 RTT ms median/p95',statistics.median(samples[1:]),sorted(samples[1:])[47])
        finally:guest.adb('reverse','--remove','tcp:25938')
