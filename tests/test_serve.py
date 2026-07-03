import threading
import urllib.request
from http.server import HTTPServer

from climb_friend.serve import make_server


def _serve(server: HTTPServer):
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    return t


def test_serves_data_and_app(tmp_path):
    dist = tmp_path / "dist"
    data = tmp_path / "data"
    dist.mkdir()
    data.mkdir()
    (dist / "index.html").write_text("<html>viewer</html>")
    (data / "analysis.json").write_text('{"version": 1}')

    server = make_server(str(dist), str(data), port=0)
    _serve(server)
    port = server.server_address[1]
    base = f"http://127.0.0.1:{port}"

    root = urllib.request.urlopen(base + "/").read().decode()
    assert "viewer" in root

    got = urllib.request.urlopen(base + "/data/analysis.json").read().decode()
    assert '"version": 1' in got

    server.shutdown()
