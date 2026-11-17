# Writing a tto theme

Every gate uses the same page. A **theme** is one folder holding a stylesheet named `theme.css` plus any images or fonts it needs. A gate picks its theme with `theme: <folder name>` in `gates.yaml`; several gates can share one. This guide lists everything a theme can style. The packaged `keepsake` theme (`src/tto/themes/keepsake/`) uses every part and is the best example to copy.

## Where themes live

- Packaged themes ship with tto: `plain` (the default) and `keepsake`.
- Your own themes go in a folder named by `TTO_THEMES_DIR`, one subfolder per theme: `$TTO_THEMES_DIR/<name>/theme.css`. A theme there wins over a packaged theme of the same name.
- A theme name is 1 to 40 characters from `a-z`, `0-9` and `-`. A missing folder or missing `theme.css` stops tto at startup with a message naming the theme.
- Only themes that some gate uses are served, at `/_tto/themes/<name>/<file>`.

## The rules

1. **The page loads `base.css` first and your `theme.css` after it.** Anything in `base.css` can be overridden.
2. **A theme loads images and fonts only from its own folder.** The page's security policy allows only same-site sources, so a reference to another website is blocked by the browser, and tto's own tests reject packaged themes that try. Refer to files by a path relative to `theme.css` (`url("paper.svg")`). No `@import`.
3. **No scripts.** A theme is CSS only. Inline `style` attributes and `<style>` tags are blocked by the policy.
4. **Keep the target usable.** Keep text readable against its background, keep the `:focus-visible` outline on `.gate-target`, and keep a version of every animation that respects `prefers-reduced-motion` (the base styles already shorten the fade and open times; if you add your own animation, switch it off inside `@media (prefers-reduced-motion: reduce)`).
5. The page never depends on color alone: the status line says every change in words.

## What a theme can style

The page is this tree (class names are the hooks):

```
html[data-gate][data-state]
└─ .gate-stage            full-page layout
   ├─ .gate-scene         background layer: goes from grayscale to color
   │  ├─ .gate-tile       the picture or card in the middle
   │  └─ .gate-target     the open button
   ├─ .gate-title         the heading; shows the failure text in red when a tap fails
   └─ .gate-status        a short sentence that screen readers announce
.gate-content             full-screen layer that holds the gift once opened
└─ .gate-frame            the frame the gift is shown in (the gift's own page styles itself)
```

| Hook | Element | Notes |
|---|---|---|
| `.gate-stage` | wrapper | Layout only. Do not put a filter on it. |
| `.gate-scene` | background layer | Put the page background here. The grayscale filter and its fade are on this element. |
| `.gate-tile` | picture or card | Size, image, border, shadow, rotation. |
| `.gate-target` | button | The open target. It stays focusable while inactive and has `aria-disabled="true"` then. Style the inactive look with `.gate-target[aria-disabled="true"]`. |
| `.gate-title` | heading | Font, size, position. Its text is the gate's configured title. |
| `.gate-status` | paragraph | `role="status"`. Its words are written by the page; style them, do not hide them. |
| `.gate-content` | layer | Background behind the frame while it loads. |
| `.gate-frame` | iframe | Normally left alone. |

## States

The page sets `data-state` on the `<html>` element. Select on it: `html[data-state="active"] .gate-target { ... }`.

| State | Meaning | What the base styles do |
|---|---|---|
| `inactive` | The start: no valid tap yet. | Scene and title in grayscale, target dimmed and inactive. |
| `validating` | A tap is being checked. | Same as `inactive`; the status says it is checking. |
| `active` | The tap was valid; the gift is ready. | Scene and title fade to color; target becomes active. |
| `opening` | The target was pressed; the gift is loading. | Scene and title fade out, gift layer fades in. |
| `open` | The gift is showing. | Gift layer fully visible. |
| `failed` | The tap was not valid. | Title shows the gate's failure text (if any) in `--tto-fail-color`, then fades; the scene stays gray. Then returns to `inactive`. |
| `unavailable` | The tag check could not be reached. | Scene stays gray; the status asks the visitor to tap again (the tap is dropped from the address bar: a timeout may have used its counter). Then returns to `inactive`. |

## Custom properties

Set these on `:root` in `theme.css` for the common changes, or override the rules directly for more.

| Property | Default | Controls |
|---|---|---|
| `--tto-fade` | `1s` | Grayscale to color. |
| `--tto-open` | `0.6s` | Active to open. |
| `--tto-fail` | `2.5s` | How long the failure text is shown. |
| `--tto-fail-color` | `#c62828` | The failure text color. |
| `--tto-bg` | `#ece6d8` | Page background color. |
| `--tto-ink` | `#2b2b2b` | Text color. |
| `--tto-tile-bg` | `#fffdf7` | Tile background. |
| `--tto-target-bg` | `#2b2b2b` | Target background. |
| `--tto-target-ink` | `#fffdf7` | Target text color. |
| `--tto-focus` | `#1a5fb4` | Color of the keyboard focus outline. |

The scripts read `--tto-fade`-style timings from the page (`--tto-open` and `--tto-fail`), so changing them also changes how long the page waits.

## A minimal theme

```css
/* $TTO_THEMES_DIR/midnight/theme.css */
:root { --tto-bg: #0f1b2d; --tto-ink: #e8eefc; --tto-tile-bg: #16263f; --tto-fail-color: #ff8a80; }
.gate-title { font-size: 2rem; }
html[data-state="active"] .gate-tile { box-shadow: 0 0 2rem #5aa0ff; }
```

Then set `theme: midnight` on the gate and restart tto.

## Checking your theme

Run `make demo` and open a gate's valid link, then its altered link, then press the target. Check each state in the table above, with the keyboard only, and once with your system set to reduce motion.
