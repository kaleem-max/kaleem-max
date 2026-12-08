"""Render assets/src/banner.html to assets/banner.png (2560x640, transparent outer corners).

Uses an already-installed Chromium browser (Microsoft Edge or Google Chrome) over
local DevTools Protocol so web fonts (Inter and Noto Nastaliq Urdu) finish loading
via document.fonts.ready before capture. Standard library only; zero extra installs.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

WIDTH = 2560
HEIGHT = 640
MAX_BYTES = 400 * 1024

def _browser_candidates() -> list[str]:
    pf = os.environ.get("PROGRAMFILES", "")
    pf86 = os.environ.get("PROGRAMFILES(X86)", "")
    candidates = [os.environ.get("BANNER_BROWSER", "")]
    for root in (pf86, pf):
        if root:
            candidates.append(str(Path(root) / "Microsoft" / "Edge" / "Application" / "msedge.exe"))
            candidates.append(str(Path(root) / "Google" / "Chrome" / "Application" / "chrome.exe"))
    for name in ("msedge", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            candidates.append(found)
    return candidates


def _find_browser() -> str:
    for candidate in _browser_candidates():
        if candidate and Path(candidate).is_file():
            return candidate
    raise FileNotFoundError(
        "No Edge/Chrome/Chromium binary found. Set BANNER_BROWSER or install Edge/Chrome."
    )


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class _MiniCDP:
    """Minimal RFC 6455 WebSocket client for local Chrome DevTools Protocol."""

    def __init__(self, ws_url: str, timeout: float = 30.0) -> None:
        parsed = urllib.parse.urlparse(ws_url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        path = parsed.path + (f"?{parsed.query}" if parsed.query else "")

        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)
        self._buf = bytearray()
        self._msg_id = 0

        key = base64.b64encode(os.urandom(16)).decode("ascii")
        handshake = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(handshake.encode("ascii"))

        header_end = b"\r\n\r\n"
        while header_end not in self._buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("CDP socket closed during WebSocket handshake.")
            self._buf.extend(chunk)

        idx = self._buf.index(header_end)
        resp_headers = bytes(self._buf[:idx]).decode("latin1")
        del self._buf[: idx + len(header_end)]
        if "101" not in resp_headers.splitlines()[0]:
            raise RuntimeError(f"Unexpected WebSocket upgrade response: {resp_headers}")

        expected = base64.b64encode(
            hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()
        ).decode("ascii")
        if expected not in resp_headers:
            raise RuntimeError("WebSocket Sec-WebSocket-Accept verification failed.")

    def _recv_exact(self, n: int) -> bytes:
        while len(self._buf) < n:
            chunk = self.sock.recv(max(4096, n - len(self._buf)))
            if not chunk:
                raise RuntimeError("CDP socket closed unexpectedly.")
            self._buf.extend(chunk)
        out = bytes(self._buf[:n])
        del self._buf[:n]
        return out

    def _send_text(self, payload: str) -> None:
        data = payload.encode("utf-8")
        mask = os.urandom(4)
        length = len(data)
        header = bytearray([0x81])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(header) + masked)

    def _recv_frame(self) -> dict[str, Any]:
        chunks = bytearray()
        while True:
            b1, b2 = self._recv_exact(2)
            fin = bool(b1 & 0x80)
            opcode = b1 & 0x0F
            masked = bool(b2 & 0x80)
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            mask_key = self._recv_exact(4) if masked else b""
            payload = self._recv_exact(length)
            if masked:
                payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))
            if opcode == 0x8:
                raise RuntimeError("CDP WebSocket closed by browser.")
            if opcode == 0x9:
                # Reply to ping with pong.
                self.sock.sendall(bytes([0x8A, 0x80]) + os.urandom(4))
                continue
            chunks.extend(payload)
            if fin:
                return json.loads(chunks.decode("utf-8"))

    def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._msg_id += 1
        req_id = self._msg_id
        body: dict[str, Any] = {"id": req_id, "method": method}
        if params is not None:
            body["params"] = params
        self._send_text(json.dumps(body))
        while True:
            msg = self._recv_frame()
            if msg.get("id") == req_id:
                if "error" in msg:
                    raise RuntimeError(f"CDP error for {method}: {msg['error']}")
                return msg.get("result", {})

    def wait_for_event(self, event_name: str, timeout: float = 20.0) -> dict[str, Any]:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            msg = self._recv_frame()
            if msg.get("method") == event_name:
                return msg.get("params", {})
        raise TimeoutError(f"Timed out waiting for CDP event {event_name}.")

    def close(self) -> None:
        try:
            self.sock.close()
        except Exception:
            pass


def _wait_for_page_ws(port: int, timeout: float = 15.0) -> str:
    deadline = time.monotonic() + timeout
    url = f"http://127.0.0.1:{port}/json/list"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                targets = json.loads(resp.read().decode("utf-8"))
            for target in targets:
                if target.get("type") == "page" and target.get("webSocketDebuggerUrl"):
                    return str(target["webSocketDebuggerUrl"])
        except Exception:
            time.sleep(0.2)
    raise TimeoutError("Timed out waiting for headless browser DevTools endpoint.")


def _png_dimensions(png_bytes: bytes) -> tuple[int, int]:
    if png_bytes[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Rendered output is not a valid PNG file.")
    width, height = struct.unpack(">II", png_bytes[16:24])
    return int(width), int(height)


def build_banner(html_path: Path, out_path: Path) -> dict[str, Any]:
    browser = _find_browser()
    port = _find_free_port()
    html_url = html_path.resolve().as_uri()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Place browser profile inside the repo parent's temp folder so nothing touches C:.
    tmp_root = out_path.resolve().parent.parent
    profile_dir = Path(tempfile.mkdtemp(prefix=".banner_browser_", dir=tmp_root))

    proc = subprocess.Popen(
        [
            browser,
            "--headless=new",
            f"--remote-debugging-port={port}",
            f"--user-data-dir={profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-gpu",
            "--disable-extensions",
            "--hide-scrollbars",
            f"--window-size={WIDTH},{HEIGHT}",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cdp: _MiniCDP | None = None
    try:
        ws_url = _wait_for_page_ws(port)
        cdp = _MiniCDP(ws_url, timeout=30.0)
        cdp.call("Page.enable")
        cdp.call(
            "Emulation.setDeviceMetricsOverride",
            {
                "width": WIDTH,
                "height": HEIGHT,
                "deviceScaleFactor": 1,
                "mobile": False,
            },
        )
        cdp.call(
            "Emulation.setDefaultBackgroundColorOverride",
            {"color": {"r": 0, "g": 0, "b": 0, "a": 0}},
        )

        cdp.call("Page.navigate", {"url": html_url})
        cdp.wait_for_event("Page.loadEventFired", timeout=20.0)

        # Wait strictly for Inter and Noto Nastaliq Urdu fonts to load before screenshotting.
        font_eval = cdp.call(
            "Runtime.evaluate",
            {
                "expression": (
                    "(async () => {"
                    "  await document.fonts.ready;"
                    "  await Promise.all(["
                    "    document.fonts.load('600 92px Inter'),"
                    "    document.fonts.load('400 38px Inter'),"
                    "    document.fonts.load('600 164px \"Noto Nastaliq Urdu\"', '\u0642\u0644\u0645')"
                    "  ]);"
                    "  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));"
                    "  const loaded = [...document.fonts]"
                    "    .filter(f => f.status === 'loaded')"
                    "    .map(f => f.family.replace(/\"/g, '') + ':' + f.weight);"
                    "  return JSON.stringify([...new Set(loaded)]);"
                    "})()"
                ),
                "awaitPromise": True,
                "returnByValue": True,
            },
        )
        loaded_fonts = json.loads(font_eval["result"]["value"])

        shot = cdp.call(
            "Page.captureScreenshot",
            {
                "format": "png",
                "omitBackground": True,
                "clip": {"x": 0, "y": 0, "width": WIDTH, "height": HEIGHT, "scale": 1},
            },
        )
        png_bytes = base64.b64decode(shot["data"])
        w, h = _png_dimensions(png_bytes)
        if (w, h) != (WIDTH, HEIGHT):
            raise RuntimeError(f"Expected {WIDTH}x{HEIGHT} PNG, got {w}x{h}.")
        if len(png_bytes) > MAX_BYTES:
            raise RuntimeError(
                f"Rendered banner is {len(png_bytes)} bytes, exceeding {MAX_BYTES} byte limit."
            )

        out_path.write_bytes(png_bytes)
        return {
            "output": out_path.name,
            "width": w,
            "height": h,
            "size_bytes": len(png_bytes),
            "size_kb": round(len(png_bytes) / 1024.0, 2),
            "loaded_fonts": loaded_fonts,
            "browser": Path(browser).name,
        }
    finally:
        if cdp is not None:
            cdp.close()
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(profile_dir, ignore_errors=True)


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    html_path = repo_root / "assets" / "src" / "banner.html"
    out_path = repo_root / "assets" / "banner.png"
    info = build_banner(html_path, out_path)
    print(json.dumps(info, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
