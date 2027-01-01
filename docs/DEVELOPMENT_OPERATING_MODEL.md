# BATMAN 1.0 — Development Operating Model

**Effective date:** 20 December 2026  
**Planning capacity:** target equivalent of 4 focused engineering hours per active development day. This is a planning target, not a claim that four wall-clock hours are being continuously executed by an agent or that unattended work is guaranteed.

## 1. Daily capacity allocation

| Workstream | Share | Target per 4-hour day |
|---|---:|---:|
| Feature implementation | 60% | 2h 24m |
| Automated tests, debugging, regression | 25% | 1h |
| Review, integration, documentation, release evidence | 15% | 36m |

CI and other unattended automation should run outside the focused work window where practical. Time spent waiting for CI is not counted as active engineering time.

## 2. Delivery loop

1. Read the latest `main`, open PRs, project handoff, roadmap, and recent CI before selecting work.
2. Keep one clearly defined patch objective per branch/PR. Do not stack dependent patches on stale bases.
3. Prefer parallel work only for independent modules with explicit file ownership and interfaces. Serialize shared-file edits, migrations, integration, and release changes.
4. Add focused regression tests with each behavior change; run the relevant suite locally/CI and repeat high-risk suites three times on Linux and Windows when the workflow supports it.
5. Inspect the latest PR-head checks, not an earlier commit's green checks.
6. Merge only after review, required checks, and acceptance criteria pass. Never describe an open PR as shipped.
7. Update `PATCHES.md`, `HANDOFF.md`, and the relevant roadmap/evidence record after the state actually changes.

## 3. Definition of done

A feature is **implemented** when code and focused tests exist. It is **CI-verified** only when required checks pass on the current PR head. It is **merged** only after GitHub reports the PR merged to `main`. It is **device-accepted** only after the required behavior is exercised on the target physical device with recorded evidence.

Do not collapse these states into one completion percentage. Report blockers and unverified acceptance explicitly.

## 4. Progress measurement

Track progress by user-visible capabilities and acceptance criteria, not patch count. Maintain separate counts/status for:
- implemented;
- automated-test verified;
- merged to main;
- verified on owner hardware;
- blocked/deferred.

A patch number is an identifier, not a percentage of product completion. Estimates must be revised from the remaining capability inventory, dependencies, defect rate, CI duration, and owner-device acceptance workload.

## 5. Work lanes

- **Desktop/runtime:** assistant profiles, memory isolation, task orchestration, permissions, local model/provider behavior.
- **Avatar/experience:** Persona library, independent avatar customization, VRM preview/attachments, UI evidence.
- **Phone/integration:** authenticated phone dashboard/audio, Android connectivity and physical-device acceptance.
- **Quality/release:** security review, packaging, installer/updater, performance, regression and release documentation.

Parallelize only when dependencies and file ownership permit. Integration remains a deliberate gate.

## 6. Acceptance and safety gates

- No hidden or implicit approval for file, app, device, or system actions.
- Destructive or external actions require explicit scoped consent and auditable outcomes.
- Do not claim collision detection, phoneme-level lip sync, live profile switching, full offline operation, or physical Android acceptance unless implemented and evidenced.
- UI screenshots must come from the actual BATMAN 1.0 build under test. Never substitute JARVIS/MARK LVIII screenshots, mockups, or generated images as product evidence.
- CI success does not prove performance or compatibility on the owner's PC or phone.

## 7. Daily execution checklist

- [ ] Verify repository state and open PRs.
- [ ] Select the highest-priority unblocked capability.
- [ ] Implement a bounded change with tests.
- [ ] Run focused checks; repeat critical suites where configured.
- [ ] Review latest-head CI and inspect failures.
- [ ] Update handoff/patch/roadmap evidence truthfully.
- [ ] Leave the next exact task, branch, baseline SHA, and blockers.

## 8. Writing a test that survives both runners

Two runners exist on purpose: one installs PyQt6, one does not, because the app has to work without
a screen. A suite that ignores the difference does not fail on the second runner - it **errors**, and
an error turns the whole job red for a test that was never meant to run there.

- A test that opens a Qt widget (a screen, a dialog, a `QApplication`) is decorated
  `@NEEDS_QT`, on the class or the method. On the runner without PyQt6 it skips, which is the
  honest answer: not measured here, not broken.
- The pure logic behind a screen - what a module computes, what a file ends up holding - stays in
  `core/` and is tested without Qt, so the no-Qt runner still checks it.
- A workflow's `-p "test_...py"` pattern must match a real file; `unittest discover` exits non-zero
  when nothing matches, which reads as a red job with no failing test. `test_p209_022_workflow_patterns.py`
  guards every pattern for that reason.
- Prove the skip locally before pushing, instead of finding out from a red job:
  `python3 -m venv /tmp/noqt && cd app && PYTHONPATH=.. /tmp/noqt/bin/python -m unittest discover -s ../tests -p "test_yours.py"`
  should end in `OK (skipped=N)`, never in `FAILED (errors=N)`.
- Set `PYTHONPYCACHEPREFIX` to a temp directory and `PYTHONDONTWRITEBYTECODE=1` before believing a
  green result from a subprocess: a stale `.pyc` has reported a fix that was not there.

## 9. Before a new file is written

A module name is not free. `app/core/avatar_export.py` already wrote the studio's mesh out as a
GLB/VRM with its humanoid map, its own suite and its own workflow; a second feature written to the
same path replaced it, and the suite that imported `export_glb` had nothing to import. The failure
is quiet - the new tests pass, and the old suite goes red only when someone runs it.

- Search by name and by keyword before creating anything:
  `ls app/core app/gui | grep -i <topic>` and `rg -i "<topic>" app/core app/gui`.
- If the name is taken, the new behaviour goes in its own module with a name that says what it does
  differently (`avatar_model_export` copies a stored model out; `avatar_export` writes a mesh out).
- After adding a module, run the suites that share its topic, not only the new one: a clobbered
  module fails in the suite that owns it, and that suite is not the one you just wrote.
- `alpha/build_alpha.py` is a list; a file added twice is a mistake the packaging guard will not
  catch, so check the count when you edit it.

## 10. Scheduling assumption

The four-hour target is a planning budget for focused work on an active development day. It is not a background scheduler, an SLA, or a guarantee of continuous daily execution. Actual elapsed delivery time depends on access to the repository, CI availability, review/merge permissions, external dependencies, and owner-device testing.
