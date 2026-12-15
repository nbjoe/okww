"""One ephemeral Sunshine instance. No launch commands or host input."""
import pathlib,subprocess,os,sys,time,json,tempfile,secrets,psutil,re
from contextlib import contextmanager, nullcontext
base=pathlib.Path(r'E:\app itself\Sunshine')
root=pathlib.Path(__file__).resolve().parents[1]
@contextmanager
def transient():
    temp=tempfile.TemporaryDirectory(dir=root/'cache')
    try:
        yield temp.name
    finally:
        for i in range(12):
            try:
                temp.cleanup()
                break
            except PermissionError as exc:
                if getattr(exc,'winerror',None)!=32 or i==11:raise
                time.sleep(.5)
@contextmanager
def sunshine(encoder,allow_test=False,*,retain=None,fixture_guard=None,fast_disconnect=False,mouse_only=False):
    if encoder not in ('nvenc','quicksync','software','auto'):raise ValueError(encoder)
    if any(p.info['name'] and p.info['name'].lower()=='sunshine.exe' for p in psutil.process_iter(['name'])):
        raise RuntimeError('existing Sunshine')
    if fixture_guard is not None and (not allow_test or not retain or not fixture_guard()):
        raise RuntimeError('active test window required for input')
    if mouse_only and fixture_guard is None:
        raise RuntimeError('mouse-only mode requires a guarded foreground')
    if retain:
        if not re.fullmatch('stage4_[0-9]+',retain):raise ValueError(retain)
        folder=root/'cache'/retain
        folder.mkdir()
    with (nullcontext(folder) if retain else transient()) as tmp:
        d=pathlib.Path(tmp)
        opts=dict(bind_address='127.0.0.1',address_family='ipv4',origin_web_ui_allowed='pc',port=47989,
                  sunshine_name='OKWW-TEST',ping_timeout=50000,min_log_level=2)
        if encoder!='auto':opts.update(encoder=encoder)
        for name in 'upnp keyboard mouse controller system_tray stream_audio install_steam_audio_drivers nvenc_opengl_vulkan_on_dxgi nvenc_latency_over_power nvenc_realtime_hags'.split():
            opts[name]='disabled'
        if fixture_guard is not None:
            opts.update(keyboard='disabled' if mouse_only else 'enabled',mouse='enabled')
            if fast_disconnect:
                opts['ping_timeout']=2000
        for key,file in dict(file_apps='apps.json',file_state='state.json',credentials_file='creds.json',
                             pkey='key.pem',cert='cert.pem',log_path='host.log').items():
            opts[key]=(d/file).as_posix()
        (d/'apps.json').write_text(json.dumps(dict(env={},apps=[dict(name='OKWW-LAB')] if allow_test else [])))
        (d/'creds.json').write_text(json.dumps(dict(username='lab',salt=secrets.token_hex(8),password=secrets.token_hex(32))))
        conf=d/'host.conf'
        conf.write_text(''.join(f'{k} = {v}\n' for k,v in opts.items()))
        password=secrets.token_hex(24)
        if allow_test:
            status=subprocess.run([str(base/'sunshine.exe'),str(conf),'--creds','lab',password],
               cwd=base,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
            if status.returncode:raise RuntimeError('temporary Web UI setup failed')
        with (d/'stdout.txt').open('wb') as out:
            p=subprocess.Popen([str(base/'sunshine.exe'),str(conf)],cwd=base,stdin=subprocess.PIPE,
                               stdout=out,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                for _ in range(120):
                    if p.poll()!=None:raise RuntimeError('Sunshine exited '+str(p.returncode))
                    time.sleep(.25)
                    listeners=[s.laddr for s in psutil.Process(p.pid).net_connections('tcp') if s.status=='LISTEN']
                    if any(s.ip!='127.0.0.1' for s in listeners):raise RuntimeError('unexpected listener')
                    if 47989 in [s.port for s in listeners]:break
                else:raise TimeoutError('no loopback HTTP listener')
                print('loopback TCP',sorted(x.port for x in listeners),flush=True)
                p.lab_password=password
                p.lab_cert=d/'cert.pem'
                yield p
            finally:
                if p.poll()==None:p.terminate()
                p.wait(timeout=8);p.stdin.close()
                lines=(d/'stdout.txt').read_text(encoding='utf8',errors='replace').splitlines()
                print('state saved',(d/'state.json').exists())
                safe=[line for line in lines if re.search(r'(encoder|nvenc|h264|quicksync|capture|display device|Fatal:|Error:|unrecognized config|Warning:.*config)',line,re.I) and not re.search(r'(pair|password|credential|token|pin\b|key\.pem|certificate|uniqueid)',line,re.I)]
                log=root/'logs/evidence'/('sun_'+encoder+'_'+(retain or str(int(time.time())))+'.txt')
                safe.extend(line for line in lines if 'CLIENT CONNECTED' in line or 'Streaming bitrate is' in line)
                log.write_text('\n'.join(safe)+'\n',encoding='utf8')
                print(log.name)
                for line in safe[-10:]:print(line[:170])
if __name__=='__main__':
    with sunshine(sys.argv[1]):time.sleep(1)
