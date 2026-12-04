"""Presentation launcher.

Serves the presentation on http://localhost:8765 and starts the LoftHouse
app (main.py) when the deck's countdown requests /launch.
A browser is not allowed to start programs, so this script does it instead.

Run from anywhere:  python presentation/launcher.py
Stop with Ctrl+C. It does not change any project files.
"""
import ctypes
import subprocess
import sys
import threading
import time
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 8765
PRESENTATION_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PRESENTATION_DIR.parent
DECK_URL = f"http://localhost:{PORT}/presentations/lofthotel-presentation.html"

# Prefer the project's virtual environment, where customtkinter is installed
VENV_PYTHON = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"
PYTHON = str(VENV_PYTHON) if VENV_PYTHON.exists() else sys.executable
APP_TITLE = "Mini Hotel Reservation System"  # root.title() in main.py


def bring_to_front():
    """Windows doesn't let a background program take focus, so the new app
    window may only flash in the taskbar. Making it "always on top" for a
    moment is allowed and puts it in front of the browser."""
    if sys.platform != "win32":
        return
    user32 = ctypes.windll.user32
    user32.FindWindowW.restype = ctypes.c_void_p
    keep_size_and_position = 0x0001 | 0x0002  # SWP_NOSIZE | SWP_NOMOVE
    for _ in range(50):  # wait up to 10 seconds for the window to appear
        hwnd = user32.FindWindowW(None, APP_TITLE)
        if hwnd:
            hwnd = ctypes.c_void_p(hwnd)
            user32.SetWindowPos(hwnd, ctypes.c_void_p(-1), 0, 0, 0, 0, keep_size_and_position)  # topmost
            user32.SetWindowPos(hwnd, ctypes.c_void_p(-2), 0, 0, 0, 0, keep_size_and_position)  # normal again
            user32.SetForegroundWindow(hwnd)
            return
        time.sleep(0.2)


class LauncherHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/launch":
            # separate process, so the server keeps running while the app is open
            subprocess.Popen([PYTHON, "main.py"], cwd=PROJECT_ROOT)
            threading.Thread(target=bring_to_front, daemon=True).start()
            self.send_response(204)
            self.end_headers()
        else:
            super().do_GET()  # serve presentation files


def main():
    # only files inside presentation/ are served
    handler = partial(LauncherHandler, directory=str(PRESENTATION_DIR))
    server = ThreadingHTTPServer(("localhost", PORT), handler)
    print(f"Presentation: {DECK_URL}\nPress Ctrl+C to stop.")
    webbrowser.open(DECK_URL)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
