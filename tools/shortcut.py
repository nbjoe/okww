"""Fix only our generated Winlator shortcut. Keep the Wine ShellLink and original icon."""
from guest import check, C, run, put
import shlex,sys,hashlib
file=shlex.quote(C+'/users/xuser/Desktop/OK-WW (MuMu).desktop')
def prepare(undo=False):
    check()
    if run('ps -A | grep -E "winhandler|wineserver" || true').strip():
        raise RuntimeError('Exit Wine via Winlator first.')
    raw=run('cat '+file).replace(b'\r\n',b'\n')
    if b'Name=OK-WW (MuMu)\n' not in raw or b'Comment=OK-WW | MuMu x64\n' not in raw:
        raise RuntimeError('unrecognized launcher')
    old=next(x for x in raw.splitlines() if x.startswith(b'Exec='))
    head,sep,tail=old.partition(b' wine ')
    if not sep or b'OKWW.cmd' not in tail:
        raise ValueError(old)
    if not run('test -e "$L/desktop.stock" && echo yes || true').strip():
        put('desktop.stock',raw)
    if undo:
        new=run('cat "$L/desktop.stock"').replace(b'\r\n',b'\n')
    else:
        # Winlator splits the command at its last backslash, including any arguments.
        new=raw.replace(old,head+sep+rb'C:\\\\OKWW-Test\\\\OKWW.cmd')
    put('desktop.next',new)
    run('set -e; cp "$L/desktop.next" '+file)
    if run('sha256sum '+file).split()[0].decode()!=hashlib.sha256(new).hexdigest():
        raise IOError('shortcut copy did not verify')
    print(next(x for x in new.splitlines() if x.startswith(b'Exec=')).decode())
if __name__=='__main__':
    if sys.argv[1:] not in (['install'],['undo']):raise SystemExit('shortcut.py install | undo')
    prepare(sys.argv[1]=='undo')
