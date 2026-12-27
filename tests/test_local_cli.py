import json
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from whatsapp_data_sdk.local_cli import Bridge, LocalApp, help_text, key_from_env, key_problem

APP = LocalApp("demo-api", "1.2.3", "Demo API", "https://demo.test/mcp", "https://demo.test/usage", "x-api-key", ("DEMO_KEY", "OLD_KEY"), "https://demo.test/pricing")

#: Seconds that the server keeps an answered stream open: far more than a busy computer needs for the other calls.
OPEN_STREAM = 10


@pytest.fixture
def server():
    """A small MCP server: the method says how it answers."""
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def answer(self, status, body, kind="application/json", **headers):
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("content-type", kind)
            self.send_header("content-length", str(len(data)))
            for name, value in headers.items():
                self.send_header(name.replace("_", "-"), value)
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            message = json.loads(self.rfile.read(int(self.headers["content-length"])))
            seen.append((message, dict((k.lower(), v) for k, v in self.headers.items())))
            method, request_id = message.get("method"), message.get("id")
            if method == "initialize":
                time.sleep(0.05)
                self.answer(200, json.dumps({"jsonrpc": "2.0", "id": request_id, "result": {"protocolVersion": "2025-06-18"}}), mcp_session_id="s1")
            elif method == "events":
                progress = json.dumps({"jsonrpc": "2.0", "method": "notifications/progress"})
                done = json.dumps({"jsonrpc": "2.0", "id": request_id, "result": {}})
                self.answer(200, "event: message\r\ndata: %s\r\n\r\ndata: %s" % (progress, done), "text/event-stream")
            elif method == "refused":
                self.answer(401, json.dumps({"error": "Invalid API key", "message": "The API key is not valid."}))
            elif method == "redirect":
                self.answer(302, "", location="https://elsewhere.test/")
            elif method == "cut":
                self.send_response(502)
                self.send_header("content-length", "1000")
                self.end_headers()
                self.wfile.write(b"<html>half")
            elif method == "something else":
                self.answer(200, json.dumps({"status": "maintenance"}))
            elif method == "half emoji":
                self.answer(200, json.dumps({"jsonrpc": "2.0", "id": request_id, "result": {"text": "Oferta \ud83d"}}))
            elif method == "open stream":
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.end_headers()
                self.wfile.write(("data: %s\n\n" % json.dumps({"jsonrpc": "2.0", "id": request_id, "result": {}})).encode("utf-8"))
                self.wfile.flush()
                time.sleep(OPEN_STREAM)
            elif method == "only pings":
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.end_headers()
                try:
                    while True:
                        self.wfile.write(b": ping\n\n")
                        time.sleep(0.05)
                except OSError:
                    pass
            elif method == "big":
                self.answer(200, json.dumps({"jsonrpc": "2.0", "id": request_id, "result": {"text": "x" * 3000000}}))
            elif method == "slow":
                time.sleep(0.4)
                self.answer(200, json.dumps({"jsonrpc": "2.0", "id": request_id, "result": {}}))
            elif request_id is None:
                self.answer(202, "")
            else:
                self.answer(200, json.dumps({"jsonrpc": "2.0", "id": request_id, "result": {"params": message.get("params")}}))

    class Server(ThreadingHTTPServer):
        # Room for a burst: past 5 waiting connections Windows refuses the next one and the client tries again later.
        request_queue_size = 64

    httpd = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield "http://127.0.0.1:%d/mcp" % httpd.server_port, seen
    httpd.shutdown()
    httpd.server_close()


def run(url, *messages, **options):
    written = []
    lines = [m if isinstance(m, bytes) else json.dumps(m, ensure_ascii=False).encode("utf-8") + b"\n" for m in messages]
    Bridge(url, {"x-api-key": "k"}, lambda line: written.append(json.loads(line)), **options).run(iter(lines))
    return written


def call(request_id, method="tools/call", **params):
    return {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}


def test_handshake_goes_first_and_the_session_is_kept(server):
    url, seen = server
    written = run(url, call(1, "initialize"), {"jsonrpc": "2.0", "method": "notifications/initialized"}, call(2, q="ñandú\u2028fin"))
    assert [m["method"] for m, _ in seen] == ["initialize", "notifications/initialized", "tools/call"]
    headers = seen[2][1]
    assert (headers["x-api-key"], headers["mcp-session-id"], headers["mcp-protocol-version"]) == ("k", "s1", "2025-06-18")
    assert [m["id"] for m in written] == [1, 2]
    assert written[1]["result"]["params"]["q"] == "ñandú\u2028fin"


def test_every_message_of_an_event_stream(server):
    assert [m.get("method", m.get("id")) for m in run(server[0], call(1, "events"))] == ["notifications/progress", 1]


def test_a_refusal_is_an_error_the_app_can_show(server):
    assert run(server[0], call(7, "refused")) == [{"jsonrpc": "2.0", "id": 7, "error": {"code": -32000, "message": "HTTP 401: The API key is not valid."}}]


def test_the_key_does_not_follow_a_redirect(server):
    assert run(server[0], call(1, "redirect"))[0]["error"]["message"].startswith("HTTP 302")


def test_network_down_and_slow_server_still_answer(server):
    assert "Could not reach 127.0.0.1" in run("http://127.0.0.1:9/mcp", call(1))[0]["error"]["message"]
    assert run(server[0], call(1, "slow"), timeout=0.1)[0]["error"]["code"] == -32000


def test_a_cancelled_request_gets_no_answer(server):
    assert run(server[0], call(1, "slow"), {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 1}}) == []


def test_cancelled_calls_do_not_hold_up_the_rest(server):
    cancelled = [m for n in range(30) for m in (call(n, "open stream", silent=True), {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": n}})]
    start = time.monotonic()
    assert run(server[0], *cancelled, call(99))[-1]["id"] == 99
    assert time.monotonic() - start < OPEN_STREAM / 2


def test_a_server_that_only_sends_pings_is_not_waited_for_ever(server):
    written = run(server[0], call(1, "only pings"), timeout=0.5)
    assert (written[0]["id"], written[0]["error"]["code"]) == (1, -32000)


@pytest.mark.parametrize("params", [{"requestId": [1]}, {"requestId": None}, [1], None])
def test_a_cancellation_that_makes_no_sense_changes_nothing(server, params):
    assert [m["id"] for m in run(server[0], {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": params}, call(2))] == [2]


def test_the_last_answer_is_written_whole_before_the_program_ends(server):
    code = "import sys; from " + Bridge.__module__ + " import Bridge; out = sys.stdout.buffer; Bridge(sys.argv[1], {}, lambda line: (out.write(line.encode() + b'\\n'), out.flush())).run(iter(sys.stdin.buffer.readline, b''))"
    program = subprocess.Popen([sys.executable, "-c", code, server[0]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    program.stdin.write(json.dumps(call(1, "big")).encode() + b"\n")
    program.stdin.close()
    # The app reads late: the answer does not fit in the pipe, so the program is still writing it.
    time.sleep(1.5)
    answer, errors = program.stdout.read(), program.stderr.read()
    assert (program.wait(10), errors) == (0, b"")
    assert len(json.loads(answer)["result"]["text"]) == 3000000


def test_an_error_cut_in_the_middle_is_still_an_answer(server):
    written = run(server[0], call(1, "cut"))
    assert (written[0]["id"], written[0]["error"]["code"]) == (1, -32000)


def test_something_that_is_not_an_answer_is_an_error(server):
    written = run(server[0], call(1, "something else"))
    assert len(written) == 1 and written[0]["error"]["code"] == -32000


def test_a_text_with_half_an_emoji(server):
    written = []
    Bridge(server[0], {}, lambda line: written.append(line.encode("utf-8"))).run(iter([json.dumps(call(1, "half emoji")).encode("utf-8")]))
    assert json.loads(written[0])["result"]["text"] == "Oferta \ud83d"


def test_a_stream_left_open_after_the_answer(server):
    start = time.monotonic()
    assert [m["id"] for m in run(server[0], call(1, "open stream"))] == [1]
    assert time.monotonic() - start < 1.5


@pytest.mark.parametrize("wrong", [b"nope\n", b"[null]\n"])
def test_a_line_that_is_not_a_message(server, wrong):
    written = run(server[0], wrong, b"\n", call(2))
    assert written[0]["error"]["code"] == -32700
    assert written[1]["id"] == 2


def test_a_key_pasted_badly_is_refused_without_showing_it():
    assert key_problem(APP, "rc_abc-123") is None and key_problem(APP, None) is None
    for key in ("secret\nsecond", "secret two", "secret\u200b"):
        problem = key_problem(APP, key)
        assert problem is not None and "DEMO_KEY" in problem and "secret" not in problem


def test_key_and_help():
    assert key_from_env(APP, {"DEMO_KEY": " ", "OLD_KEY": " old\n"}) == "old"
    assert key_from_env(APP, {}) is None
    assert "uvx demo-api mcp" in help_text(APP) and "DEMO_KEY" in help_text(APP)
