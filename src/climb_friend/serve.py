"""Serve the built viewer plus an analysis output folder, and open the browser."""

import functools
import os
import webbrowser
from http.server import HTTPServer, SimpleHTTPRequestHandler


class _Handler(SimpleHTTPRequestHandler):
    dist_dir = ""
    data_dir = ""

    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.startswith("/data/"):
            rel = clean[len("/data/"):]
            return os.path.join(self.data_dir, rel)
        if clean in ("/", ""):
            clean = "/index.html"
        return os.path.join(self.dist_dir, clean.lstrip("/"))

    def log_message(self, *args):  # quiet
        pass


def make_server(dist_dir: str, data_dir: str, port: int = 8000) -> HTTPServer:
    handler = functools.partial(_Handler)
    _Handler.dist_dir = os.path.abspath(dist_dir)
    _Handler.data_dir = os.path.abspath(data_dir)
    return HTTPServer(("127.0.0.1", port), handler)


def serve(data_dir: str, dist_dir: str, port: int = 8000, open_browser: bool = True) -> None:
    if not os.path.isfile(os.path.join(dist_dir, "index.html")):
        raise FileNotFoundError(
            f"viewer not built at {dist_dir}. Run: pnpm --dir viewer build"
        )
    server = make_server(dist_dir, data_dir, port)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Serving {data_dir} at {url}  (Ctrl-C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
