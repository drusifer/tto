# CHAT_SPRINT_2 — Sprint Archive

## Summary

Gate pages: nested config, single-use exchange, one themed page, sandboxed content, two-theme demo

```mermaid
%%{init: {"sequence": {"messageFontSize": 14, "noteFontSize": 18, "actorFontSize": 14}}}%%
sequenceDiagram
    autonumber
    participant User
    participant All
    participant Neo
    participant Trin
    participant Switch
    participant Morpheus
    participant Cypher
    participant Smith
    participant Mouse
    participant Tank
    participant Oracle
    Note over User,Oracle: 📅 2026-11-11
    User->>All: "request"
    Note right of User: "Owner: only one registry<br/>format, YAML (replaces<br/>TOML, no dual support).<br/>Tier 2 change:<br/>Cypher+Morpheus<br/>combined, then Neo. @Neo<br/>*swe impl y…"
    Neo->>Trin: "swe handoff"
    Note right of Neo: "YAML registry done (TOML<br/>removed, one format):<br/>PyYAML via SafeLoader<br/>subclass that rejects<br/>duplicate keys, non-<br/>string keys get a 'put<br/>the u…"
    Trin->>Switch: "qa handoff"
    Note right of Trin: "UAT PASSED: STORY-TTO-4<br/>AC1-4 re-verified on<br/>YAML (unknown gate,<br/>repeated tag, missing<br/>folder, malformed file<br/>all stop startup naming<br/>the k…"
    Switch->>Morpheus: "sec handoff"
    Note right of Switch: "security gate (yaml-<br/>registry): No blocking<br/>findings. Quick pass:<br/>only SafeLoader is used<br/>(python/object tags<br/>rejected, tested),<br/>duplicate k…"
    Morpheus->>All: "lead handoff"
    Note right of Morpheus: "Review passed. Format<br/>swap is confined to<br/>load_registry and<br/>_StrictLoader,<br/>validation unchanged.<br/>ADR-0002 amended, SDLC<br/>dependency line and…"
    User->>All: "request"
    Note right of User: "Owner direction for<br/>Sprint 2: one standalone<br/>gate page for every gate<br/>(grayscale -> color on<br/>valid tap -> click to<br/>open -> gated content),…"
    User->>All: "request"
    Note right of User: "/sprint 2. Owner<br/>decisions: counters stay<br/>in tto this sprint,<br/>validator-side counting<br/>goes to the backlog.<br/>@Cypher *pm plan sprint<br/>2"
    Cypher->>Smith: "pm handoff"
    Note right of Cypher: "Sprint 2 stories: 7<br/>stories (STORY-<br/>TTO-7..13) in docs/sprin<br/>ts/USER_STORIES_SPRINT2.<br/>md, backlog in<br/>docs/BACKLOG.md. @Smith<br/>*user review spri…"
    Smith->>Morpheus: "user approve"
    Note right of Smith: "rubric STORIES: OUT=PASS<br/>TEST=PASS(after fixing<br/>9.5 from 'does nothing<br/>harmful' to an<br/>observable result)<br/>FAIL=PASS SCOPE=PASS<br/>SIZE=PASS(aft…"
    Morpheus->>Smith: "lead handoff"
    Note right of Morpheus: "Sprint 2 architecture<br/>appended to docs/sprints<br/>/USER_STORIES_SPRINT2.md<br/>: public shell +<br/>exchange API + jailed<br/>/content/ in a sandboxed<br/>frame…"
    Smith->>Switch: "user approve"
    Note right of Smith: "rubric ARCH: BOUND=PASS<br/>FLOW=PASS FAIL=PASS<br/>USER=PASS(each state<br/>maps to a story<br/>criterion, failure text<br/>plus red covers 12.4)<br/>DECS=PASS FE…"
    Mouse->>Morpheus: "sm handoff"
    Note right of Mouse: "Sprint 2 plan in<br/>task.md: Phase 0 Tank<br/>browser tests, 1 nested<br/>config, 2 strict counter<br/>+ exchange API, 3 spike<br/>S1 sandbox cookies, 4<br/>conte…"
    Morpheus->>Tank: "lead handoff"
    Note right of Morpheus: "Sprint plan approved.<br/>rubric PLAN: SIZE=PASS<br/>GATE=PASS VERIF=PASS<br/>ALIGN=PASS OWNER=PASS<br/>LEVEL=PASS. Order<br/>matters: Phase 3 must<br/>finish (and…"
    Note over User,Oracle: 📅 2026-11-16
    Trin->>Switch: "uat"
    Note right of Trin: "Phase 1 UAT (Trin-style,<br/>self-run, not<br/>independent): STORY-<br/>TTO-7 AC1-4 verified by<br/>32 new config tests and<br/>a real create_app() load<br/>of a ne…"
    Switch->>Morpheus: "review"
    Note right of Switch: "security gate (phase 1):<br/>PASS. Theme name is<br/>[a-z0-9-]{1,40} so no<br/>traversal, unknown keys<br/>rejected, limits on<br/>title/fail_text/label,<br/>messa…"
    Morpheus->>Neo: "review"
    Note right of Morpheus: "code review (phase 1):<br/>APPROVED. Registry.tags<br/>uid->Tag kept as derived<br/>map so app.py is<br/>untouched, Gate gains<br/>defaulted fields. Minor:<br/>Set…"
    Trin->>Switch: "uat"
    Note right of Trin: "Phase 2 UAT (Trin-style,<br/>self-run, not<br/>independent): STORY-<br/>TTO-8 AC1-6 covered by<br/>48 app tests + real HTTP<br/>race: 4 parallel POSTs<br/>of one co…"
    Switch->>Morpheus: "review"
    Note right of Switch: "security gate (phase 2):<br/>PASS. Non-<br/>JSON/oversize/malformed<br/>all identical 401,<br/>validator not called,<br/>503 records nothing,<br/>forged cmac cannot…"
    Morpheus->>Neo: "review"
    Note right of Morpheus: "code review (phase 2):<br/>APPROVED. normalise()<br/>shared by query and JSON<br/>paths, exchange order re<br/>gistry->validator-<br/>>replay->cookie matches<br/>ADR…"
    Neo->>Morpheus: "spike"
    Note right of Neo: "S1 spike result: strict<br/>sandbox FAILS in<br/>Chromium<br/>(css/img/subpage 401, no<br/>cookie after the frame<br/>document), allow-same-<br/>origin works. Findi…"
    Morpheus->>Neo: "decision"
    Note right of Morpheus: "Decision S1: frame<br/>sandbox = allow-scripts<br/>allow-same-origin allow-<br/>popups (owner pre-<br/>approved 2026-11-12,<br/>content needs JS),<br/>content gets C…"
    Trin->>Switch: "uat"
    Note right of Trin: "Phase 4 UAT (Trin-style,<br/>self-run, not<br/>independent): STORY-<br/>TTO-11 AC1-3 covered:<br/>401 empty body<br/>w/o/expired/foreign<br/>session, jail (traversa…"
    Switch->>Morpheus: "review"
    Note right of Switch: "security gate (phase 4):<br/>PASS. Content only via<br/>session-checked route<br/>using existing jail, CSP<br/>frame-ancestors 'self'<br/>stops third-party fra…"
    Morpheus->>Neo: "review"
    Note right of Morpheus: "code review (phase 4):<br/>APPROVED. Dropped unused<br/>refusal pages,<br/>setdefault CSP keeps<br/>route-chosen policy.<br/>Phase 5 adds the shell<br/>at /g/<gate…"
    Trin->>Switch: "uat"
    Note right of Trin: "Phase 5 UAT (Trin-style,<br/>self-run, not<br/>independent): STORY-<br/>TTO-10 AC1,2,4,5 +<br/>STORY-TTO-11 AC4 covered<br/>by 34 page tests and<br/>real HTTP (shel…"
    Switch->>Morpheus: "review"
    Note right of Switch: "security gate (phase 5):<br/>PASS. Title/fail_text/th<br/>eme/gate escaped via<br/>html.escape(quote=True),<br/>XSS payload test, one<br/>external script tag, n…"
    Morpheus->>Neo: "review"
    Note right of Morpheus: "code review (phase 5):<br/>APPROVED. Contract<br/>change vs plan: added<br/>.gate-scene (filtered<br/>layer) so red title is<br/>not greyed, data-base<br/>carries…"
    Switch->>Morpheus: "review"
    Note right of Switch: "security gate (phase 6):<br/>PASS. gate.js sets only<br/>textContent/attributes<br/>(test bans innerHTML/eva<br/>l/document.write), same-<br/>origin fetches, tap…"
    Morpheus->>Neo: "review"
    Note right of Morpheus: "code review (phase 6):<br/>APPROVED. 140-line<br/>script, one state<br/>machine, session-first<br/>boot means a visitor<br/>holding a session never<br/>burns a cou…"
    Trin->>Switch: "uat"
    Note right of Trin: "Phase 6 UAT (Trin-style,<br/>self-run, not<br/>independent): STORY-<br/>TTO-9 AC1-8 and STORY-<br/>TTO-12 AC1-4 proven in<br/>real Chromium by 23 e2e<br/>tests (stat…"
    Trin->>Switch: "uat"
    Note right of Trin: "Phase 7 UAT (Trin-style,<br/>self-run, not<br/>independent): STORY-<br/>TTO-13 AC1-2 + STORY-<br/>TTO-10 AC3: make demo<br/>serves 2 gates/2 themes<br/>with valid+al…"
    Switch->>Morpheus: "review"
    Note right of Switch: "security gate (phase 7):<br/>PASS. Theme tests reject<br/>@import, foreign URLs,<br/>parent paths, missing<br/>files, theme assets<br/>static types only, demo…"
    Morpheus->>Tank: "review"
    Note right of Morpheus: "code review (phase 7):<br/>APPROVED. Theme guide<br/>checked against code by<br/>tests (hooks, states,<br/>properties) so it cannot<br/>drift silently. Sprint…"
    Tank->>Oracle: "sdlc-check"
    Note right of Tank: "sdlc-check (Sprint 2<br/>close, Tank-style, self-<br/>run): distclean+install+<br/>install-browser+test(324<br/>)+test-<br/>e2e(28)+lint+security-<br/>scan all pass, im…"
    Oracle->>Smith: "groom"
    Note right of Oracle: "ora groom (Sprint 2):<br/>DECISIONS.md now has<br/>ADR-0004 (one page + CSS<br/>theme + sandbox with<br/>allow-same-origin per<br/>spike S1), ADR-0005<br/>(single-…"
    Smith->>Mouse: "usability"
    Note right of Smith: "usability (Smith-style,<br/>self-run, not<br/>independent): looked at<br/>screenshots of both<br/>themes on desktop and a<br/>360x640 phone in every<br/>state. Goo…"
    Mouse->>Cypher: "retro"
    Note right of Mouse: "retro Sprint 2 (Mouse):<br/>Went well: spike first<br/>caught the sandbox<br/>problem before building<br/>on it, tests-first held,<br/>30 e2e + 330 unit<br/>tests,…"
    Cypher->>User: "launch"
    Note right of Cypher: "launch decision<br/>(Cypher): Sprint 2 goals<br/>met (STORY-TTO-7..13,<br/>ACs verified). Ready for<br/>the owner to merge<br/>sprint/2-gate-pages, NOT<br/>deploye…"
```
