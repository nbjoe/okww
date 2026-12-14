"""Drive a portable Moonlight CLI test through the existing Wine desktop."""
import time,secrets,sys,subprocess,threading,contextlib
import guest
from sun_probe import sunshine
def confirm(host,pin):
    import http.client,ssl,base64,json
    ctx=ssl.create_default_context(cafile=str(host.lab_cert))
    ctx.check_hostname=False
    ctx.verify_flags=ssl.VERIFY_X509_TRUSTED_FIRST
    headers={'Authorization':'Basic '+base64.b64encode(('lab:'+host.lab_password).encode()).decode(),
             'Content-Type':'application/json','Origin':'https://localhost:47990'}
    def api(path,data=None):
        with contextlib.closing(http.client.HTTPSConnection('127.0.0.1',47990,context=ctx,timeout=55)) as c:
            c.request('POST' if data else 'GET','/api/'+path,json.dumps(data) if data else None,headers)
            r=c.getresponse()
            if r.status!=200:raise RuntimeError(('local Sunshine',path,r.status))
            return json.loads(r.read())
    headers['X-CSRF-Token']=api('csrf-token')['csrf_token']
    for _ in range(40):
        items=api('pin')['pairings']
        if items:
            if len(items)!=1 or items[0]['address']!='127.0.0.1':raise RuntimeError('unexpected pairing request')
            print('pair result',api('pin',dict(pairing_id=items[0]['id'],pin=pin,name='OKWW-MuMu'))['status'],flush=True)
            return
        time.sleep(.4)
    print('no pending request',flush=True)
def client(mode,pin='-'):
    guest.active_desktop()
    path=guest.TOOLS+'/moon_status.txt'
    guest.run(': > '+path)
    guest.script('tools/moon_wine.py',mode,pin,*sys.argv[2:])
    for i in range(82):
        time.sleep(.8)
        s=guest.run('cat '+path).decode(errors='replace')
        if 'finished' in s:break
    if mode=='pair':s=s.replace(pin,'****')
    print(s,flush=True)
    return s
if __name__=='__main__':
    action=sys.argv[1]
    if action in ('version','gui','list'):client(action)
    elif action in ('pair','card'):
        with contextlib.ExitStack() as stack:
            guest.active_desktop()
            if '1080' in sys.argv:
                guest.copy('moon_capture.py',(guest.ROOT/'tools/moon_capture.py').read_bytes())
                if 'ocr' in sys.argv:guest.copy('moon_digits.py',(guest.ROOT/'tools/moon_digits.py').read_bytes())
                guest.run(': > '+guest.TOOLS+'/moon_capture.txt')
            if 'fresh' in sys.argv:
                guest.run('set -e; cd '+guest.C+'/Moonlight; test -e portable.dat; f="Moonlight Game Streaming Project/Moonlight.ini"; if test -f "$f"; then mv "$f" "$f.lab-'+str(time.time_ns())+'"; fi')
            host=stack.enter_context(sunshine('quicksync',True))
            if 'reverse' in sys.argv:
                for port in ('tcp:47989','tcp:47984'):
                    guest.adb('reverse','--no-rebind',port,port)
                    stack.callback(guest.adb,'reverse','--remove',port)
            if 'warm' in sys.argv:client('list')
            pin=str(secrets.randbelow(9000)+1000)
            approval=threading.Thread(target=confirm,args=(host,pin))
            approval.start()
            client('pair',pin)
            approval.join()
            result=client('list')
            if action=='card' and 'OKWW-LAB' in result and 'exit 0x0' in result:
                card=subprocess.Popen([sys.executable,'tools/sun_pattern.py',*sys.argv[2:]],stdout=subprocess.PIPE)
                tag=str(int(time.time()))
                evidence=guest.ROOT/'logs/evidence'
                try:
                    if card.stdout.readline().strip()!=b'ready':raise RuntimeError('test window unavailable')
                    def watch():
                        card.wait()
                        if host.poll() is None:host.terminate()
                    threading.Thread(target=watch,daemon=True).start()
                    result=client('stream')
                    (evidence/('moon_stream_'+tag+'.txt')).write_text(result,encoding='utf8')
                    if '1080' in sys.argv:
                        (evidence/('moon_capture_'+tag+'.txt')).write_bytes(guest.run('cat '+guest.TOOLS+'/moon_capture.txt'))
                finally:
                    if host.poll() is None:host.terminate()
                    if card.poll() is None:card.terminate()
                    card.wait()
                    if 'ocr' in sys.argv:
                        (evidence/('moon_codes_'+tag+'.txt')).write_bytes(card.stdout.read())
                        print('OCR evidence',tag,flush=True)
