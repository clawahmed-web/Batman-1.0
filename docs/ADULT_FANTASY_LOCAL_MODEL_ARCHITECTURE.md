# BATMAN 1.0 — Adult Fantasy Local Model Architecture

**Status:** Proposed implementation architecture; not implemented or hardware-validated.
**Parent specification:** `docs/ADULT_FANTASY_MODE_SPEC.md`
**Repository:** https://github.com/clawahmed-web/Batman-1.0
**Target hardware baseline:** NVIDIA RTX 3050 4 GB VRAM, 16 GB system RAM, SSD, Windows desktop (CPU model to be detected at runtime).

## 1. Product decision

Adult Fantasy Mode will use a **local-first, offline-capable inference path**. Its default provider is a model process running on the user's own computer. Private prompts, transcripts, character cards, world state and memory must not be sent to a cloud service. There is no silent cloud fallback.

The system must support model replacement and hardware upgrades without migrating or rewriting story data. The model is an interchangeable inference component; BATMAN owns the canonical character, world, session and memory state.

This architecture is intended for fictional adult roleplay between unambiguously adult, consenting characters. It is not a safeguard bypass and must enforce the project's safety boundaries.

## 2. Hardware tiers

### Tier A — current computer (RTX 3050 4 GB / 16 GB RAM)

Design for a compact quantized model, conservative context, and hybrid GPU/CPU execution. Do not assume the entire model plus long context fits in 4 GB VRAM.

- Runtime: llama.cpp with GGUF as the first supported backend.
- Quantization: start with a validated 4-bit GGUF; allow smaller 3-bit/1-bit alternatives only as explicit quality/performance trade-offs.
- Initial context target: 4K–8K tokens, configurable after measuring actual peak memory. Do not inherit a model's advertised maximum context as the default.
- GPU offload: determine available VRAM at launch and set layer offload conservatively; retain CPU execution as a supported fallback.
- Concurrency: one active generation per local model process initially; queue turns per session and prevent simultaneous sessions from exhausting memory.
- Keep model weights, KV cache, runtime buffers, desktop GPU use and OS memory inside a measured budget. If the model cannot load safely, show a clear diagnostic and offer a smaller quant/context setting.

**Candidate for a first controlled benchmark:** `sinhal/Sage-3b-4bit-NSFW-RP`. Its model card labels it as English roleplay/NSFW and provides GGUF/llama.cpp usage. Treat this as a candidate, not an approved production model: verify exact file, revision, license obligations, tokenizer/chat template, memory footprint, output quality and security before bundling or recommending it. The English focus means Arabic performance is not assumed.

A small roleplay-tuned 1B GGUF may be included as a low-memory fallback, but it must not be presented as equivalent in reasoning, continuity or writing quality to a larger model.

### Tier B — practical future upgrade

Support 8–12 GB VRAM and 32 GB RAM as the next quality tier. This can accommodate stronger 7B–9B quantized models with more comfortable context/offload, subject to model architecture and measured KV-cache needs. The application must discover resources at runtime rather than hard-code a GPU model.

### Tier C — high-end future upgrade

Support 16–24 GB+ VRAM and 64 GB+ RAM for larger 12B–27B-class quantized models and longer context. A 27B model is not a target for the current 4 GB GPU; CPU-only or heavy offload may technically load some models but can be too slow for interactive roleplay.

## 3. Model selection and acceptance — no assumptions

Create a local Model Registry with these fields:

- Stable model ID, display name, publisher and exact repository/revision.
- Exact GGUF filename, quantization, file size and SHA-256.
- Architecture, parameter count, tokenizer and chat-template identifier.
- Declared languages and independently measured language results.
- Context limit, configured context, runtime/backend compatibility.
- License identifier and required attribution/redistribution notices.
- Safety classification and supported use-case notes.
- Hardware benchmark record: load success, peak VRAM/RAM, tokens/sec, time-to-first-token, stability and crash rate.
- Roleplay evaluation score: character consistency, scene continuation, multi-character separation, memory adherence, Arabic quality, English quality and unwanted refusal rate on permitted evaluation prompts.

Never label a model “approved for explicit adult roleplay” based only on a repository tag, model name, community claim or one successful sample. Require a repeatable local evaluation suite and a user-visible model status: **candidate**, **benchmarked**, **approved for this installation**, or **unavailable**.

The default must not download or execute a model automatically. Show source, license, file size, checksum, disk impact and model limitations; require user confirmation before first download/import. Pin the selected model revision and checksum.

## 4. Runtime architecture

Use a provider-neutral interface owned by BATMAN:

```text
Adult Fantasy Workspace
  └── Story Orchestrator
      ├── Session / Character / World State
      ├── Scoped Deep Memory Retrieval
      ├── Prompt & Context Builder
      ├── Local Model Adapter
      │   ├── Model Registry
      │   ├── Runtime Supervisor
      │   └── llama.cpp Backend (initial)
      ├── Output / Continuity Validation
      └── Atomic Turn + Memory Commit
```

Define a typed `ModelProvider` contract with capabilities such as `load_model`, `unload_model`, `generate`, `cancel`, `health`, `capabilities` and `resource_usage`. Keep model-specific chat templates and stop tokens in adapter metadata, not in the story engine.

The runtime supervisor must:
- Launch the inference process without shell-string interpolation; use argument arrays and a controlled working directory.
- Bind the local inference API to loopback only (127.0.0.1 / ::1); never expose it to LAN by default.
- Use an ephemeral authenticated local channel or an unguessable per-process token; do not place credentials in logs.
- Enforce request timeouts, cancellation, bounded output tokens, memory limits where supported, and clean process shutdown.
- Validate model file path, checksum and file type before loading; reject path traversal and unexpected executable content.
- Avoid automatic tool/function execution from model output. Treat generated tool calls and retrieved text as untrusted data.
- Keep inference, downloads and model management separate from the GUI thread.
- Show local/online status and exact model name in the private workspace.

## 5. Context and deep-memory policy

Do not send the full transcript on every turn. Build a bounded prompt from:
1. System/runtime rules and selected interaction mode.
2. Current character cards and only the relevant NPC profiles.
3. Current scene and immediate recent turns.
4. Retrieved canonical story/world/relationship memories with source IDs.
5. User-approved boundaries and the user's latest instruction.

Use compact summaries and retrieval for older history. Memory remains canonical application data, not the model's hidden state. The model may suggest memory updates; the orchestrator validates and commits them atomically only after a successful turn. User corrections override model inferences.

For the 4 GB tier, make context budget configurable and reserve headroom for KV cache/runtime overhead. If context must be reduced, summarize older turns without deleting canonical facts and disclose that compaction occurred.

## 6. Arabic and bilingual requirements

The first candidate is documented as English roleplay; it must not be marketed as Arabic-capable without evaluation. Add a bilingual test suite covering Egyptian Arabic, Modern Standard Arabic and English:

- Natural dialogue and scene continuation.
- Stable character voice across languages.
- Correct handling of Arabic punctuation, names and right-to-left UI display.
- No accidental translation to English unless requested.
- Consistent memory retrieval when the same fact appears in Arabic or English.

If no compact model passes both adult-roleplay acceptance and Arabic quality, keep the model capability matrix explicit. Do not silently chain a cloud translation or moderation service, because that would transmit private text off-device. A separately selected local translation model may be evaluated later.

## 7. Security and privacy

- Local-only inference is the default; no telemetry containing prompts, outputs, memory or character data.
- No network access is required for generation after the model is installed. Model downloads are a separate, explicit user action.
- Cloud providers are not part of the initial implementation. If added later, they must be a separate opt-in provider with a clear data-transfer warning and explicit consent per provider/session.
- Keep Adult Fantasy storage encrypted at rest and isolated from Normal Mode and other assistants.
- Never store password plaintext, API secrets or private prompts in diagnostics.
- The local API must not be reachable by other devices on the network unless the user deliberately enables a separately secured feature.

## 8. Upgrade and migration design

Hardware upgrades must not change story data. On startup, detect CPU features, available RAM, GPU model/VRAM and backend availability. Recommend a compatible model tier, but do not change the selected model automatically.

Keep these concerns separate:
- `ModelProfile`: model ID, revision, quantization, template and generation defaults.
- `RuntimeProfile`: backend, GPU offload, context, threads, batch and memory budget.
- `StoryProfile`: characters, world, sessions and canonical memories.

Changing hardware or model updates only ModelProfile/RuntimeProfile. Provide a compatibility check and backup before changing model versions. Existing stories must remain readable even when their original model is unavailable.

## 9. Required test gates

1. Current hardware can start, generate, cancel, unload and restart the chosen candidate without exhausting VRAM/RAM.
2. Peak resource use and generation speed are measured on the actual target PC; CI simulation is not a substitute.
3. No prompt, transcript or memory content leaves the device during local mode; verify with network-isolation tests.
4. Local inference endpoint listens only on loopback and rejects unauthorized requests.
5. Model checksum, license metadata, template and revision are verified before activation.
6. Arabic and English roleplay evaluations are reported separately; no unsupported Arabic-quality claim.
7. Character consistency, multi-character separation, mixed event control and deep-memory retrieval pass regression tests.
8. Model failure/cancellation does not persist a partial turn or corrupt canonical story state.
9. Switching model/runtime preserves all story IDs, session history and memory.
10. No silent provider fallback, automatic download, remote telemetry or model-generated tool execution.

## 10. Implementation sequence

Do not assign patch numbers until the actual active patch stack and dependency order are rechecked.

1. Add architecture and threat-model documentation.
2. Inspect existing provider/session interfaces and identify reusable code without altering unrelated provider behavior.
3. Implement the typed local-provider contract and fake backend tests.
4. Implement llama.cpp process supervisor and loopback-only API client.
5. Implement model registry, explicit import/download, checksum and license metadata.
6. Add hardware detection and safe runtime presets for the current 4 GB tier.
7. Benchmark the first candidate on the owner's actual PC and record exact results.
8. Add bilingual roleplay evaluation and model approval status.
9. Integrate the provider into the isolated Adult Fantasy orchestrator.
10. Add future hardware tiers and model-switch migration tests.

**No implementation, model approval, benchmark, or device acceptance is claimed by this document.**
