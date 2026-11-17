// tto gate page script. One state machine for every gate; themes only restyle it.
//
// html[data-state]:  inactive -> validating -> active -> opening -> open
//                    validating -> failed -> inactive          (bad tap)
//                    validating -> unavailable -> inactive     (tag check down)
//
// Everything shown is set as plain text or as an attribute; the script never builds markup or evaluates text.
(() => {
  "use strict";

  const root = document.documentElement;
  const base = root.dataset.base; // "/g/<gate>/", rendered by the server
  const failText = root.dataset.failText || "";
  const title = document.querySelector(".gate-title");
  const target = document.querySelector(".gate-target");
  const status = document.querySelector(".gate-status");
  const frame = document.querySelector(".gate-frame");
  const defaultTitle = title.dataset.defaultTitle || title.textContent;

  const WORDS = {
    validating: "Checking your keepsake…",
    active: "Unlocked. Press Open to see your gift.",
    opening: "Opening…",
    open: "Your gift is open.",
    failed: "That didn’t work. Tap your keepsake again.",
    unavailable: "We couldn’t check your keepsake just now. Tap it again.",
    hint: "Tap your keepsake to the back of your phone to unlock this.",
    ended: "Your visit ended. Tap your keepsake again.",
  };

  let state = "";
  let timer = 0;

  function setState(next, words) {
    state = next;
    root.dataset.state = next;
    target.setAttribute("aria-disabled", next === "active" ? "false" : "true");
    if (words !== undefined) {
      status.textContent = words;
    }
  }

  // Seconds in a CSS time value such as "0.6s" or "300ms"; a fallback if the theme set something odd.
  function seconds(value, fallback) {
    const text = String(value || "").trim();
    const n = parseFloat(text);
    if (Number.isNaN(n)) {
      return fallback;
    }
    return text.endsWith("ms") ? n / 1000 : n;
  }

  function cssSeconds(name, fallback) {
    return seconds(getComputedStyle(root).getPropertyValue(name), fallback);
  }

  function stripTapFromAddressBar() {
    if (location.search) {
      history.replaceState(null, "", location.pathname);
    }
  }

  function tapFromAddressBar() {
    const q = new URLSearchParams(location.search);
    const uid = q.get("uid");
    const ctr = q.get("ctr");
    const cmac = q.get("cmac");
    return uid && ctr && cmac ? { uid, ctr, cmac } : null;
  }

  async function sessionActive() {
    try {
      const r = await fetch(base + "api/session", { credentials: "same-origin", cache: "no-store" });
      if (!r.ok) {
        return false;
      }
      const body = await r.json();
      return body.active === true;
    } catch (_err) {
      return false;
    }
  }

  async function exchange(tap) {
    try {
      const r = await fetch(base + "api/exchange", {
        method: "POST",
        credentials: "same-origin",
        cache: "no-store",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(tap),
      });
      if (r.status === 200) {
        return "ok";
      }
      return r.status === 401 ? "refused" : "unavailable";
    } catch (_err) {
      return "unavailable";
    }
  }

  function backToStart() {
    window.clearTimeout(timer);
    title.textContent = defaultTitle;
    setState("inactive");
  }

  // Bad tap: failure text (if the gate has one) in the title in red, fading; then back to the start.
  function showFailure() {
    setState("failed", WORDS.failed);
    if (failText) {
      title.textContent = failText;
    }
    let finished = false;
    const finish = () => {
      if (finished) {
        return;
      }
      finished = true;
      title.removeEventListener("animationend", finish);
      backToStart();
    };
    title.addEventListener("animationend", finish);
    // A theme or a reduced-motion setting may remove the animation: never get stuck.
    const wait = cssSeconds("--tto-fail", 2.5) * 1000 + 500;
    timer = window.setTimeout(finish, wait);
  }

  function showUnavailable() {
    setState("unavailable", WORDS.unavailable);
    timer = window.setTimeout(backToStart, cssSeconds("--tto-fail", 2.5) * 1000);
  }

  async function open() {
    if (state !== "active") {
      if (state === "inactive") {
        status.textContent = WORDS.hint;
      }
      return;
    }
    // The session may have ended while the page sat there: check before asking for the content.
    if (!(await sessionActive())) {
      setState("inactive", WORDS.ended);
      return;
    }
    setState("opening", WORDS.opening);
    const openMs = cssSeconds("--tto-open", 0.6) * 1000;
    const loaded = new Promise((resolve) => frame.addEventListener("load", resolve, { once: true }));
    frame.src = base + "content/";
    await loaded;
    await new Promise((resolve) => window.setTimeout(resolve, openMs));
    setState("open", WORDS.open);
    frame.focus();
  }

  async function boot() {
    if (await sessionActive()) {
      stripTapFromAddressBar();
      setState("active", WORDS.active);
      return;
    }
    const tap = tapFromAddressBar();
    if (!tap) {
      setState("inactive");
      return;
    }
    setState("validating", WORDS.validating);
    const result = await exchange(tap);
    if (result === "ok") {
      stripTapFromAddressBar();
      setState("active", WORDS.active);
    } else if (result === "refused") {
      stripTapFromAddressBar();
      showFailure();
    } else {
      // Timed out or down: the validator may have recorded this counter after we gave up, so sending the same
      // tap again could be refused. Drop it from the address bar; the visitor taps again for a fresh counter.
      stripTapFromAddressBar();
      showUnavailable();
    }
  }

  target.addEventListener("click", open);
  boot();
})();
