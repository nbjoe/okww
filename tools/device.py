"""Only the user's MuMu instance 1, com.winlator, regular app uid."""
import subprocess, shlex, sys, pathlib, base64, hashlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
ADB=r"D:\Arknights\MuMuPlayer\nx_main\adb.exe"
TARGET='127.0.0.1:16416'
APP='com.winlator'
BASE='/data/data/com.winlator/files'
RF=BASE+'/rootfs'
LAB=BASE+'/okww'
def adb(*args,data=None,timeout=90):
    r=subprocess.run([ADB,'-s',TARGET,*args],input=data,capture_output=True,timeout=timeout)
    if r.returncode!=0:
        sys.stderr.buffer.write(r.stderr)
        raise RuntimeError((r.returncode,r.stdout[-600:]))
    if r.stderr: sys.stderr.buffer.write(r.stderr)
    return r.stdout
def connect():
    subprocess.run([ADB,'connect',TARGET],capture_output=True,timeout=15,check=True)
    val=adb('shell','getprop ro.product.cpu.abi; dumpsys package com.winlator | grep versionName; run-as com.winlator id')
    if b'x86_64' not in val or b'versionName=11.3' not in val or b'uid=0(' in val or b'runas_app' not in val:
        raise RuntimeError(val)
def run(cmd,data=None,timeout=90):
    script='R='+RF+'; L='+LAB+'; cd "$R" || exit 1; '+cmd
    return adb('shell','-T','run-as '+APP+' sh -c '+shlex.quote(script),data=data,timeout=timeout)
def put(name,data):
    if not name or '..' in name or name.startswith('/'): raise ValueError(name)
    path=shlex.quote(LAB+'/'+name)
    # Windows ADB may interpret binary ^Z on stdin as EOF.
    result=run('umask 077; mkdir -p "$L"; base64 -d > '+path+' && sha256sum '+path,data=base64.b64encode(data))
    if result.split()[0].decode()!=hashlib.sha256(data).hexdigest(): raise IOError('bad transfer: '+name)
def capture(name):
    path=ROOT/'logs'/'evidence'/(name+'.png')
    if path.exists(): raise FileExistsError(path)
    path.write_bytes(adb('exec-out','screencap','-p'))
    return path
if __name__=='__main__':
    connect()
    if sys.argv[1]=='run':
        sys.stdout.buffer.write(run(sys.argv[2]))
    elif sys.argv[1]=='capture':
        print(capture(sys.argv[2]))
    elif sys.argv[1]=='put':
        put(sys.argv[3],pathlib.Path(sys.argv[2]).read_bytes())
    elif sys.argv[1]=='libs':
        p=ROOT/'cache'/(sys.argv[2]+'.tar')
        put(p.name,p.read_bytes())
        print(run('set -e; cd "$L"; umask 077; tar xf '+shlex.quote(p.name)+'; ls -l lib/ld-linux*; lib/ld-linux-x86-64.so.2 --library-path "$L/lib" bin/patchelf --version').decode())
