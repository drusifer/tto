"""The gate page shell: one fixed template for every gate.

The shell is public and identical for every visitor. Owner text (title, failure text) is
HTML-escaped here; nothing else varies. No inline script or style: the page's CSP forbids both.
"""

from __future__ import annotations

from html import escape

from .config import Gate

SHELL_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; "
    "connect-src 'self'; frame-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)

_SHELL = """<!doctype html>
<html lang="en" data-gate="{gate}" data-state="inactive" data-base="/g/{gate}/" data-fail-text="{fail_text}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{title}</title>
<link rel="stylesheet" href="/_tto/shell/base.css">
<link rel="stylesheet" href="/_tto/themes/{theme}/theme.css">
<script src="/_tto/shell/gate.js" defer></script>
</head>
<body>
<div class="gate-stage">
<div class="gate-scene">
<div class="gate-tile"></div>
<button class="gate-target" type="button" aria-disabled="true">Open</button>
</div>
<h1 class="gate-title" data-default-title="{title}">{title}</h1>
<p class="gate-status" role="status"></p>
</div>
<section class="gate-content" aria-label="Your gift">
<iframe class="gate-frame" title="Your gift" sandbox="allow-scripts allow-same-origin allow-popups"></iframe>
</section>
<noscript><p class="gate-noscript">This page needs JavaScript to open.</p></noscript>
</body>
</html>
"""


def render_shell(gate: Gate) -> str:
    """Names are regex-checked at startup (a-z, 0-9, '-'); owner text is escaped for text and attributes."""
    return _SHELL.format(
        gate=escape(gate.name, quote=True),
        theme=escape(gate.theme, quote=True),
        title=escape(gate.title, quote=True),
        fail_text=escape(gate.fail_text or "", quote=True),
    )
