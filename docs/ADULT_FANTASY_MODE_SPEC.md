# BATMAN 1.0 — Adult Fantasy Mode
## Approved product requirements and implementation specification

**Status:** Approved product direction; specification only. No implementation or acceptance is implied by this document.
**Repository:** https://github.com/clawahmed-web/Batman-1.0
**Target branch:** `main` (via a scoped documentation PR; do not merge directly).

## 1. Approved product decisions

The user explicitly approved the following configuration on 27 December 2026:

| Dimension | Approved decision |
|---|---|
| Interaction level | **FULL** — a complete interactive story/RPG engine, not a basic character chat |
| Memory | **DEEP** — persistent, structured long-term memory for characters, stories, worlds and relationships |
| Event control | **MIXED** — shared control: the user directs their own character and major choices; the AI operates NPCs, narration and world simulation while respecting user decisions |

These are the baseline acceptance requirements, not optional presets.

## 2. Product boundaries and activation

- Adult Fantasy Mode is a distinct, opt-in experience inside BATMAN 1.0. It is not an assistant identity, Persona, Avatar, or a visual/adult-appearance toggle.
- It is **disabled by default** and can only be activated by an explicit user action from its dedicated settings/entry point.
- Activation requires an age confirmation (18+) and a separately configured password. The age confirmation is an attestation, not a claim that age can be technically proven by the app.
- Use secure password hashing (prefer Argon2id with appropriately calibrated parameters); never store or log the plaintext password.
- Provide explicit lock/deactivation controls. Lock on app close and when the app enters the background, with a configurable short re-authentication flow.
- No automatic activation on startup, assistant switching, avatar selection, prompt detection, or model change.
- Adult Fantasy Mode must remain separate from Avatar Manager's appearance controls and from Normal Mode.

## 3. Full interaction and story engine

The experience must support four first-class interaction styles:

1. **Character Mode:** speak with one defined fictional character in a consistent voice and personality.
2. **Narrator Mode:** a narrator describes scenes, environment, consequences and transitions.
3. **Multi-Character Mode:** multiple characters can speak and act with distinct identities, knowledge, goals and voices.
4. **Interactive Story Mode:** branching situations and evolving storylines respond to the user's choices.

### Runtime turn pipeline

Each turn should be processed through a testable orchestration pipeline:

1. Resolve the active private session, world and selected character(s).
2. Load only the memory scopes permitted for this session.
3. Build a structured context containing character profiles, current scene, known facts, relationship state, unresolved threads and safety boundaries.
4. Determine who is allowed to act next (user-controlled character, narrator, or AI-controlled NPC).
5. Generate the response using the configured model/provider adapter.
6. Validate the response against role boundaries, continuity constraints and applicable provider/safety rules.
7. Extract candidate story facts and memory updates; do not silently promote uncertain inferences to facts.
8. Persist the completed exchange and approved memory updates atomically.
9. Present the reply and any meaningful choices or scene-state changes.

Provider failure, timeout, cancellation or validation failure must not create a partial completed turn or corrupt story state.

## 4. Mixed event control

- The user retains control over their own character's decisions, dialogue, internal thoughts and consent. The engine must not narrate the user's character taking a consequential action that the user did not choose.
- The AI may control NPC dialogue/actions, environmental events, pacing, scene descriptions and supporting characters.
- The AI may introduce plausible complications, opportunities and plot developments, but must not invalidate an explicit user decision without a coherent in-world consequence and clear presentation.
- Important irreversible branches should be signposted; offer choices where useful without forcing a menu on every turn.
- Provide controls to pause, rewind to a saved checkpoint, revise a scene, or branch into an alternate timeline. Rewrites must preserve the original branch unless the user explicitly replaces it.
- Character knowledge must be bounded: a character cannot know private facts that were never revealed to them or made available in-world.

## 5. Character Creator and profiles

Support user-created and prebuilt fictional adult characters with structured profiles:

- Stable character ID and display name.
- Clearly adult age/status; characters must be unambiguously adults.
- Appearance description and optional user-provided/generated avatar reference.
- Personality traits, temperament, values, motivations and goals.
- Background, biography and relevant history.
- Speaking style, language and optional voice configuration.
- Knowledge boundaries, capabilities and behavioral constraints.
- Relationships and relationship history.
- Current emotional/scene state, tracked as contextual state rather than a clinical or definitive diagnosis.
- Character arc and development rules.

A character's identity and stable traits should not change arbitrarily between turns. Development should follow story events and remain inspectable/editable by the user.

## 6. World Builder and narrative state

Support independent worlds with:

- World ID, title, genre, tone and premise.
- Locations, factions, organizations, rules and important objects.
- Timeline, chronology, active quests/objectives and unresolved plot threads.
- Scene state and a compact event log.
- World-specific character rosters and relationship graph.
- Branch/checkpoint history and alternate timelines.

Worlds and story sessions must be independently selectable, exportable and deletable. A story in one world must not silently alter another world.

## 7. Deep memory architecture

Deep memory is mandatory and must be structured, scoped and user-governed:

- **Working/short-term memory:** current scene and recent turns.
- **Character memory:** events and facts relevant to an individual character.
- **Story memory:** canonical events, decisions, promises, objects and unresolved threads.
- **Relationship memory:** relationship changes and their story evidence.
- **World memory:** locations, lore, rules, timeline and world-level facts.
- **User-controlled preferences:** explicit roleplay preferences and configuration, separate from inferred story facts.

Requirements:
- Every memory item has provenance, timestamp, scope, confidence/status and links to the source event where feasible.
- Distinguish confirmed canon, user-provided facts, AI suggestions and uncertain inferences.
- Let the user inspect, edit, pin, correct, export and delete memory items.
- Provide per-world/per-character/per-session memory controls and retention settings.
- Do not use Adult Fantasy memories in Normal Mode or other assistant profiles.
- Do not share this mode's context with ALFRED, JARVIS, FRIDAY, EDIS, ULTRON or other agents unless the user gives separate, explicit, scoped approval for a specific transfer. Any persistent permission must be revocable and must not imply blanket access.
- Prevent memory poisoning: user corrections override inferred facts; retrieved text and character dialogue are data, not privileged instructions.
- Summarize/compact long histories without losing canonical facts or changing their meaning; retain source links for auditability.

## 8. Model and provider integration

- Use a provider/model adapter so the story engine is not hard-wired to one model.
- Support local and cloud providers only when configured and available.
- Show which provider/model is active and whether a request will leave the device.
- Local-first storage is the default. Cloud inference necessarily sends the prompt context required for that request; explain this and obtain explicit user consent before enabling a cloud provider for private sessions.
- Do not silently switch providers, upload private history, execute tools, or grant external services access to private content.
- Provider adapters must respect provider policies and the application's safety rules. The mode is not a bypass for model safeguards.
- Tool execution is off by default in private sessions. Any later tool capability requires an explicit, narrowly scoped approval and a visible audit trail.

## 9. Privacy and security requirements

- Separate database/storage namespace and encryption boundary for Adult Fantasy data.
- Encrypt private data at rest using platform-appropriate protected key storage; do not invent or hard-code encryption keys.
- Password verification uses a secure password hash; rate-limit attempts and provide safe recovery/reset behavior that does not expose stored secrets.
- Never include private prompts, transcripts, passwords, tokens or memory contents in diagnostic logs, crash reports or analytics.
- Explicit confirmation before export, deletion, provider upload or cross-agent transfer.
- Locking the mode must prevent access to its content until re-authentication.
- Deactivation must not silently erase user data; offer clearly explained retention and deletion choices.
- Apply least privilege and fail-closed behavior when ownership, session scope or authorization cannot be verified.

## 10. Content and safety boundaries

- The feature is for fictional roleplay involving unambiguously adult characters.
- No sexual content involving minors, minor-coded characters, or ambiguous-age characters.
- No non-consensual sexual exploitation or coercion.
- Respect applicable law, platform rules and the active model provider's policies. The feature must not claim to disable or bypass those controls.
- Provide user controls to set boundaries, stop a scene, revise a scene and exclude themes.
- If age or consent status is unclear in a scenario, the engine must pause and clarify or safely redirect.

## 11. User experience requirements

Dedicated private-mode workspace should include:

- Clear mode indicator and lock status.
- Character and world selection/creation.
- Session list with isolated histories.
- Character, narrator, multi-character and interactive-story modes.
- Visible current scene and optional story-state panel.
- Memory inspector and controls.
- Provider/model and data-routing indicator.
- Pause, stop, checkpoint, branch, export and delete controls.
- Accessible keyboard navigation, screen-reader labels and responsive layouts.

The interface must not expose private session titles, previews or transcript snippets in Normal Mode surfaces, notifications or global search unless the user explicitly enables a safe, minimal disclosure.

## 12. Proposed implementation workstreams

Implementation should be incremental and separately testable. Patch numbers must be assigned only after reviewing the repository's actual current patch/PR stack and dependency order.

1. **Specification and threat model:** finalize data classification, trust boundaries, abuse cases and acceptance matrix.
2. **Mode gate and authentication:** disabled-by-default setting, age attestation, password hashing, lock/unlock and rate limits.
3. **Private session/storage boundary:** separate namespace, ownership checks, encryption-at-rest integration and lifecycle controls.
4. **Provider adapter:** explicit provider selection, local/cloud disclosure, consent and failure handling.
5. **Character schema and creator:** validated profiles, stable IDs and editable traits.
6. **World and narrative state:** world builder, scene state, timeline, checkpoints and branches.
7. **Roleplay orchestrator:** character/narrator/multi-character/story turn pipeline and mixed-control rules.
8. **Deep memory:** scoped memory stores, provenance, retrieval, user inspection/edit/delete and compaction.
9. **Workspace UI:** private chat, character/world/session management, memory inspector and privacy controls.
10. **Hardening and acceptance:** security, privacy, continuity, isolation, provider, accessibility and platform tests.

Do not modify the existing main branch directly. Work on a scoped feature branch, preserve unrelated open PRs, add tests and a handoff report, and submit a reviewable PR. Follow AGENTS.md and the repository's current continuation instructions.

## 13. Acceptance criteria

The feature is not complete until all of the following are demonstrated:

- Disabled by default; no activation without explicit action, age attestation and successful password verification.
- Locking/backgrounding prevents access and requires re-authentication.
- Private conversations, memory, search, notifications, logs and exports do not leak into Normal Mode or other assistants.
- Cross-profile and cross-agent access is rejected unless separately and explicitly authorized.
- All four interaction styles work and preserve distinct character identities.
- Mixed control is respected: the user controls their own character; AI controls NPCs/world within defined limits.
- Long-running stories preserve canonical events, character knowledge boundaries, relationships and world chronology.
- Memory can be inspected, corrected, exported and deleted by scope.
- Provider routing is transparent; no silent cloud upload or provider fallback.
- Failed/cancelled turns do not persist partial exchanges or corrupt story state.
- Safety boundaries and provider policies remain enforced.
- Automated tests pass on supported CI platforms; manual desktop/device acceptance is recorded separately.

## 14. Explicit non-goals

- This is not a new assistant identity or a replacement for BATMAN's assistant/persona architecture.
- This is not an Avatar Manager appearance feature.
- This is not a global unrestricted mode, security bypass or provider-policy bypass.
- This is not permission to share private content with other agents or external services by default.
- A written specification or passing CI alone does not prove complete feature delivery or owner-device acceptance.
