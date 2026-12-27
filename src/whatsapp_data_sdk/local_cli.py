"""Command line of the package: runs the hosted MCP server as a local one and reads the balance of a key.

    uvx <package> mcp          MCP server over stdio, for apps that start a local command
    uvx <package> usage [days] balance and usage of your key; free, it does not use a request

The tools live in the hosted server, so a new one shows up here without an update of this package.
This file is the same in every CheckLeaked, ReviewCensus and PrecioCenso client: what differs is in ``cli.py``.
Standard library only.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from typing import IO, Any, Callable, Dict, Iterator, List, NamedTuple, Optional, Sequence, Set, Tuple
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
        self._cancelled: Set[Any] = set()
        self._session: Optional[str] = None
        self._protocol: Optional[str] = None

    def run(self, lines: Iterator[bytes]) -> None:
        """Forward line by line until the input ends, then wait for the last answers."""
        ready: Optional[threading.Thread] = None
        # One thread per message and not a pool: calls that were cancelled but still run must not hold up the rest.
        tasks: List[Tuple[threading.Thread, Set[Any]]] = []
        for line in lines:
            if not line.strip():
                continue
            message = _parse(line)
            if message is None:
                self._reply(None, -32700, "Parse error")
                continue
            method = message.get("method") if isinstance(message, dict) else None
            if method == "notifications/cancelled":
                self._cancel(message.get("params"))
            if ready is not None:
                # The handshake goes first: the rest waits for it.
                ready.join()
                ready = None
            ids = _request_ids(message)
            with self._lock:
                self._running |= ids
            task = threading.Thread(target=self._forward, args=(message, set(ids)), daemon=True)
            task.start()
            tasks = [one for one in tasks if one[0].is_alive()] + [(task, ids)]
            if method in ("initialize", "notifications/initialized"):
                ready = task
        for task, ids in tasks:
            # An answered request is waited for too: its thread may still be writing the answer.
            while task.is_alive() and not (ids and ids <= self._cancelled):
                task.join(0.05)

    def _cancel(self, params: Any) -> None:
        request_id = params.get("requestId") if isinstance(params, dict) else None
        if isinstance(request_id, (str, int, float)) and self._finish(request_id):
            self._cancelled.add(request_id)

    def _forward(self, message: Any, waiting: Set[Any]) -> None:
        asked = bool(waiting)
        deadline = time.monotonic() + self._timeout
        failure = "The server closed the connection without an answer."
        try:
            with self._open(message) as response:
                self._session = response.headers.get("mcp-session-id") or self._session
                if "text/event-stream" in (response.headers.get("content-type") or ""):
                    for data in _event_data(response, deadline):
                        self._deliver(_parse(data), waiting)
                        if asked and not waiting:
                            # Everything is answered: do not wait for a server that keeps the stream open.
                            break
                else:
                    body = response.read()
                    answer = _parse(body)
                    if _is_answer(answer):
                        self._deliver(answer, waiting)
                    elif response.code >= 300:
                        failure = "HTTP %d: %s" % (response.code, _readable_error(body))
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
        return _ask(request, self._timeout)

    def _deliver(self, answer: Any, waiting: Set[Any]) -> None:
        if answer is None:
            return
        wanted: List[Message] = []
        for one in _as_list(answer):
            result = one.get("result")
            if isinstance(result, dict) and isinstance(result.get("protocolVersion"), str):
                self._protocol = result["protocolVersion"]
            if "method" not in one and one.get("id") is not None:
                waiting.discard(one["id"])
                if not self._finish(one["id"]):
                    continue
            wanted.append(one)
        if wanted:
            # Plain ASCII: a text cut in the middle of an emoji has a half character that UTF-8 cannot write.
            self._write(json.dumps(wanted if isinstance(answer, list) else wanted[0]))

    def _reply(self, request_id: Any, code: int, text: str) -> None:
        if request_id is not None and not self._finish(request_id):
            return
        self._write(json.dumps({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": text}}))

    def _finish(self, request_id: Any) -> bool:
        """Whether the app still waits for this request: a cancelled one gets no answer."""
        with self._lock:
            waited = request_id in self._running
            self._running.discard(request_id)
            return waited


def _ask(request: urllib.request.Request, timeout: float) -> Any:
    """The answer of the server, also when it is an error."""
    try:
        return _opener.open(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        return error


def _as_list(message: Any) -> List[Message]:
    return message if isinstance(message, list) else [message]


def _request_ids(message: Any) -> Set[Any]:
    """Ids of the messages that need an answer."""
    return {one["id"] for one in _as_list(message) if "method" in one and isinstance(one.get("id"), (str, int, float))}


def _is_answer(message: Any) -> bool:
    return message is not None and any(one.get("jsonrpc") == "2.0" and one.get("id") is not None for one in _as_list(message))


def _parse(text: Any) -> Any:
    """A message, a list of them, or ``None`` for anything else."""
    try:
        value = json.loads(text)
    except ValueError:
        return None
    return value if all(isinstance(one, dict) for one in _as_list(value)) else None


def _event_data(stream: IO[bytes], deadline: float) -> Iterator[str]:
    """The ``data`` of each event of a server-sent events stream."""
    data: List[str] = []
    for raw in stream:
        # The limit of the socket starts again with every line, and a server can send empty comments for ever.
        if time.monotonic() > deadline:
            raise TimeoutError("the server took too long to answer")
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


def key_problem(app: LocalApp, key: Optional[str]) -> Optional[str]:
    """What is wrong with a key that cannot travel in a header, without showing the key."""
    if not key or re.match(r"^[\x21-\x7e]+\Z", key):
        return None
    return "The key in %s has a space, a line break or another character that keys do not have. Copy it again." % " or ".join(app.key_env)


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
        with _ask(urllib.request.Request(url, headers=headers), 60) as response:
            body = response.read()
            if response.code < 300:
                print(json.dumps(json.loads(body), indent=2))
                return 0
            print("HTTP %d: %s" % (response.code, _readable_error(body)), file=sys.stderr)
    except (OSError, ValueError, http.client.HTTPException) as error:
        print("Could not reach %s: %s" % (urlsplit(url).hostname, getattr(error, "reason", None) or error), file=sys.stderr)
    return 1


def run_cli(app: LocalApp, args: Optional[Sequence[str]] = None) -> int:
    """Run the command line and return the exit code."""
    given = list(sys.argv[1:] if args is None else args)
    # An app that starts the package without arguments wants the MCP server; a person in a terminal wants the help.
    command = given[0] if given else ("help" if sys.stdin.isatty() else "mcp")
    key = key_from_env(app)
    problem = key_problem(app, key) if command in ("mcp", "usage") else None
    if problem:
        print(problem, file=sys.stderr)
        return 1
    headers = {"user-agent": "%s-python/%s" % (app.name, app.version)}
    if key:
        headers[app.key_header] = key

    if command == "mcp":
        if not key:
            print("%s: no key in %s. Get one at %s" % (app.name, app.key_env[0], app.key_url), file=sys.stderr)
        lock = threading.Lock()

        def write(line: str) -> None:
            # Bytes, so Windows adds no \r.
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
