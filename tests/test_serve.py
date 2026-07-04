import threading
import urllib.error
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


def test_rejects_path_traversal(tmp_path):
    dist = tmp_path / "dist"
    data = tmp_path / "data"
    dist.mkdir()
    data.mkdir()
    (dist / "index.html").write_text("x")
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP SECRET")

    server = make_server(str(dist), str(data), port=0)
    _serve(server)
    port = server.server_address[1]
    base = f"http://127.0.0.1:{port}"

    for evil in ("/../secret.txt", "/data/../../secret.txt", "/data/%2e%2e/%2e%2e/secret.txt"):
        try:
            resp = urllib.request.urlopen(base + evil)
            body = resp.read().decode()
        except urllib.error.HTTPError as e:
            assert e.code == 404
            continue
        assert "TOP SECRET" not in body, f"traversal leaked via {evil}"

    server.shutdown()


def test_supports_range_requests(tmp_path):
    dist = tmp_path / "dist"
    data = tmp_path / "data"
    dist.mkdir()
    data.mkdir()
    (dist / "index.html").write_text("x")
    (data / "video.mp4").write_bytes(b"0123456789")

    server = make_server(str(dist), str(data), port=0)
    _serve(server)
    port = server.server_address[1]

    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/data/video.mp4", headers={"Range": "bytes=2-5"}
    )
    resp = urllib.request.urlopen(req)
    assert resp.status == 206
    assert resp.headers["Content-Range"] == "bytes 2-5/10"
    assert resp.headers["Accept-Ranges"] == "bytes"
    assert resp.read() == b"2345"

    server.shutdown()
