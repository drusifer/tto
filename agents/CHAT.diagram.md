# CHAT.md — Conversation Flow

Auto-generated from `agents/CHAT.md` by `bobp chat-diagram`. Do not edit by hand — regenerate with `bobp chat-diagram` (or it regenerates automatically on every `bobp chat`).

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
    Note over User,Morpheus: 📅 2026-11-11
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
```
