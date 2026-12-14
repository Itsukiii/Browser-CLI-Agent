"""Local HTTP-only tests; no native engine or browser target is used."""

import http.client
import json
import socket
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from majsoul.debug_web import Dashboard


def request(dashboard, path="/", method="GET", headers=None):
    connection = http.client.HTTPConnection("127.0.0.1", dashboard.port, timeout=3)
    try:
        connection.request(method, path, headers=headers or {})
        response = connection.getresponse()
        return response.status, response.read(), dict(response.getheaders())
    finally:
        connection.close()


@pytest.fixture
def dashboard():
    instance = Dashboard(0)
    instance.start()
    yield instance
    instance.close()


def test_page_and_atomic_immutable_snapshot(dashboard):
    state = {"scan_seq": 1, "state": {"hand": ["0m"]}, "source": {"frame": "a"}}
    assert dashboard.publish(state, b"original-a", b"annotated-a")
    state["state"]["hand"].append("1m")
    status, page, headers = request(dashboard)
    assert status == 200 and b"Debug only / Read-only" in page
    assert headers["Cache-Control"] == "no-store"
    assert headers["X-Frame-Options"] == "DENY"
    data = json.loads(request(dashboard, "/snapshot/1.json")[1])
    assert data["state"]["hand"] == ["0m"]
    assert request(dashboard, "/snapshot/1/original.png")[1] == b"original-a"
    assert request(dashboard, "/snapshot/1/annotated.png")[1] == b"annotated-a"
    assert request(dashboard, "/snapshot/999.json")[0] == 404
    with pytest.raises(ValueError, match="increase"):
        dashboard.publish(state, b"other", b"other")


@pytest.mark.parametrize(
    "headers",
    [
        {"Host": "evil.example"},
        {"Host": "localhost:8765"},
        {"Origin": "https://evil.example"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},
    ],
)
def test_cross_site_denied(dashboard, headers):
    assert request(dashboard, "/api", headers=headers)[0] == 403


def test_same_origin_and_direct_navigation(dashboard):
    assert (
        request(
            dashboard, "/api", headers={"Origin": dashboard.url, "Sec-Fetch-Site": "same-origin"}
        )[0]
        == 200
    )
    assert request(dashboard, headers={"Sec-Fetch-Site": "none"})[0] == 200


@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"])
def test_read_only(dashboard, method):
    assert request(dashboard, "/api", method)[0] == 405


def test_count_byte_budgets_status_and_close():
    d = Dashboard(0, max_bytes=150)
    d.start()
    port = d.port
    try:
        for seq in range(15):
            assert d.publish({"scan_seq": seq}, b"a" * 15, b"b" * 15)
        info = json.loads(request(d, "/api")[1])
        assert len(info["history"]) <= 10 and info["bytes"] <= 150 and info["evicted"] > 0
        assert not d.publish({"scan_seq": 15}, b"x" * 151, b"")
        assert json.loads(request(d, "/api")[1])["latest"] == 14
        d.set_status("disconnected", "target disappeared")
        info = json.loads(request(d, "/api")[1])
        assert info["status"] == "disconnected" and info["error"] == "target disappeared"
    finally:
        d.close()
    assert d._bytes == 0 and not d._history
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=0.2)
    with pytest.raises(RuntimeError):
        d.publish({"scan_seq": 16}, b"", b"")
    d.close()


def test_ten_snapshot_limit(dashboard):
    for seq in range(12):
        dashboard.publish({"scan_seq": seq}, b"a", b"b")
    info = json.loads(request(dashboard, "/api")[1])
    assert info["history"] == list(range(2, 12))
    assert request(dashboard, "/snapshot/0.json")[0] == 404


def test_slow_client_does_not_hold_publisher_or_shutdown(dashboard):
    dashboard.publish({"scan_seq": 0}, b"a" * 4_000_000, b"b")
    slow = socket.create_connection(("127.0.0.1", dashboard.port), timeout=2)
    slow.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1024)
    slow.sendall(
        (
            f"GET /snapshot/0/original.png HTTP/1.1\r\nHost: 127.0.0.1:{dashboard.port}\r\n\r\n"
        ).encode()
    )
    done = threading.Event()

    def publish():
        dashboard.publish({"scan_seq": 1}, b"next", b"next")
        done.set()

    thread = threading.Thread(target=publish)
    thread.start()
    try:
        assert done.wait(1)
        dashboard.close()
        assert not dashboard._history
    finally:
        slow.close()
        thread.join(timeout=1)


def test_concurrent_readers_keep_corresponding_frame(dashboard):
    dashboard.publish({"scan_seq": 1, "source": "frame-one"}, b"one", b"one-overlay")
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: request(dashboard, "/snapshot/1.json"), range(12)))
    assert all(
        status == 200 and json.loads(body)["source"] == "frame-one" for status, body, _ in results
    )


def test_bad_json_and_seq_never_replace_latest(dashboard):
    dashboard.publish({"scan_seq": 1}, b"a", b"b")
    with pytest.raises(ValueError):
        dashboard.publish({"scan_seq": 2, "bad": float("nan")}, b"a", b"b")
    with pytest.raises(ValueError):
        dashboard.publish({"scan_seq": True}, b"a", b"b")
    assert json.loads(request(dashboard, "/api")[1])["latest"] == 1


def test_duplicate_host_and_origin_headers_denied(dashboard):
    for extra in ("Host: evil.example", "Origin: null"):
        connection = http.client.HTTPConnection("127.0.0.1", dashboard.port, timeout=3)
        try:
            connection.putrequest("GET", "/api")
            if extra.startswith("Origin"):
                connection.putheader("Origin", dashboard.url)
            name, value = extra.split(": ", 1)
            connection.putheader(name, value)
            connection.endheaders()
            response = connection.getresponse()
            assert response.status == 403
            response.read()
        finally:
            connection.close()


def test_snapshot_paths_do_not_accept_queries_or_absolute_urls(dashboard):
    assert request(dashboard, "/api?callback=evil")[0] == 404
    assert request(dashboard, "http://evil.example/api")[0] == 403


def test_client_overlay_stores_single_image_and_separates_full(dashboard):
    snapshot = {
        "scan_seq": 4,
        "source": {"frame_id": "fast-4"},
        "state": {
            "self": {"hand": {"value": [{"value": "1s", "quad": [[1, 2], [3, 2], [3, 4], [1, 4]]}]}}
        },
        "full": {
            "source": {"frame_id": "full-1"},
            "captured_at": "earlier",
            "state": {"round": "east1"},
        },
    }
    assert dashboard.publish(snapshot, b"only-original")
    response = request(dashboard, "/snapshot/4.json")[1]
    data = json.loads(response)
    assert data["_debug_overlay"] == "client_quads"
    assert data["source"]["frame_id"] == "fast-4"
    assert data["full"]["source"]["frame_id"] == "full-1"
    assert "_debug_overlay" not in snapshot
    assert "round" not in data["state"]
    assert request(dashboard, "/snapshot/4/annotated.png")[1] == b"only-original"
    info = json.loads(request(dashboard, "/api")[1])
    assert info["bytes"] == len(response) + len(b"only-original")


def test_overlay_javascript_uses_original_quads_and_never_full():
    import shutil
    import subprocess

    from majsoul.debug_web import _PAGE

    node = shutil.which("node")
    if node is None:
        pytest.skip("Node unavailable for pure JavaScript checks")
    script = _PAGE.decode().split("<script>", 1)[1].split("</script>", 1)[0]
    # Execute actual drawing and section-splitting functions with a tiny canvas
    # test double. No Edge, native objects, image encoding or remote scripts.
    functions = script.split("function drawQuads", 1)[1].split("async function refresh", 1)[0]
    harness = (
        r"""
const calls=[];
const context={drawImage(){},beginPath(){},closePath(){},stroke(){},fillText(){},
 moveTo(...p){calls.push(p)},lineTo(...p){calls.push(p)}};
global.document={createElement(){return {getContext(){return context}}}};
"""
        + "function drawQuads"
        + functions
        + r"""
const input={state:{tile:{value:'1s',status:'valid',
 quad:[[10,20],[30,20],[30,40],[10,40]],local_quad:[[1,2],[3,2],[3,4],[1,4]]}},
 source:{frame:'fast'},full:{state:{tile:{quad:[[90,90],[99,90],[99,99],[90,99]]}},
 source:{frame:'old'}}};
const split=separateSnapshots(input);
if(split.fast.full || split.full.source.frame!=='old')throw Error('mixed sources');
const canvas=drawQuads({naturalWidth:100,naturalHeight:80},split.fast.state);
if(canvas.width!==100 || canvas.height!==80)throw Error('wrong coordinate size');
if(JSON.stringify(calls)!=='[[10,20],[30,20],[30,40],[10,40]]')throw Error('wrong quads');
drawQuads({naturalWidth:100,naturalHeight:80},{bad:{quad:[[NaN,2],[1,2],[1,2],[1,2]]}});
if(calls.length!==4)throw Error('invalid quad drawn');
"""
    )
    syntax = subprocess.run([node, "--check"], input=script, text=True, capture_output=True)
    assert syntax.returncode == 0, syntax.stderr
    result = subprocess.run([node], input=harness, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
