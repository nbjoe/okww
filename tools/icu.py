"""Supply the ICU converter exports used by Qt 6.12 inside Wine, without touching the OK-WW tree."""
from device import *
import re
GCC=pathlib.Path('E:/Coding/mingw64/bin')
ICU=pathlib.Path('E:/Coding/Python/Anaconda/Library/bin')
FILES={'icuuc78.dll':'7bd3162f91908cdca121399b96be240f85d6c3a2526bac8e43778c6dd48a503a',
       'icudt78.dll':'90a3b4848ec5d2f2790b9d95b4c1caf372bf173a50cf66de068ffe3eaebb00c0'}
def objdump(path):
    return subprocess.check_output([GCC/'objdump.exe','-p',str(path)]).decode('utf8','replace')
def build():
    for name,sha in FILES.items():
        if hashlib.sha256((ICU/name).read_bytes()).hexdigest()!=sha:raise RuntimeError(name)
    import zipfile
    zpath=pathlib.Path.home()/'Documents'/'MuMu共享文件夹'/'Download'/'ok-ww-win32-China-full-v3.8.28.zip'
    qt=ROOT/'cache/Qt6Core.dll'
    with zipfile.ZipFile(zpath) as z:qt.write_bytes(z.read('ok-ww/data/apps/ok-ww/python/Lib/site-packages/PySide6/Qt6Core.dll'))
    needed=objdump(qt).split("DLL Name: icuuc.dll",1)[1].split('DLL Name:',1)[0]
    funcs=sorted(set(re.findall(r'\b(?:ucnv_|UCNV_)[a-zA-Z_0-9]+', needed)))
    actual=objdump(ICU/'icuuc78.dll')
    if len(funcs)!=20 or not all(f+'_78' in actual for f in funcs):raise ValueError(funcs)
    module=ROOT/'cache/icuuc.def'
    module.write_text('LIBRARY icuuc.dll\nEXPORTS\n'+''.join(f' {f}=icuuc78.{f}_78\n' for f in funcs))
    out=ROOT/'cache/icuuc.dll'
    subprocess.run([GCC/'gcc.exe','-nostdlib','-shared','-Wl,--entry,0','-o',out,module],check=True)
    exports=objdump(out)
    if not all('icuuc78.'+f+'_78' in exports for f in funcs):raise RuntimeError(exports[:200])
    return out
if __name__=='__main__':
    out=build()
    connect()
    run('mkdir -p "$L/icu"; test -d home/xuser-1/.wine/drive_c/windows/system32')
    for path in [*(ICU/x for x in FILES),out]:
        dest='home/xuser-1/.wine/drive_c/windows/system32/'+path.name
        src=LAB+'/icu/'+path.name
        check=run('if [ -e '+dest+' ]; then readlink '+dest+' || echo existing; fi').decode().strip()
        if check and check!=src:raise RuntimeError('unmanaged DLL: '+dest)
        put('icu/'+path.name,path.read_bytes())
        if not check:run('ln -s '+src+' '+dest)
        print(run('sha256sum '+dest).decode(),flush=True)
