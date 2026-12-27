"""A shop page that changed: saves the old locators, and repairs them on the new version."""

import threading
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from finder import find_locators
from repair import repair


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def serve(folder: Path):
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=folder))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def run_demo():
    with serve(Path(__file__).parent / "demo") as site:
        [saved] = find_locators(f"{site}/old.html")
        saved.url = f"{site}/new.html"
        return repair(saved)
