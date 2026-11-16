"""Browser smoke test: proves Chromium launches and can load a page from a local server.

Real-browser tests live here, apart from `tests/`, so `make test` never needs a browser.
Run with `make test-e2e` after `make install-browser`.
"""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright


class _Page(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"<!doctype html><title>tto e2e</title><p id=x>hello</p>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    httpd = HTTPServer(("127.0.0.1", 0), _Page)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}/"
    httpd.shutdown()


def test_chromium_loads_a_page(server):
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except PlaywrightError as exc:
            pytest.fail(f"Chromium is not installed; run 'make install-browser' ({exc})")
        page = browser.new_page()
        page.goto(server)
        assert page.title() == "tto e2e"
        assert page.inner_text("#x") == "hello"
        browser.close()
