"""Run with python -m product.server from the project root."""

import argparse
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore
from urllib.parse import urlsplit

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ.setdefault("HF_HOME", str(Path(".cache/huggingface").absolute()))
os.environ.setdefault("OMP_NUM_THREADS", "4")

from pydantic import ValidationError

from .api import route
from .evidence import Workspace
from .files import LIMIT, Problem, child

DIST = Path(__file__).resolve().parent / "frontend/dist"


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, *args):
        pass

    def send(self, payload, status=200, mime="application/json"):
        raw = (
            payload
            if isinstance(payload, bytes)
            else json.dumps(payload, ensure_ascii=False).encode()
        )
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'",
        )
        if mime == "application/octet-stream":
            self.send_header("Content-Disposition", "attachment")
        self.end_headers()
        self.wfile.write(raw)

    def process(self):
        host = f"127.0.0.1:{self.server.server_port}"
        origin = "http://" + host
        if (
            self.headers.get("Host") != host
            or self.headers.get("Origin", origin) != origin
            or self.headers.get("Sec-Fetch-Site", "none") not in {"none", "same-origin"}
        ):
            raise Problem("Local requests only.", 403)
        path = urlsplit(self.path).path
        if self.command == "GET" and not path.startswith("/api/"):
            if path == "/":
                file = child(DIST, "index.html")
            elif re.fullmatch(r"/assets/[\w-]+\.(?:js|css)", path):
                file = child(DIST, "assets", path.split("/")[-1])
            else:
                raise Problem("Unknown resource.", 404)
            if not file.is_file():
                raise Problem("Build the frontend first.", 503)
            return self.send(
                file.read_bytes(),
                200,
                {
                    ".html": "text/html; charset=utf-8",
                    ".css": "text/css",
                    ".js": "text/javascript",
                }[file.suffix],
            )
        body = {}
        if self.command != "GET":
            if (
                self.headers.get("X-ResearchLens") != "local"
                or self.headers.get("Origin") != origin
            ):
                raise Problem("Invalid request origin.", 403)
            n = int(self.headers.get("Content-Length", 0))
            upload = self.command == "POST" and path.endswith("/documents")
            if not 0 <= n <= (LIMIT if upload else 16384):
                raise Problem("Request too large.", 413)
            raw = self.rfile.read(n)
            if len(raw) != n:
                raise Problem("Incomplete request.")
            if upload:
                body = raw
            elif raw:
                body = json.loads(raw.decode())
        w = self.server.workspace
        with w.lock:
            value = route(
                w, self.command, path, body, self.headers.get("X-Filename", "")
            )
            data = (
                value
                if isinstance(value, bytes)
                else json.dumps(value, ensure_ascii=False).encode()
            )
        self.send(
            data,
            200,
            ("image/png" if "/preview/" in path else "application/octet-stream")
            if isinstance(value, bytes)
            else "application/json",
        )

    def do_GET(self):
        try:
            self.process()
        except Problem as e:
            self.send({"status": e.state, "message": str(e)}, e.status)
        except (ValueError, ValidationError, RecursionError):
            search = self.path.endswith("/search")
            self.send(
                {
                    "status": "invalid_query" if search else "error",
                    "message": "Check the query, filters and limit."
                    if search
                    else "Invalid request.",
                },
                400,
            )
        except (OSError, RuntimeError, KeyError, TypeError):
            self.send(
                {
                    "status": "error",
                    "message": "Local operation failed. Check the model and storage.",
                },
                500,
            )

    do_DELETE = do_POST = do_PATCH = do_GET


class LocalServer(ThreadingHTTPServer):
    def __init__(self, workspace, port=8765):
        self.slots = BoundedSemaphore(8)
        self.workspace = workspace
        super().__init__(("127.0.0.1", port), Handler)

    def process_request(self, request, address):
        self.slots.acquire()
        super().process_request(request, address)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--root", type=Path, default=Path(".researchlens"))
    a = p.parse_args()
    if not 1024 <= a.port <= 65535:
        p.error("Choose a port between 1024 and 65535.")
    try:
        html = child(DIST, "index.html").read_text(encoding="utf8")
        assets = re.findall(r"/assets/([\w-]+\.(?:js|css))", html)
        if len(assets) < 2 or not all(
            child(DIST, "assets", x).is_file() for x in assets
        ):
            raise ValueError
    except (OSError, ValueError, Problem):
        p.error("Incomplete browser build. Run scripts/start_product.ps1 -Build.")
    try:
        server = LocalServer(None, a.port)
    except OSError:
        p.error("Port unavailable. Close the other instance or select another -Port.")
    with server:
        try:
            from tempfile import TemporaryFile

            a.root.mkdir(parents=True, exist_ok=True)
            with TemporaryFile(dir=a.root) as probe:
                probe.write(b"local")
                probe.flush()
            w = Workspace(a.root)
            server.workspace = w
        except (OSError, Problem):
            p.error(
                "Choose a writable local -DataRoot without links and check free space."
            )
        print(f"Unencrypted local storage: {w.root}", flush=True)
        print(f"ResearchLens at http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            w.worker.shutdown()


if __name__ == "__main__":
    main()
