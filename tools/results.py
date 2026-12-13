"""Collect only the named synthetic test outputs from OKWW-Test-01."""
from guest import *
from pathlib import Path
def collect(names):
    check()
    out=ROOT/'logs'/'evidence'
    for name in names:
        if not re.fullmatch(r'(?:bench|ocr-|pattern|loop|selftest|desktop-check|stability|trial|screen|summary|offline|compat|gdi|test|input|qt|control)[a-zA-Z0-9._-]+\.(?:png|log|txt|jsonl|json|csv)',name):raise ValueError(name)
        data=adb('exec-out','run-as','com.winlator','cat',RF+'/'+TOOLS+'/'+name)
        if name.endswith('.png'):
            if not data.startswith(b'\x89PNG'):raise RuntimeError(data[:100])
        elif name.endswith('.json'):json.loads(data)
        elif not data or b'No such file or directory' in data[:120]:raise ValueError(data[:150])
        (out/name).write_bytes(data)
        print(name,len(data))
if __name__=='__main__':collect(sys.argv[1:])
