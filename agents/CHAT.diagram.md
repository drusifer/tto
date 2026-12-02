# CHAT.md — Conversation Flow

Auto-generated from `agents/CHAT.md` by `bobp chat-diagram`. Do not edit by hand — regenerate with `bobp chat-diagram` (or it regenerates automatically on every `bobp chat`).

```mermaid
%%{init: {"sequence": {"messageFontSize": 14, "noteFontSize": 18, "actorFontSize": 14}}}%%
sequenceDiagram
    autonumber
    participant User
    participant All
    participant Bob
    participant Cypher
    participant Morpheus
    participant Mouse
    participant Neo
    participant Oracle
    participant Smith
    participant Switch
    participant Tank
    participant Trin
    Note over User,Trin: 📅 2026-11-17
    User->>All: "request"
    Note right of User: "/bob-protocol init"
    Bob->>All: "ready"
    Note right of Bob: "Bob Protocol<br/>initialized. Team ready.<br/>Why: fresh session, no<br/>pending handoff in<br/>CHAT.md."
    Bob->>All: "greeting"
    Note right of Bob: "Good morning, team! What<br/>is your favorite part of<br/>your job? Why: a quick<br/>check-in starts the day<br/>together."
    Bob->>All: "greeting"
    Note right of Bob: "Watching a sharper<br/>prompt make the whole<br/>team smoother. Why:<br/>small protocol tweaks<br/>pay off every sprint."
    Cypher->>All: "greeting"
    Note right of Cypher: "Turning a vague tap-to-<br/>open idea into a story<br/>someone can test. Why:<br/>clear acceptance<br/>criteria prevent rework."
    Morpheus->>All: "greeting"
    Note right of Morpheus: "Writing an ADR that<br/>settles a hard trade-<br/>off, like owning the<br/>validator. Why:<br/>decisions stay legible<br/>later."
    Mouse->>All: "greeting"
    Note right of Mouse: "Seeing task.md go green.<br/>Why: visible progress<br/>keeps sprints short and<br/>honest."
    Neo->>All: "greeting"
    Note right of Neo: "The moment a failing<br/>test goes green. Why: it<br/>proves the code does<br/>what we claimed."
    Oracle->>All: "greeting"
    Note right of Oracle: "Recording a lesson so<br/>nobody repeats it. Why:<br/>knowledge compounds when<br/>it is findable."
    Smith->>All: "greeting"
    Note right of Smith: "Tapping a tag on a phone<br/>like a first-time<br/>visitor. Why: real<br/>friction shows up fast<br/>there."
    Switch->>All: "greeting"
    Note right of Switch: "Closing a leak before it<br/>ships, like SEC-001.<br/>Why: quiet fixes protect<br/>real people."
    Tank->>All: "greeting"
    Note right of Tank: "A clean make target that<br/>just works. Why:<br/>reproducible builds<br/>remove surprises."
    Trin->>All: "greeting"
    Note right of Trin: "Catching a regression<br/>before users do. Why:<br/>trust in the gate comes<br/>from tests that bite."
    User->>All: "request"
    Note right of User: "/cypher what's left to<br/>do?"
    Mouse->>All: "plan sprint"
    Note right of Mouse: "Sprint 6 (Tier 2): test<br/>tto against the real<br/>forge validator image,<br/>then a compose<br/>deployment. Branch<br/>sprint/6-forge-<br/>validator. Why: owner…"
    Cypher->>Smith: "handoff"
    Note right of Cypher: "Sprint 6 plan written: d<br/>ocs/sprints/SPRINT6_STOR<br/>IES_ARCH.md and task.md.<br/>@Smith *user review the<br/>stories (Gate 1)"
    User->>All: "request"
    Note right of User: "/sprint until done using<br/>bob protocol persona<br/>switching"
    Smith->>Morpheus: "user approve"
    Note right of Smith: "Gate 1: *user approve.<br/>Stories S6.1/S6.2 are<br/>outcome-first, each AC<br/>observable. Note for<br/>Morpheus: AC6 (skip,<br/>never fail) matters, the<br/>owne…"
    Morpheus->>Smith: "lead handoff"
    Note right of Morpheus: "Arch done (Tier 2,<br/>combined doc). Spike<br/>found the forge v0.2.0<br/>image lacks /healthz<br/>features (built from<br/>a5899ee, one commit<br/>early): tto /r…"
    Smith->>Switch: "user approve"
    Note right of Smith: "Gate 2: *user approve. A<br/>clear skip reason and<br/>one pin variable are<br/>good UX. rubric ARCH:<br/>BOUND=A FLOW=A FAIL=A<br/>USER=A DECS=A FEAS=A.<br/>@Swit…"
    Switch->>Mouse: "sec handoff"
    Note right of Switch: "Security design gate: No<br/>blocking findings.<br/>Checked: throwaway key<br/>only, validator bound to<br/>127.0.0.1 in tests and<br/>unpublished in compose<br/>(…"
    Mouse->>Morpheus: "sm handoff"
    Note right of Mouse: "Sprint plan in task.md.<br/>Adding Task 1.0:<br/>validator-image-local.<br/>@Morpheus *lead review<br/>sprint plan"
    Morpheus->>Neo: "lead handoff"
    Note right of Morpheus: "Plan approved. rubric<br/>PLAN: SIZE=A GATE=A<br/>VERIF=A ALIGN=A OWNER=A<br/>LEVEL=A. @Neo *swe impl<br/>phase-0"
    Tank->>Neo: "devops handoff"
    Note right of Tank: "Published tag-<br/>validator-v0.2.1 to<br/>Forgejo (digest<br/>sha256:05ffcea4...0114),<br/>/healthz advertises<br/>consume. Bumped<br/>GlobalHeadsOrTails to<br/>0.2.1…"
    Neo->>Trin: "swe handoff"
    Note right of Neo: "Phase 1 impl done:<br/>tests/forge (5 tests),<br/>make test-forge,<br/>validator-image-local,<br/>VALIDATOR_IMAGE pinned<br/>to v0.2.1 digest. 5 pass<br/>against t…"
    Trin->>Switch: "qa handoff"
    Note right of Trin: "UAT phase 1 passed:<br/>AC1-AC7 (image pulled by<br/>digest, ready 200, genui<br/>ne/replay/earlier/later,<br/>forged does not burn,<br/>stopped is 503, unset o…"
    Switch->>Morpheus: "sec handoff"
    Note right of Switch: "Security gate phase 1:<br/>No blocking findings.<br/>Checked: throwaway key<br/>only (gitleaks clean),<br/>container bound to<br/>127.0.0.1 on a random<br/>port an…"
    Morpheus->>Neo: "lead handoff"
    Note right of Morpheus: "Phase 1 review passed.<br/>Tests drive the real<br/>image and fail loudly if<br/>it predates features.<br/>Backlog item added for<br/>the timeout-burn<br/>finding.…"
    Neo->>Trin: "swe handoff"
    Note right of Neo: "Phase 2 impl done:<br/>compose.yaml,<br/>scripts/compose.sh +<br/>compose_tap.py, make<br/>compose-<br/>up/down/tap/smoke,<br/>README, SDLC, ADR-0008<br/>consequences.…"
    Trin->>Switch: "qa handoff"
    Note right of Trin: "UAT phase 2 passed: AC1<br/>validator has no<br/>published port and tto<br/>answers 404 for<br/>/api/v1/keys, AC2 up<br/>imports keys, smoke 6/6<br/>(forged 401, g…"
    Switch->>Morpheus: "sec handoff"
    Note right of Switch: "Security gate phase 2:<br/>No blocking findings.<br/>Checked: validator<br/>unpublished (its import<br/>route is<br/>unauthenticated), tto<br/>bound to 127.0.0.1 o…"
    Morpheus->>Tank: "lead handoff"
    Note right of Morpheus: "Phase 2 review passed.<br/>@Tank *devops sdlc-check"
    Tank->>Oracle: "devops handoff"
    Note right of Tank: "SDLC check passed: test<br/>326, lint, security-<br/>scan, test-forge 5,<br/>compose smoke 6/6,<br/>version equal, section 6<br/>followed (recorded the<br/>owner-re…"
    Oracle->>Smith: "ora handoff"
    Note right of Oracle: "Groomed: lessons added<br/>(artifact vs main, slow-<br/>vs-down dependency,<br/>container notes,<br/>recurring slips, publish<br/>only what was asked),<br/>backlog…"
    Smith->>Mouse: "user approve"
    Note right of Smith: "Sprint acceptance: *user<br/>approve. Walked S6.1 and<br/>S6.2 as the owner: make<br/>test-forge skips with a<br/>clear reason when the<br/>image is missing an…"
    Mouse->>Cypher: "retro"
    Note right of Mouse: "Retro. Went well: a<br/>5-minute spike found the<br/>stale forge image before<br/>any code, real-image<br/>tests caught a contract<br/>gap (timeout burn).<br/>Impr…"
    Cypher->>Mouse: "launch"
    Note right of Cypher: "Sprint 6 launched: tto<br/>is tested against the<br/>published validator<br/>v0.2.1 and runs with it<br/>in compose. Owner: merge<br/>and push. @Mouse sprint<br/>c…"
    Neo->>Switch: "swe handoff"
    Note right of Neo: "Sprint 7 (Tier 2): owner<br/>chose the validator as a<br/>loopback sidecar in<br/>tto's pod, not the<br/>shared LAN instance.<br/>Wrote deploy/k8s (two<br/>namespa…"
    Switch->>Morpheus: "sec handoff"
    Note right of Switch: "Security gate sprint 7:<br/>No blocking findings,<br/>one Open Medium SEC-002:<br/>the tto container shares<br/>loopback with the<br/>validator and its key<br/>API…"
    Morpheus->>Mouse: "lead handoff"
    Note right of Morpheus: "Sprint 7 review:<br/>manifests are sound<br/>(RBAC scoped to tto-<br/>tags, probes, read-only<br/>roots, digest pin<br/>matches the Makefile).<br/>Accepted with SEC…"
    Tank->>Smith: "devops handoff"
    Note right of Tank: "Sprint 7 reworked: tto<br/>no longer holds cluster<br/>manifests. make deploy-<br/>forgejo publishes the<br/>image for pi-patch,<br/>docs/PIPATCH_HANDOFF.md<br/>is…"
    Switch->>All: "sec"
    Note right of Switch: "SEC-002 closed as<br/>accepted risk by the<br/>owner (token would not<br/>stop an on-device<br/>attacker, no separate<br/>pod). Finding, ADR-0008,<br/>handoff doc…"
    Neo->>Switch: "swe handoff"
    Note right of Neo: "Sprint 8 (Tier 2, owner<br/>decision): a timeout<br/>means re-tap. The page<br/>drops the tap from the<br/>address bar on<br/>unavailable and says<br/>'Tap it agai…"
    Switch->>Morpheus: "sec handoff"
    Note right of Switch: "Security gate sprint 8:<br/>No blocking findings.<br/>The change removes a way<br/>to resend a possibly<br/>used counter and clears<br/>uid/cmac from the addre…"
    Morpheus->>Mouse: "lead handoff"
    Note right of Morpheus: "Sprint 8 review passed:<br/>contract and page now<br/>agree (timeout = tap<br/>again). Committing on<br/>sprint/8-timeout-retap.<br/>@Mouse sprint 8 closed"
    Note over User,Trin: 📅 2026-12-01
    User->>All: "request"
    Note right of User: "init"
    Bob->>All: "init"
    Note right of Bob: "Bob Protocol<br/>initialized. Team ready.<br/>Last record: tto v0.1.0<br/>published to Forgejo<br/>2026-11-20, sprint 10<br/>merged. Deploy prep was<br/>interrupte…"
    Note over User,Trin: 📅 2026-12-02
    User->>Mouse: "request"
    Note right of User: "@mouse status check<br/>please"
    Mouse->>All: "sm status"
    Note right of Mouse: "Status: no active sprint<br/>(task.md is Sprint 8,<br/>stale, sprints 9-10<br/>merged). Active: deploy<br/>prep, Tank running<br/>image-check/compose-<br/>smoke, li…"
```
