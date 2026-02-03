#!/usr/bin/env python3
import argparse
import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen


def _default_webroot() -> Path:
    # Repo layout:
    #   drawio-ai-local/server.py
    #   drawio/src/main/webapp
    here = Path(__file__).resolve()
    return here.parent.parent / "drawio" / "src" / "main" / "webapp"


def _build_preconfig_js(base_url: str) -> str:
    # This file is loaded by draw.io's bootstrap.js automatically when running on
    # a non-official domain (eg. localhost). It runs before app.min.js.
    #
    # We intentionally keep the OpenAI key server-side, and only expose a same-origin
    # endpoint to the browser.
    return (
        "(function(){\n"
        f"  window.DRAWIO_SERVER_URL = {json.dumps(base_url + '/')};\n"
        f"  window.DRAWIO_BASE_URL = {json.dumps(base_url)};\n"
        "  window.DRAWIO_VIEWER_URL = null;\n"
        "  window.DRAWIO_LIGHTBOX_URL = null;\n"
        "  window.DRAW_MATH_URL = 'math4/es5';\n"
        "  window.DRAWIO_CONFIG = {\n"
        "    enableAi: true,\n"
        "    aiActions: ['create','update','assist'],\n"
        "    // Placeholder (non-secret) only to enable model dropdown.\n"
        "    gptApiKey: 'local-proxy',\n"
        "    // Same-origin endpoint served by this Python process.\n"
        "    gptUrl: '/ai/openai/v1/chat/completions'\n"
        "  };\n"
        "  try { urlParams['sync'] = 'manual'; } catch (e) {}\n"
        "})();\n"
    )


class Handler(BaseHTTPRequestHandler):
    server_version = "drawio-ai-local/0.1"

    def _send_json(self, status: int, payload) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_HEAD(self):  # noqa: N802
        # Basic HEAD support: respond like GET but without a body.
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/ai/openai/healthz":
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            return

        if path == "/js/PreConfig.js":
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.end_headers()
            return

        webroot: Path = self.server.webroot  # type: ignore[attr-defined]

        if path == "/":
            path = "/index.html"

        rel = Path(unquote(path).lstrip("/"))
        file_path = (webroot / rel).resolve()

        if not str(file_path).startswith(str(webroot.resolve())):
            self.send_response(403)
            self.end_headers()
            return

        if file_path.is_dir():
            file_path = file_path / "index.html"

        if not file_path.exists():
            self.send_response(404)
            self.end_headers()
            return

        ctype, _ = mimetypes.guess_type(str(file_path))
        if ctype is None:
            ctype = "application/octet-stream"

        try:
            size = file_path.stat().st_size
        except Exception:
            size = 0

        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(size))
        self.end_headers()

    def _send_text(self, status: int, text: str, content_type: str) -> None:
        data = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return b""
        return self.rfile.read(length)

    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/ai/openai/healthz":
            return self._send_json(200, {"ok": True})

        # Serve a dynamic PreConfig.js so you don't have to edit vendor files.
        if path == "/js/PreConfig.js":
            base_url = self.server.base_url  # type: ignore[attr-defined]
            js = _build_preconfig_js(base_url)
            return self._send_text(200, js, "application/javascript; charset=utf-8")

        # Static files from webroot
        webroot: Path = self.server.webroot  # type: ignore[attr-defined]

        if path == "/":
            path = "/index.html"

        # Normalize and prevent traversal
        rel = Path(unquote(path).lstrip("/"))
        file_path = (webroot / rel).resolve()

        if not str(file_path).startswith(str(webroot.resolve())):
            return self._send_json(403, {"error": {"message": "Forbidden"}})

        if file_path.is_dir():
            file_path = file_path / "index.html"

        if not file_path.exists():
            return self._send_json(404, {"error": {"message": "Not found"}})

        ctype, _ = mimetypes.guess_type(str(file_path))
        if ctype is None:
            ctype = "application/octet-stream"

        try:
            data = file_path.read_bytes()
        except Exception as e:  # pragma: no cover
            return self._send_json(500, {"error": {"message": str(e)}})

        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path

        if path != "/ai/openai/v1/chat/completions":
            return self._send_json(404, {"error": {"message": "Not found"}})

        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key:
            return self._send_json(500, {"error": {"message": "OPENAI_API_KEY is not set"}})

        base_url = os.environ.get("OPENAI_BASE_URL", "").strip().rstrip("/") or "https://api.openai.com"
        upstream_url = f"{base_url}/v1/chat/completions"

        try:
            raw = self._read_body()
            body = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            return self._send_json(400, {"error": {"message": "Invalid JSON body"}})

        # Ensure non-stream (draw.io expects a full JSON response body)
        body["stream"] = False

        req = Request(
            upstream_url,
            data=json.dumps(body).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )

        try:
            with urlopen(req, timeout=120) as resp:
                status = resp.status
                content_type = resp.headers.get("Content-Type", "application/json")
                data = resp.read()
        except Exception as e:
            return self._send_json(502, {"error": {"message": f"Upstream error: {e}"}})

        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):  # noqa: A003
        # Keep logs compact
        sys.stderr.write("%s - - [%s] %s\n" % (self.address_string(), self.log_date_time_string(), fmt % args))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run draw.io locally (no Docker) with an OpenAI proxy endpoint.")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "17808")))
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--webroot", default=os.environ.get("DRAWIO_WEBROOT", str(_default_webroot())))
    args = parser.parse_args()

    webroot = Path(args.webroot).expanduser().resolve()
    if not webroot.exists():
        print(f"ERROR: webroot not found: {webroot}", file=sys.stderr)
        return 2

    base_url = f"http://{args.host}:{args.port}"

    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    httpd.webroot = webroot  # type: ignore[attr-defined]
    httpd.base_url = base_url  # type: ignore[attr-defined]

    print(f"Serving draw.io from: {webroot}")
    print(f"Open: {base_url}/")
    print("AI endpoint: POST /ai/openai/v1/chat/completions (same-origin)")
    if not os.environ.get("OPENAI_API_KEY"):
        print("WARN: OPENAI_API_KEY is not set (Generate will error).")

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
