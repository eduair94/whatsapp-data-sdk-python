"""Command line of the package: runs the hosted MCP server as a local one and reads the balance of a key.

    uvx <package> mcp          MCP server over stdio, for apps that start a local command
    uvx <package> usage [days] balance and usage of your key; free, it does not use a request

The tools live in the hosted server, so a new one shows up here without an update of this package.
This file is the same in every CheckLeaked, ReviewCensus and PrecioCenso client: what differs is in ``cli.py``.
Standard library only.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import urllib.error
import urllib.request
from concurrent.futures import Future, ThreadPoolExecutor
from typing import IO, Any, Callable, Dict, Iterator, List, NamedTuple, Optional, Sequence, Set
from urllib.parse import urlsplit

Message = Dict[str, Any]

#: Longest wait for one answer, in seconds: some live reads are slow.
TIMEOUT = 300.0


class LocalApp(NamedTuple):
    """What changes from one package to another."""

    #: Package name, as typed after ``uvx``.
    name: str
    version: str
    #: What the package reads, in a few words.
    title: str
    #: Hosted MCP server (Streamable HTTP).
    mcp_url: str
    #: Free endpoint with the balance and usage of the key.
    usage_url: str
    #: Header that carries the key.
    key_header: str
    #: Environment variables that may hold the key; the first one is the documented one.
    key_env: Sequence[str]
    #: Page where a person gets a key.
    key_url: str


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """The key must not follow a redirect to another address."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


_opener = urllib.request.build_opener(_NoRedirect)


class Bridge:
    """Forwards every message of a local app to the hosted server and writes back what it answers."""

    def __init__(self, url: str, headers: Dict[str, str], write: Callable[[str], None], timeout: float = TIMEOUT) -> None:
        self._url = url
        self._headers = headers
        self._write = write
        self._timeout = timeout
        self._lock = threading.Lock()
        self._running: Set[Any] = set()
        self._session: Optional[str] = None
        self._protocol: Optional[str] = None

    def run(self, lines: Iterator[bytes]) -> None:
        """Forward line by line until the input ends, then wait for the last answers."""
        ready: Optional["Future[None]"] = None
        with ThreadPoolExecutor(max_workers=16) as pool:
            for line in lines:
                if not line.strip():
                    continue
                message = _parse(line)
                if message is None:
                    self._reply(None, -32700, "Parse error")
                    continue
                method = message.get("method") if isinstance(message, dict) else None
                if method == "notifications/cancelled":
                    with self._lock:
                        self._running.discard((message.get("params") or {}).get("requestId"))
                if ready is not None:
                    # The handshake goes first: the rest waits for it.
                    ready.result()
                    ready = None
                for request in _requests(message):
                    with self._lock:
                        self._running.add(request["id"])
                task = pool.submit(self._forward, message)
                if method in ("initialize", "notifications/initialized"):
                    ready = task

    def _forward(self, message: Any) -> None:
        waiting = {request["id"] for request in _requests(message)}
        failure = "The server closed the connection without an answer."
        try:
            with self._open(message) as response:
                self._session = response.headers.get("mcp-session-id") or self._session
                if "text/event-stream" in (response.headers.get("content-type") or ""):
                    for data in _event_data(response):
                        self._deliver(_parse(data), waiting)
                else:
                    self._deliver(_parse(response.read()), waiting)
        except urllib.error.HTTPError as error:
            body = error.read()
            answer = _parse(body)
            if isinstance(answer, dict) and answer.get("jsonrpc") == "2.0" and answer.get("id") is not None:
                self._deliver(answer, waiting)
            else:
                failure = "HTTP %d: %s" % (error.code, _readable_error(body))
        except Exception as error:  # Whatever went wrong, the app needs an answer.
            failure = "Could not reach %s: %s" % (urlsplit(self._url).hostname, getattr(error, "reason", None) or error)
        for request_id in waiting:
            self._reply(request_id, -32000, failure)

    def _open(self, message: Any) -> Any:
        headers = dict(self._headers)
        headers["content-type"] = "application/json"
        headers["accept"] = "application/json, text/event-stream"
        if self._session:
            headers["mcp-session-id"] = self._session
        if self._protocol:
            headers["mcp-protocol-version"] = self._protocol
        request = urllib.request.Request(self._url, data=json.dumps(message).encode("utf-8"), headers=headers, method="POST")
        return _opener.open(request, timeout=self._timeout)

    def _deliver(self, answer: Any, waiting: Set[Any]) -> None:
        if answer is None:
            return
        messages: List[Message] = answer if isinstance(answer, list) else [answer]
        for one in messages:
            result = one.get("result")
            if isinstance(result, dict) and isinstance(result.get("protocolVersion"), str):
                self._protocol = result["protocolVersion"]
            if "method" not in one and one.get("id") is not None:
                waiting.discard(one["id"])
                if not self._finish(one["id"]):
                    return
        self._write(json.dumps(answer, ensure_ascii=False))

    def _reply(self, request_id: Any, code: int, text: str) -> None:
        if request_id is not None and not self._finish(request_id):
            return
        self._write(json.dumps({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": text}}, ensure_ascii=False))

    def _finish(self, request_id: Any) -> bool:
        """Whether the app still waits for this request: a cancelled one gets no answer."""
        with self._lock:
            waited = request_id in self._running
            self._running.discard(request_id)
            return waited


def _requests(message: Any) -> List[Message]:
    messages = message if isinstance(message, list) else [message]
    return [one for one in messages if isinstance(one, dict) and "method" in one and one.get("id") is not None]


def _parse(text: Any) -> Any:
    try:
        value = json.loads(text)
    except ValueError:
        return None
    return value if isinstance(value, (dict, list)) else None


def _event_data(stream: IO[bytes]) -> Iterator[str]:
    """The ``data`` of each event of a server-sent events stream."""
    data: List[str] = []
    for raw in stream:
        line = raw.decode("utf-8").rstrip("\r\n")
        if line.startswith("data:"):
            data.append(line[5:].lstrip())
        elif not line and data:
            yield "\n".join(data)
            data = []
    if data:
        yield "\n".join(data)


def _readable_error(body: bytes) -> str:
    """The sentence a person can act on, out of an error answer."""
    value = _parse(body)
    if isinstance(value, dict):
        nested = value.get("error")
        for found in (value.get("message"), nested.get("message") if isinstance(nested, dict) else nested):
            if isinstance(found, str):
                return found
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", body.decode("utf-8", "replace"))).strip()
    return text[:200] or "no details"


def key_from_env(app: LocalApp, env: Optional[Dict[str, str]] = None) -> Optional[str]:
    """The key from the environment, or ``None``."""
    source = os.environ if env is None else env
    return next((key for key in ((source.get(name) or "").strip() for name in app.key_env) if key), None)


def help_text(app: LocalApp) -> str:
    return (
        "{title} {version}\n\n"
        "  uvx {name} mcp            local MCP server, for Claude, Cursor, VS Code and other apps\n"
        "  uvx {name} usage [days]   balance and usage of your key (free, uses no request)\n\n"
        "Put your key in {env}. Get one at {url}\n"
    ).format(title=app.title, version=app.version, name=app.name, env=app.key_env[0], url=app.key_url)


def _usage(app: LocalApp, key: Optional[str], days: Optional[str], headers: Dict[str, str]) -> int:
    if not key:
        print("Put your key in %s. Get one at %s" % (app.key_env[0], app.key_url), file=sys.stderr)
        return 1
    if days is not None and not days.isdigit():
        print("Days must be a whole number, for example 30.", file=sys.stderr)
        return 1
    url = app.usage_url + ("?days=" + days if days else "")
    try:
        with _opener.open(urllib.request.Request(url, headers=headers), timeout=60) as response:
            print(json.dumps(json.loads(response.read()), indent=2))
            return 0
    except urllib.error.HTTPError as error:
        print("HTTP %d: %s" % (error.code, _readable_error(error.read())), file=sys.stderr)
    except (OSError, ValueError) as error:
        print("Could not reach %s: %s" % (urlsplit(url).hostname, getattr(error, "reason", None) or error), file=sys.stderr)
    return 1


def run_cli(app: LocalApp, args: Optional[Sequence[str]] = None) -> int:
    """Run the command line and return the exit code."""
    given = list(sys.argv[1:] if args is None else args)
    # An app that starts the package without arguments wants the MCP server; a person in a terminal wants the help.
    command = given[0] if given else ("help" if sys.stdin.isatty() else "mcp")
    key = key_from_env(app)
    headers = {"user-agent": "%s-python/%s" % (app.name, app.version)}
    if key:
        headers[app.key_header] = key

    if command == "mcp":
        if not key:
            print("%s: no key in %s. Get one at %s" % (app.name, app.key_env[0], app.key_url), file=sys.stderr)
        lock = threading.Lock()

        def write(line: str) -> None:
            # Bytes, so Windows adds no \r and any character passes.
            with lock:
                sys.stdout.buffer.write(line.encode("utf-8") + b"\n")
                sys.stdout.buffer.flush()

        Bridge(app.mcp_url, headers, write).run(iter(sys.stdin.buffer.readline, b""))
        return 0
    if command == "usage":
        return _usage(app, key, given[1] if len(given) > 1 else None, headers)
    if command in ("version", "--version", "-v"):
        print(app.version)
        return 0
    if command in ("help", "--help", "-h"):
        print(help_text(app), end="")
        return 0
    print("Unknown command: %s\n\n%s" % (command, help_text(app)), end="", file=sys.stderr)
    return 1
