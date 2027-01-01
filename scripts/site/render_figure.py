#!/usr/bin/env python3
"""Render docs/fig_porwell_logos.png (740x690 @2x) and .thumb.png (430x520 @1.5x) from the live SVG chart.

Usage:
  # 1. Render both static fallback figures from docs/ (starts a temporary local server):
  python3 scripts/site/render_figure.py --docs docs

  # 2. Or render from a running preview server and copy both PNGs to a dev build:
  python3 scripts/site/render_figure.py --url http://127.0.0.1:8084/ --out docs --copy-to ../../.local/dev_site
"""
from __future__ import annotations

import argparse
import base64
import functools
import glob
import http.server
import json
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

SPECS = [
    # (viewport_w, viewport_h, filename, scale) -> #chart bounding box is 740x690 and 430x520
    (764, 740, "fig_porwell_logos.png", 2.0),
    (454, 560, "fig_porwell_logos.thumb.png", 1.5),
]


def find_chromium() -> str:
    env = os.environ.get("CHROMIUM")
    if env and Path(env).exists():
        return env
    for name in ("chromium", "chromium-browser", "google-chrome"):
        found = shutil.which(name)
        if found:
            return found
    nix_hits = sorted(glob.glob("/nix/store/*-chromium-*/bin/chromium"))
    if nix_hits:
        return nix_hits[-1]
    raise FileNotFoundError("No chromium binary found; set CHROMIUM=/path/to/chromium")


class MinimalWS:
    def __init__(self, ws_url: str) -> None:
        assert ws_url.startswith("ws://")
        host_port, path = ws_url[5:].split("/", 1)
        host, port_s = host_port.split(":")
        self.sock = socket.create_connection((host, int(port_s)), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET /{path} HTTP/1.1\r\n"
            f"Host: {host_port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.sock.recv(4096)
        assert b" 101 " in buf, buf[:200]
        self.extra = buf.split(b"\r\n\r\n", 1)[1]
        self.seq = 0

    def _read_exact(self, n: int) -> bytes:
        while len(self.extra) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError("WS closed")
            self.extra += chunk
        out, self.extra = self.extra[:n], self.extra[n:]
        return out

    def send_text(self, s: str) -> None:
        payload = s.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        L = len(payload)
        if L < 126:
            header.append(0x80 | L)
        elif L < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", L))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", L))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def recv_frame(self) -> dict:
        while True:
            b1, b2 = self._read_exact(2)
            op = b1 & 0x0F
            L = b2 & 0x7F
            if L == 126:
                L = struct.unpack("!H", self._read_exact(2))[0]
            elif L == 127:
                L = struct.unpack("!Q", self._read_exact(8))[0]
            if b2 & 0x80:
                mask = self._read_exact(4)
                raw = bytes(b ^ mask[i % 4] for i, b in enumerate(self._read_exact(L)))
            else:
                raw = self._read_exact(L)
            if op == 8:
                raise EOFError("WS close")
            if op == 9:
                self.sock.sendall(bytes([0x8A, 0]))
                continue
            if op == 1:
                return json.loads(raw.decode("utf-8"))

    def call(self, method: str, params: dict | None = None) -> dict:
        self.seq += 1
        cid = self.seq
        self.send_text(json.dumps({"id": cid, "method": method, "params": params or {}}))
        while True:
            msg = self.recv_frame()
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method} error: {msg['error']}")
                return msg.get("result") or {}

    def close(self) -> None:
        try:
            self.sock.close()
        except Exception:
            pass


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def png_size(path: Path) -> tuple[int, int]:
    hdr = path.read_bytes()[:24]
    assert hdr[:8] == b"\x89PNG\r\n\x1a\n", f"Not a PNG: {path}"
    return struct.unpack("!II", hdr[16:24])


def connect_page(cdp_port: int) -> MinimalWS:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    last_err = None
    for _ in range(50):
        try:
            with opener.open(f"http://127.0.0.1:{cdp_port}/json", timeout=2) as resp:
                tabs = json.loads(resp.read().decode("utf-8"))
            for t in tabs:
                if t.get("type") == "page" and t.get("webSocketDebuggerUrl"):
                    return MinimalWS(t["webSocketDebuggerUrl"])
        except Exception as e:
            last_err = repr(e)
            time.sleep(0.15)
    raise RuntimeError(f"Could not connect to Chromium CDP on port {cdp_port}: {last_err}")


def eval_js(ws: MinimalWS, expr: str):
    res = ws.call("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True})
    if "exceptionDetails" in res:
        raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
    return res.get("result", {}).get("value")


def start_static_server(docs_dir: Path) -> tuple[http.server.ThreadingHTTPServer, str]:
    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def end_headers(self) -> None:
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, fmt: str, *args) -> None:
            pass

    handler = functools.partial(QuietHandler, directory=str(docs_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{port}/"


def render_figures(url: str, out_dir: Path, copy_to: list[Path]) -> list[Path]:
    chromium = find_chromium()
    cdp_port = free_port()
    user_dir = Path(tempfile.mkdtemp(prefix="chromium_render_fig_"))
    proc = subprocess.Popen(
        [
            chromium,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--hide-scrollbars",
            f"--user-data-dir={user_dir}",
            f"--remote-debugging-port={cdp_port}",
            "--remote-allow-origins=*",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    written: list[Path] = []
    try:
        base_url = url.rstrip("/") + "/?chart=1"
        for width, height, filename, scale in SPECS:
            ws = connect_page(cdp_port)
            try:
                ws.call("Page.enable")
                ws.call("Runtime.enable")
                ws.call(
                    "Emulation.setDeviceMetricsOverride",
                    {
                        "width": width,
                        "height": height,
                        "deviceScaleFactor": scale,
                        "mobile": width <= 600,
                    },
                )
                ws.call("Page.navigate", {"url": base_url})
                for _ in range(60):
                    n = eval_js(ws, "document.querySelectorAll('#chart g[data-model]').length")
                    if n and n >= 20:
                        break
                    time.sleep(0.15)
                time.sleep(0.8)
                rect = eval_js(
                    ws,
                    """(() => {
                        const r = document.querySelector('#chart').getBoundingClientRect();
                        return {x: r.left, y: r.top, w: r.width, h: r.height};
                    })()""",
                )
                res = ws.call(
                    "Page.captureScreenshot",
                    {
                        "format": "png",
                        "fromSurface": True,
                        "captureBeyondViewport": True,
                        "clip": {
                            "x": max(0, rect["x"]),
                            "y": max(0, rect["y"]),
                            "width": max(1, rect["w"]),
                            "height": max(1, rect["h"]),
                            "scale": 1.0,
                        },
                    },
                )
                out_path = out_dir / filename
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_bytes(base64.b64decode(res["data"]))
                px_w, px_h = png_size(out_path)
                print(
                    f"Wrote {out_path} (css {rect['w']:.0f}x{rect['h']:.0f} @{scale:g}x -> {px_w}x{px_h}px)"
                )
                written.append(out_path)
                for dst_dir in copy_to:
                    dst = dst_dir / filename
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(out_path, dst)
                    print(f"Copied -> {dst}")
            finally:
                ws.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        shutil.rmtree(user_dir, ignore_errors=True)
    return written


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--docs", type=Path, default=Path("docs"), help="Docs directory to serve when --url is omitted")
    ap.add_argument("--url", type=str, default=None, help="Existing server URL (e.g. http://127.0.0.1:8084/)")
    ap.add_argument("--out", type=Path, default=None, help="Output directory (defaults to --docs)")
    ap.add_argument("--copy-to", type=Path, action="append", default=[], help="Extra directory to copy both PNGs into")
    args = ap.parse_args()

    out_dir = args.out or args.docs
    server = None
    try:
        if args.url:
            url = args.url
        else:
            server, url = start_static_server(args.docs.resolve())
        render_figures(url, out_dir, args.copy_to)
    finally:
        if server is not None:
            server.shutdown()


if __name__ == "__main__":
    main()
