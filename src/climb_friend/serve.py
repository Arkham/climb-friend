"""Serve the built viewer plus an analysis output folder, and open the browser.

Supports HTTP Range requests (206) so the <video> is seekable — required for
scrubbing and windowed export. Python's stock SimpleHTTPRequestHandler does not
do ranges, which leaves the video reporting `seekable: [[0,0]]`.
"""

import functools
import mimetypes
import os
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import unquote

_CHUNK = 64 * 1024


class _Handler(BaseHTTPRequestHandler):
    dist_dir = ""
    data_dir = ""

    def _resolve(self, path: str) -> str | None:
        """Map a request path to a file on disk, or None if it escapes the root.

        Guards against `..` traversal (including URL-encoded `%2e%2e`) by
        resolving symlinks/`..` and asserting the result stays inside the base.
        """
        clean = unquote(path.split("?", 1)[0].split("#", 1)[0])
        if clean.startswith("/data/"):
            base, rel = self.data_dir, clean[len("/data/") :]
        else:
            base = self.dist_dir
            rel = "index.html" if clean in ("/", "") else clean.lstrip("/")
        base = os.path.realpath(base)
        full = os.path.realpath(os.path.join(base, rel))
        if full != base and not full.startswith(base + os.sep):
            return None
        return full

    def _parse_range(self, size: int) -> tuple[int, int] | None:
        rng = self.headers.get("Range")
        if not rng or not rng.startswith("bytes="):
            return None
        try:
            s, e = rng[len("bytes=") :].split("-", 1)
            start = int(s) if s.strip() else 0
            end = int(e) if e.strip() else size - 1
        except ValueError:
            return None
        if start > end or start >= size:
            return None
        return start, min(end, size - 1)

    def do_HEAD(self) -> None:
        self._serve(head=True)

    def do_GET(self) -> None:
        self._serve(head=False)

    def _serve(self, head: bool) -> None:
        fpath = self._resolve(self.path)
        if fpath is None or not os.path.isfile(fpath):
            self.send_error(404)
            return
        size = os.path.getsize(fpath)
        ctype = mimetypes.guess_type(fpath)[0] or "application/octet-stream"
        rng = self._parse_range(size)
        start, end = rng if rng else (0, size - 1)
        length = end - start + 1

        self.send_response(206 if rng else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if rng:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if head:
            return
        with open(fpath, "rb") as fh:
            fh.seek(start)
            remaining = length
            while remaining > 0:
                chunk = fh.read(min(_CHUNK, remaining))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    break
                remaining -= len(chunk)

    def log_message(self, *args):  # quiet
        pass


def make_server(dist_dir: str, data_dir: str, port: int = 8000) -> HTTPServer:
    handler = functools.partial(_Handler)
    _Handler.dist_dir = os.path.abspath(dist_dir)
    _Handler.data_dir = os.path.abspath(data_dir)
    return HTTPServer(("127.0.0.1", port), handler)


def serve(data_dir: str, dist_dir: str, port: int = 8000, open_browser: bool = True) -> None:
    if not os.path.isfile(os.path.join(dist_dir, "index.html")):
        raise FileNotFoundError(f"viewer not built at {dist_dir}. Run: pnpm --dir viewer build")
    server = make_server(dist_dir, data_dir, port)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Serving {data_dir} at {url}  (Ctrl-C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
