"""One launch gate per running Studio service. Never close user windows."""
import sys, threading, time

MARKER = '[Frontier Studio 21]'
def focus_existing():
    if sys.platform != 'win32':
        return False
    import ctypes as C
    from ctypes import wintypes as W
    user = C.WinDLL('user32', use_last_error=True)
    callback = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    user.EnumWindows.argtypes = (callback,W.LPARAM)
    user.GetWindowTextW.argtypes = (W.HWND,W.LPWSTR,C.c_int)
    user.GetClassNameW.argtypes = (W.HWND,W.LPWSTR,C.c_int)
    for f in (user.IsWindowVisible,user.IsIconic,user.SetForegroundWindow):
        f.argtypes = (W.HWND,)
    user.ShowWindowAsync.argtypes = (W.HWND,C.c_int)
    user.FlashWindow.argtypes = (W.HWND,W.BOOL)
    found = []
    @callback
    def visit(hwnd,_):
        if user.IsWindowVisible(hwnd):
            buf=C.create_unicode_buffer(1024)
            user.GetClassNameW(hwnd,buf,len(buf))
            if buf.value.startswith(('Chrome_WidgetWin','MozillaWindowClass','ApplicationFrameWindow')):
                user.GetWindowTextW(hwnd,buf,len(buf))
                if buf.value.startswith(MARKER):
                    found.append(hwnd)
                    return False
        return True
    if not user.EnumWindows(visit,0) and not found:
        raise C.WinError(C.get_last_error())
    if not found:
        return False
    hwnd=found[0]
    if user.IsIconic(hwnd):
        user.ShowWindowAsync(hwnd,9)
    if not user.SetForegroundWindow(hwnd):
        user.FlashWindow(hwnd,True)
    return True

class WindowGate:
    def __init__(self,focus=focus_existing,clock=time.monotonic):
        self.lock=threading.Lock()
        self.focus=focus
        self.clock=clock
        self.until=0
        self.pending=None
        self.client=None

    def request(self,route,launch):
        with self.lock:
            if self.focus() or self.clock()<self.until:
                if route!='/':
                    self.pending=(route,self.clock()+90)
                return 'reused'
            self.pending=None
            self.client=None
            self.until=self.clock()+60
            try:
                launch(route)
            except BaseException:
                self.until=0
                raise
            return 'opened'

    def heartbeat(self,client,closing=False):
        with self.lock:
            if closing:
                if self.client==client:
                    self.client=None
                    self.until=0
                return None
            self.client=client
            self.until=self.clock()+12
            pending,self.pending=self.pending,None
            return pending[0] if pending and self.clock()<pending[1] else None
