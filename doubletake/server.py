"""Loopback workbench. The target and executable are selected at launch."""

import json
import os
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from .matrix import score
from .workbench import execute

WEB = Path(__file__).resolve().parents[1] / "web"


def codespace_address(port):
    """The forwarded name of this port when the server runs in GitHub Codespaces."""
    name = os.environ.get("CODESPACE_NAME")
    domain = os.environ.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN")
    return f"{name}-{port}.{domain}" if name and domain else None


def make_server(port, host=None, config=None, container=False):
    from .__main__ import RECORD, report

    if container and host:
        raise ValueError("the guest bridge requires loopback")
    guard = threading.Lock()
    assets = {}
    with TemporaryDirectory() as folder:
        report(RECORD.read_text(), Path(folder))
        for name in ("index.html", "session.txt", "junit.xml", "report.json"):
            assets["/" + name] = (Path(folder) / name).read_bytes()
    assets["/"] = assets["/index.html"] = assets["/index.html"].replace(
        b"<!--LAB-->",
        b'<a class="lablink" href="/lab">New experiment &nbsp; &#8599;</a>',
    )
    for name in (
        "lab.html",
        "lab.js",
        "style.css",
        "machine.js",
        "lab.css",
        "matrix.html",
        "matrix.js",
    ):
        assets["/" + name] = (WEB / name).read_bytes()
    assets["/lab"] = assets["/lab.html"]
    assets["/matrix"] = assets["/matrix.html"]
    assets["/matrix.txt"] = (RECORD.parent / "matrix.txt").read_bytes()
    assets["/matrix.json"] = json.dumps(
        score(assets["/matrix.txt"].decode("ascii"))
    ).encode()
    assets["/backend.json"] = json.dumps({"guest": bool(host)}).encode()
    names = {"localhost", "127.0.0.1"}
    origins = set()

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def allowed(self):
            authority = self.headers.get("Host", "")
            return authority.split(":")[0] in names and self.headers.get(
                "Origin", "http://" + authority
            ) in origins | {"http://" + authority, "https://" + authority}

        def respond(self, status, body, mime="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not self.allowed():
                return self.send_error(403)
            path = self.path.split("?")[0]
            if path not in assets:
                return self.send_error(404)
            mime = {
                ".css": "text/css",
                ".js": "text/javascript",
                ".json": "application/json",
                ".txt": "text/plain",
                ".xml": "application/xml",
            }
            self.respond(200, assets[path], mime.get(Path(path).suffix, "text/html"))

        def do_POST(self):
            if (
                not self.allowed()
                or self.headers.get("Content-Type") != "application/json"
                or self.path != "/compare"
            ):
                return self.send_error(403)
            if not guard.acquire(False):
                return self.respond(409, b'{"error":"Another experiment is running."}')
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 < n <= 4096:
                    raise ValueError("invalid plan size")
                plan = json.loads(self.rfile.read(n))
                data = execute(plan, host, config)
                self.respond(200, json.dumps(data).encode())
            except (ValueError, RecursionError) as err:
                self.respond(422, json.dumps({"error": str(err)}).encode())
            except (EOFError, OSError, subprocess.SubprocessError):
                self.respond(
                    503,
                    b'{"error":"Run inconclusive. Check worker availability and target connection."}',
                )
            finally:
                guard.release()

    httpd = ThreadingHTTPServer(
        ("0.0.0.0" if container else "127.0.0.1", port), Handler
    )
    forwarded = codespace_address(httpd.server_address[1])
    if forwarded:
        names.add(forwarded)
        origins.add("https://" + forwarded)
    return httpd


def serve(port, host, config, container):
    with make_server(port, host, config, container) as server:
        print(f"Workbench http://127.0.0.1:{port}/lab", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0
