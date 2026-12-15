"""Read-only use of the bundled OK-Script DeviceManager in a separate probe process."""
import time
from pathlib import Path
from contextlib import contextmanager


def window_config(title):
    if title!='OKWW-TEST - Moonlight':
        raise ValueError('expected the dedicated Moonlight test stream')
    return dict(exe='Moonlight.exe',hwnd_class='SDL_app',title=title,top_hwnd_class=[],
                start_exe=False,capture_method=['BitBlt_RenderFull'],interaction=['PostMessage'],
                check_hdr=False,check_auto_hdr=False,check_night_light=False)


@contextmanager
def capture(hwnd,guard):
    import win32gui as g
    from config import config
    from ok.device.DeviceManager import DeviceManager
    from ok.util.config import Config
    from ok.util.handler import ExitEvent
    from ok.util.GlobalConfig import GlobalConfig, register_basic_options

    guard()
    settings=window_config(g.GetWindowText(hwnd))
    profile=Path(__file__).parent/('viewer_'+str(time.time_ns()))
    profile.mkdir()
    old=Config.config_folder
    Config.config_folder=str(profile)
    stop=ExitEvent()
    manager=None
    try:
        # Use a private copy of only the options required by the capture manager.
        local={'windows':settings,'supported_resolution':config['supported_resolution'].copy()}
        globals_=GlobalConfig(config['global_configs'])
        register_basic_options(globals_,enable_blur=True)
        manager=DeviceManager(local,stop,globals_)
        manager.update_capture({'windows':dict(exe='Moonlight.exe',hwnd_class='SDL_app',
            title=settings['title'],selected_hwnd=hwnd,capture_method='BitBlt_RenderFull',
            interaction='PostMessage')})
        guard()
        selected=manager.get_preferred_device()
        if not selected or not selected.get('connected') or selected.get('real_hwnd')!=hwnd:
            raise RuntimeError('not connected to the expected viewer')
        if manager.hwnd_window.hwnd!=hwnd or manager.capture_method is None:
            raise RuntimeError('capture window changed')
        yield manager.capture_method
    finally:
        stop.set()
        try:
            if manager is not None:
                manager.close()
        finally:
            Config.config_folder=old
