"""Presentation launcher.

Serves the presentation on http://localhost:8765 and starts the LoftHouse
app (main.py) when the deck's countdown requests /launch.
A browser is not allowed to start programs, so this script does it instead.

Run from anywhere:  python presentation/launcher.py
Stop with Ctrl+C. It does not change any project files.
"""
import subprocess
import sys
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 8765
PRESENTATION_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PRESENTATION_DIR.parent
DECK_URL = f"http://localhost:{PORT}/claude%20presentations/lofthotel-presentation.html"

# Prefer the project's virtual environment, where customtkinter is installed
VENV_PYTHON = PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"
PYTHON = str(VENV_PYTHON) if VENV_PYTHON.exists() else sys.executable


class LauncherHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/launch":
            # separate process, so the server keeps running while the app is open
            subprocess.Popen([PYTHON, "main.py"], cwd=PROJECT_ROOT)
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
