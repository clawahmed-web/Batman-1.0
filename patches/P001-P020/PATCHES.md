# 001–020 preview implementation ledger

The numbered items below are scope units shipped in one update, not 20 separate Git commits.
All are provisional until Windows acceptance. The upstream full clone was unavailable;
GUI and plugin entry contracts were inspected through GitHub file retrieval.

| Patch | Delivered change |
|---|---|
| 001 | Inspect upstream PLUGIN/run and UI command entry contracts |
| 002 | Bridge schema core-tier/brief metadata |
| 003 | Bridge accepts JSON-string tool argument object |
| 004 | Bridge accepts decoded arguments_json object |
| 005 | Explicit invalid argument handling |
| 006 | Preserve existing endpoint settings and credential handling |
| 007 | Direct /mark command parser |
| 008 | GUI text-entry hook before model dispatch |
| 009 | Background worker with existing Qt log signal |
| 010 | Dedicated workspace and path boundary |
| 011 | Verified folder creation |
| 012 | Exclusive text-file creation and readback |
| 013 | Bounded text reading with external-data wrapper |
| 014 | Directory listing and path metadata |
| 015 | Direct HTTP(S) URL opening with unverified result |
| 016 | Exported-message text search (not live delivery confirmation) |
| 017 | Separate opt-in model read and write permissions |
| 018 | Minimal action/status audit |
| 019 | Guarded installer and code rollback with change detection |
| 020 | Regression tests and Windows acceptance guide |

Deferred: exact Wrong Entry Method root cause, natural-language tool invocation acceptance,
live messaging APIs and delivery receipts, global permission enforcement, multi-agent engine.
