"""In-memory, local-only Chinese notice check. Does not return text or save frames."""
import contextlib
import io
from pathlib import Path
import queue
import struct
import subprocess
import threading


@contextlib.contextmanager
def reader():
    proc=subprocess.Popen(['powershell.exe','-NoProfile','-NonInteractive','-File',
                           str(Path(__file__).with_name('notice_ocr.ps1'))],
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          creationflags=subprocess.CREATE_NO_WINDOW)
    lines=queue.Queue()
    def drain():
        for line in proc.stdout:
            lines.put(line.strip())
        lines.put(None)
    thread=threading.Thread(target=drain,daemon=True)
    thread.start()
    try:
        if lines.get(timeout=10)!=b'ready':
            raise RuntimeError('notice OCR unavailable')
        def check(image):
            buf=io.BytesIO()
            image.save(buf,format='PNG',compress_level=1)
            data=buf.getvalue()
            proc.stdin.write(struct.pack('<I',len(data))+data)
            proc.stdin.flush()
            result=lines.get(timeout=8)
            if result==b'review':
                raise RuntimeError('review notice before proceeding')
            if not result or not result.startswith(b'checked '):
                raise RuntimeError('notice OCR failed')
            return int(result.split()[1])
        yield check
    finally:
        if proc.poll() is None:
            with contextlib.suppress(OSError):
                proc.stdin.write(bytes(4))
                proc.stdin.close()
            try:
                proc.wait(3)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(2)
        thread.join(1)
        proc.stdout.close()
