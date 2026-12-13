"""Copy only the exact local release into the dev app, keep the source zip intact."""
from device import *
ZIP='ok-ww-win32-China-full-v3.8.28.zip'
SHA='657dbddd47f74ef44f349a4921bf25903c5b71849e01d0fb8961f5a0bffe7096'
def stage():
    connect()
    if b'OKWW-Test-01' not in run('cat home/xuser-1/.container'):raise RuntimeError('unexpected container')
    target=RF+'/home/xuser-1/.wine/drive_c/ok-ww'
    run(f'test ! -e {target} && test ! -e "$L/unpack/ok-ww"')
    command='umask 077; cat > '+LAB+'/'+ZIP
    adb('shell','-T','run-as com.winlator sh -c '+shlex.quote(command)+' < /sdcard/Download/'+ZIP,timeout=120)
    if run('sha256sum "$L/'+ZIP+'"').split()[0].decode()!=SHA:raise RuntimeError('unexpected digest')
    print('input sha256 OK', flush=True)
    print(run('set -e; umask 077; cd "$L"; mkdir -p unpack; bin/busybox unzip -q '+ZIP+' -d unpack; cd unpack; n=$(find ok-ww -type f | wc -l); echo "$n extracted"; test -f ok-ww/data/apps/ok-ww/python/python.exe; test -f ok-ww/data/apps/ok-ww/working/main.py; test "$n" = 6319; test ! -e '+target+'; mv ok-ww '+target,timeout=180).decode())
if __name__=='__main__':stage()
