"""Spike S1 (disposable, not shipped): does a sandboxed frame get the session cookie for its own assets?

Frames a session-protected album (stylesheet, image, sub-page, and a script that fetches its own
asset) under three sandbox settings and records what the browser actually did, per request.

Run:  uv run --no-sync python spikes/s1_sandbox_cookies.py
"""

from __future__ import annotations

import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from tto.app import create_app
from tto.config import Gate, Registry, Settings, Tag
from tto.replay import ReplayGuard

UID = "04AABBCCDDEEFF"
CMAC = "0011223344556677"

ALBUM_INDEX = """<!doctype html><title>album</title>
<link rel="stylesheet" href="style.css">
<h1 id="h">Album</h1><img id="img" src="photo.svg" width="40" height="40">
<a id="next" href="sub/">next</a>
<script>
fetch("photo.svg").then(r => { document.title = "fetch:" + r.status; }).catch(() => { document.title = "fetch:error"; });
</script>"""
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><rect width="40" height="40" fill="red"/></svg>'

MODES = {
    "strict": "allow-scripts allow-popups",
    "same-origin+scripts": "allow-scripts allow-popups allow-same-origin",
    "same-origin, no scripts": "allow-same-origin",
}


class FakeValidator:
    def validate(self, uid, counter, cmac):
        return "valid" if cmac == CMAC else "invalid"


def build(tmp: Path):
    album = tmp / "album"
    (album / "sub").mkdir(parents=True)
    (album / "index.html").write_text(ALBUM_INDEX)
    (album / "style.css").write_text("h1{color:rgb(1,2,3)}")
    (album / "photo.svg").write_text(SVG)
    (album / "sub" / "index.html").write_text("<!doctype html><title>sub</title><h1>sub page</h1>")
    registry = Registry(gates={"album": Gate("album", album.resolve(), 3600)}, tags={UID: Tag(UID, "album", None)})
    settings = Settings(tmp / "g.yaml", "k" * 40, "http://v", False, str(tmp / "r.db"), False)
    app = create_app(settings=settings, registry=registry, validator=FakeValidator(), replay=ReplayGuard(tmp / "r.db"))
    log: list[tuple[str, str, int]] = []

    @app.after_request
    def record(resp):  # noqa: ANN001
        from flask import request

        if request.path.startswith("/g/album/") and not request.path.startswith("/g/album/api"):
            log.append((request.path, "cookie" if request.cookies else "no-cookie", resp.status_code))
        return resp

    @app.get("/spike/<mode>")
    def host(mode: str):
        from flask import Response, request

        sandbox = MODES[request.args.get("m", "strict")]
        return Response(
            f'<!doctype html><title>host</title><iframe id="f" name="f" sandbox="{sandbox}" src="/g/album/"></iframe>',
            mimetype="text/html",
        )

    return app, log


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        app, log = build(Path(td))
        server = make_server("127.0.0.1", 0, app, threaded=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for n, (name, sandbox) in enumerate(MODES.items()):
                ctx = browser.new_context()
                page = ctx.new_page()
                page.goto(base + "/spike/x?m=" + name_key(name))
                # Open the session the way the gate page will: POST the tap to the exchange.
                r = page.request.post(
                    f"{base}/g/album/api/exchange", data={"uid": UID, "ctr": str(n + 1), "cmac": CMAC}
                )
                assert r.status == 200, r.status
                log.clear()
                page.goto(base + "/spike/x?m=" + name_key(name))
                page.wait_for_timeout(800)
                frame = page.frame(name="f")
                result = {"sandbox": sandbox}
                result["requests"] = list(log)
                if frame is not None:
                    result["frame_title"] = frame.title()
                    result["css_applied"] = frame.evaluate(
                        "getComputedStyle(document.getElementById('h')).color"
                    ) if frame.query_selector("#h") else None
                    result["img_loaded"] = frame.evaluate(
                        "document.getElementById('img') ? document.getElementById('img').naturalWidth > 0 : null"
                    ) if frame.query_selector("#img") else None
                    log.clear()
                    link = frame.query_selector("#next")
                    if link:
                        link.click()
                        page.wait_for_timeout(500)
                        result["subpage_text"] = frame.inner_text("body")[:40]
                        result["subpage_requests"] = list(log)
                print(f"\n== {name}")
                for k, v in result.items():
                    print(f"  {k}: {v}")
                ctx.close()
            browser.close()
        server.shutdown()


def name_key(name: str) -> str:
    return name.replace(" ", "%20").replace("+", "%2B")


if __name__ == "__main__":
    main()
