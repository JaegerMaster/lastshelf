"""The icon next to the clock. LastShelf.exe has no window, so this is how you see that it is open, and how you close it.
A click opens the page in your browser; a right click shows the menu."""
import ctypes
import sys
import threading
from ctypes import wintypes as w

TEXT = {
    "en": ("Open The Last Shelf", "Quit", "The Last Shelf is open", "It keeps sharing your books. To close it, right-click this icon."),
    "es": ("Abrir The Last Shelf", "Cerrar", "The Last Shelf está abierto", "Sigue compartiendo tus libros. Para cerrarlo, clic derecho en este icono."),
    "pt": ("Abrir The Last Shelf", "Fechar", "The Last Shelf está aberto", "Continua compartilhando seus livros. Para fechar, clique com o botão direito neste ícone."),
}
WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
WM_DESTROY, WM_CLOSE, WM_QUERYENDSESSION, WM_ENDSESSION, WM_NULL = 0x02, 0x10, 0x11, 0x16, 0x00
WM_LBUTTONUP, WM_RBUTTONUP, WM_TRAY = 0x202, 0x205, 0x8001
OPEN, QUIT = 1, 2


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("proc", WNDPROC), ("cls", ctypes.c_int), ("wnd", ctypes.c_int), ("inst", w.HINSTANCE),
                ("icon", w.HICON), ("cursor", w.HANDLE), ("brush", w.HBRUSH), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]


class NOTIFYICONDATA(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("wnd", w.HWND), ("id", w.UINT), ("flags", w.UINT), ("message", w.UINT), ("icon", w.HICON),
                ("tip", w.WCHAR * 128), ("state", w.DWORD), ("mask", w.DWORD), ("info", w.WCHAR * 256), ("version", w.UINT),
                ("title", w.WCHAR * 64), ("info_flags", w.DWORD), ("guid", ctypes.c_byte * 16), ("balloon", w.HICON)]


def _api():
    u, s = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("shell32", use_last_error=True)
    p = ctypes.c_void_p
    for f, args, res in (
            (u.DefWindowProcW, (w.HWND, w.UINT, w.WPARAM, w.LPARAM), ctypes.c_ssize_t),
            (u.RegisterClassW, (p,), w.ATOM),
            (u.CreateWindowExW, (w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD) + (ctypes.c_int,) * 4 + (w.HWND, w.HMENU, w.HINSTANCE, p), w.HWND),
            (u.DestroyWindow, (w.HWND,), w.BOOL), (u.PostMessageW, (w.HWND, w.UINT, w.WPARAM, w.LPARAM), w.BOOL),
            (u.CreatePopupMenu, (), w.HMENU), (u.DestroyMenu, (w.HMENU,), w.BOOL),
            (u.AppendMenuW, (w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR), w.BOOL),
            (u.SetMenuDefaultItem, (w.HMENU, w.UINT, w.UINT), w.BOOL), (u.SetForegroundWindow, (w.HWND,), w.BOOL),
            (u.TrackPopupMenu, (w.HMENU, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, p), w.BOOL),
            (u.GetMessageW, (p, w.HWND, w.UINT, w.UINT), w.BOOL), (u.DispatchMessageW, (p,), ctypes.c_ssize_t),
            (u.LoadIconW, (w.HINSTANCE, p), w.HICON),
            (s.ExtractIconExW, (w.LPCWSTR, ctypes.c_int, p, p, w.UINT), w.UINT),
            (s.Shell_NotifyIconW, (w.DWORD, p), w.BOOL)):
        f.argtypes, f.restype = args, res
    return u, s


class Tray:
    """on_open and on_quit are called in this icon's own thread. closed: an Event that is set when the app has finished."""

    def __init__(self, on_open, on_quit, closed, notice=False):
        self.on_open, self.on_quit, self.closed, self.notice = on_open, on_quit, closed, notice
        self.wnd, self.ready = None, threading.Event()
        self.u, self.s = _api()
        lang = {0x0A: "es", 0x16: "pt"}.get(ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF, "en")
        self.text = TEXT[lang]
        threading.Thread(target=self._run, daemon=True).start()

    def close(self):
        if self.ready.wait(5) and self.wnd:
            self.u.PostMessageW(self.wnd, WM_CLOSE, 0, 0)

    def _icon(self, action, notice=False):
        d = self.data
        d.flags = 1 | 2 | 4 | (0x10 if notice else 0)  # message, icon, tip, notice
        d.title, d.info = (self.text[2], self.text[3]) if notice else ("", "")
        return self.s.Shell_NotifyIconW(action, ctypes.byref(d))

    def _menu(self):
        u, at = self.u, w.POINT()
        u.GetCursorPos(ctypes.byref(at))
        m = u.CreatePopupMenu()
        u.AppendMenuW(m, 0, OPEN, self.text[0])
        u.AppendMenuW(m, 0, QUIT, self.text[1])
        u.SetMenuDefaultItem(m, OPEN, 0)
        u.SetForegroundWindow(self.wnd)  # without this the menu stays open when you click elsewhere
        choice = u.TrackPopupMenu(m, 0x100 | 0x2 | 0x20, at.x, at.y, 0, self.wnd, None)
        u.PostMessageW(self.wnd, WM_NULL, 0, 0)
        u.DestroyMenu(m)
        if choice == OPEN:
            self.on_open()
        elif choice == QUIT:
            self.on_quit()

    def _proc(self, wnd, msg, wp, lp):
        if msg == WM_TRAY:
            if lp & 0xFFFF == WM_LBUTTONUP:
                self.on_open()
            elif lp & 0xFFFF == WM_RBUTTONUP:
                self._menu()
            return 0
        if msg == self.taskbar:  # Explorer restarted: the icon has to be put again
            self._icon(0)
            return 0
        if msg == WM_QUERYENDSESSION:
            return 1
        if msg == WM_ENDSESSION:
            if wp:  # Windows is shutting down: let the torrents save where they were
                self.on_quit()
                self.closed.wait(4)
            return 0
        if msg == WM_CLOSE:
            self.u.DestroyWindow(wnd)
            return 0
        if msg == WM_DESTROY:
            self._icon(2)
            self.u.PostQuitMessage(0)
            return 0
        return self.u.DefWindowProcW(wnd, msg, wp, lp)

    def _run(self):
        try:
            u = self.u
            self.taskbar = u.RegisterWindowMessageW("TaskbarCreated")
            self.proc = WNDPROC(self._proc)  # kept: Windows calls it as long as the window exists
            c = WNDCLASS(proc=self.proc, name="TheLastShelfTray")
            u.RegisterClassW(ctypes.byref(c))
            self.wnd = u.CreateWindowExW(0, "TheLastShelfTray", "The Last Shelf", 0, 0, 0, 0, 0, None, None, None, None)
            small = w.HICON()
            self.s.ExtractIconExW(sys.executable, 0, None, ctypes.byref(small), 1)
            self.data = NOTIFYICONDATA(size=ctypes.sizeof(NOTIFYICONDATA), wnd=self.wnd, id=1, message=WM_TRAY,
                                       icon=small.value or u.LoadIconW(None, 32512), tip="The Last Shelf")
            for _ in range(30):  # when Windows has just started, the taskbar may not be there yet
                if self._icon(0, self.notice) or self.closed.wait(2):
                    break
        finally:
            self.ready.set()
        msg = w.MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            u.DispatchMessageW(ctypes.byref(msg))
