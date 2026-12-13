"""Local Wine entry. Keep the upstream main.py, config.py and package files untouched."""
import ctypes, os, runpy, sys, traceback
from pathlib import Path
from datetime import datetime
def main():
    root=Path(sys.executable).parents[1]/'working'
    if not (root/'main.py').is_file() or not (root/'config.py').is_file():
        raise RuntimeError('Use the bundled Python in the OK-WW full archive.')
    marker=Path(__file__).resolve().with_name('compat.log')
    if marker.exists() and marker.stat().st_size>2_000_000:
        marker.replace(marker.with_suffix('.previous.log'))
    with marker.open('a',encoding='utf-8',buffering=1) as log:
        sys.stdout=sys.stderr=log
        print(datetime.now().isoformat(), 'Launching from',root)
        try:
            os.chdir(root)
            sys.dont_write_bytecode=True
            script=root/'main.py'
            sys.argv=[str(script)]
            sys.path[0]=str(root)
            # Only suppress the optional WTS panel when its Windows API is absent.
            from config import config
            if config.get('child_session') and not hasattr(ctypes.windll.wtsapi32,'WTSIsChildSessionsEnabled'):
                config.pop('child_session')
                print('Wine does not offer WTSIsChildSessionsEnabled. Child Session omitted for this run.')
            runpy.run_path(str(script),run_name='__main__')
        except Exception:
            traceback.print_exc()
            raise
        finally:
            print(datetime.now().isoformat(),'End of main.py')
            sys.stdout=sys.__stdout__
            sys.stderr=sys.__stderr__
if __name__=='__main__':main()
