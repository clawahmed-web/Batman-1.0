import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const preview = readFileSync("app/dashboard/static/avatar_preview.html", "utf8");
const server = readFileSync("app/core/avatar_creator_server.py", "utf8");

test("preview exposes explicit profile-scoped accessory controls", () => {
  for (const id of ["accessory-select", "accessory-anchor", "accessory-attach", "accessory-remove"])
    assert.match(preview, new RegExp('id="' + id + '"'));
  assert.match(preview, /attachBatmanAccessory/);
  assert.match(preview, /crypto\.subtle\.digest\("SHA-256"/);
});
test("preview requires catalog hash and explicit anchor before attachment", () => {
  assert.match(preview, /compatibleModelSha256:vrmSha256/);
  assert.match(preview, /anchorBone:anchor/);
  assert.match(preview, /catalogRecord:record/);
});
test("server lists and serves only assets compatible with active model hash", () => {
  assert.match(server, /record\.get\("compatible_model_sha256"\) == model_hash/);
  assert.match(server, /record\.get\("compatible_model_sha256"\) != metadata\.get\("sha256"\)/);
  assert.match(server, /self\.asset_catalog\.list_assets\(profile_id\)/);
});

test("preview exposes bounded transform controls and persistent model-bound mappings", () => {
  for (const id of ["accessory-position-x","accessory-position-y","accessory-position-z","accessory-rotation-x","accessory-rotation-y","accessory-rotation-z","accessory-scale-x","accessory-scale-y","accessory-scale-z","accessory-apply","accessory-reset"])
    assert.match(preview, new RegExp('id="' + id + '"'));
  assert.match(preview, /loadBatmanAccessoryMapping/);
  assert.match(preview, /saveBatmanAccessoryMapping/);
  assert.match(preview, /nextAnchor\.add\(entry\.handle\.object\)/);
});

test("preview validates the selected anchor before persisting a mapping", () => {
  const anchorCheck = preview.indexOf('if (!nextAnchor || typeof nextAnchor.add !== "function")');
  const persistence = preview.indexOf("const validated = saveBatmanAccessoryMapping(localStorage, next)");
  assert.ok(anchorCheck >= 0 && persistence > anchorCheck);
});

test("preview reports conservative accessory fit diagnostics without blocking attachment", () => {
  assert.match(preview, /diagnoseBatmanAccessoryFit/);
  assert.match(preview, /new THREE\.Box3\(\)\.setFromObject\(handle\.object\)/);
  assert.match(preview, /Fit diagnostics unavailable; inspect the accessory visually/);
});


test("preview captures avatar bounds before parenting the accessory", () => {
  const baseline = preview.indexOf("const avatarBoxBeforeAttach = new THREE.Box3().setFromObject(vrm.scene)");
  const attach = preview.indexOf("const handle = attachBatmanAccessory");
  const fit = preview.indexOf("avatarSize:avatarBoxBeforeAttach.getSize");
  assert.ok(baseline >= 0 && baseline < attach && fit > attach);
});


test("preview exposes an opt-in selected-accessory bounds overlay", () => {
  assert.match(preview, /id="accessory-bounds-toggle"/);
  assert.match(preview, /new THREE\.Box3Helper\(bounds, 0x42d9ff\)/);
  assert.match(preview, /SHOW SELECTED ACCESSORY BOUNDS/);
});
test("bounds overlay is removed and disposed with its accessory", () => {
  const cleanup = preview.indexOf("function removeAccessoryBounds(id)");
  const remove = preview.indexOf("removeAccessoryBounds(id); entry.handle.detach()");
  assert.ok(cleanup >= 0 && remove > cleanup);
  assert.match(preview, /helper\.geometry\?\.dispose\(\)/);
  assert.match(preview, /helper\.material\?\.dispose\(\)/);
});
test("bounds overlay follows live accessory transforms and remains opt-in", () => {
  assert.match(preview, /if \(boundsToggle\.checked\)/);
  assert.match(preview, /helper\.box\.setFromObject\(entry\.handle\.object\)/);
  assert.match(preview, /refreshAccessoryBounds\(accessorySelect\.value\)/);
});


test("bounds overlay is exclusive to the currently selected attached accessory", () => {
  assert.match(preview, /if \(existingId !== id\) removeAccessoryBounds\(existingId\)/);
  assert.match(preview, /id !== accessorySelect\.value/);
  assert.match(preview, /boundsToggle\.addEventListener\("change", \(\) => \{\s*refreshAccessoryBounds\(accessorySelect\.value\)/);
  const selection = preview.indexOf('accessorySelect.addEventListener("change"');
  const refresh = preview.indexOf("refreshAccessoryBounds(accessorySelect.value)", selection);
  assert.ok(selection >= 0 && refresh > selection);
});


test("P083 previews bounded transform edits and anchor changes without persisting", () => {
  assert.match(preview, /import \{ attachBatmanAccessory, validateBatmanAccessoryDescriptor \}/);
  assert.match(preview, /function previewAccessoryTransform\(\)/);
  assert.match(preview, /addEventListener\("input", previewAccessoryTransform\)/);
  assert.match(preview, /addEventListener\("change", previewAccessoryTransform\)/);
  assert.match(preview, /Live preview only — select APPLY \/ SAVE POSITION/);
  const previewFn = preview.slice(preview.indexOf("function previewAccessoryTransform()"), preview.indexOf('document.getElementById("accessory-apply")'));
  assert.match(previewFn, /validateBatmanAccessoryDescriptor/);
  assert.doesNotMatch(previewFn, /saveBatmanAccessoryMapping/);
  assert.match(previewFn, /refreshAccessoryBounds\(id\)/);
});


test("P084 discards transient previews and restores persisted mappings when selection changes", () => {
  assert.match(preview, /function restoreSavedAccessoryTransform\(entry\)/);
  assert.match(preview, /validateBatmanAccessoryDescriptor\(entry\.descriptor, profile, vrmSha256\)/);
  const selectionStart = preview.indexOf('accessorySelect.addEventListener("change"');
  const selectionEnd = preview.indexOf('resetAccessoryTransformInputs();', selectionStart);
  const handler = preview.slice(selectionStart, preview.indexOf('});', selectionStart) + 3);
  assert.ok(selectionStart >= 0 && selectionEnd > selectionStart);
  assert.match(handler, /for \(const entry of accessoryHandles\.values\(\)\) restoreSavedAccessoryTransform\(entry\)/);
  assert.match(handler, /Loaded saved transform\. Unsaved previews were discarded\./);
  assert.match(preview, /entry\.handle\.object\.position\.set\(saved\.position\.x, saved\.position\.y, saved\.position\.z\)/);
});


test("P085 provides an explicit discard action that restores the persisted transform", () => {
  assert.match(preview, /id="accessory-discard"/);
  assert.match(preview, /DISCARD UNSAVED PREVIEW/);
  const start = preview.indexOf('document.getElementById("accessory-discard").addEventListener("click"');
  const end = preview.indexOf('});', start) + 3;
  const handler = preview.slice(start, end);
  assert.ok(start >= 0 && end > start);
  assert.match(handler, /restoreSavedAccessoryTransform\(entry\)/);
  assert.match(handler, /setAccessoryTransformInputs\(entry\.descriptor\)/);
  assert.match(handler, /refreshAccessoryBounds\(accessorySelect\.value\)/);
  assert.match(handler, /Unsaved preview discarded\. Saved transform restored\./);
  assert.doesNotMatch(handler, /saveBatmanAccessoryMapping/);
});


test("P086 exposes saved versus unsaved accessory mapping state and clears it on save or discard", () => {
  assert.match(preview, /id="accessory-save-state"/);
  assert.match(preview, /MAPPING SAVED/);
  assert.match(preview, /UNSAVED PREVIEW — APPLY TO SAVE OR DISCARD/);
  assert.match(preview, /indicator\.dataset\.state = unsaved \? "unsaved" : "saved"/);
  const previewFn = preview.slice(preview.indexOf("function previewAccessoryTransform()"), preview.indexOf('document.getElementById("accessory-apply")'));
  assert.match(previewFn, /setAccessorySaveState\(true\)/);
  const applyFn = preview.slice(preview.indexOf('document.getElementById("accessory-apply")'), preview.indexOf('document.getElementById("accessory-reset")'));
  assert.match(applyFn, /setAccessorySaveState\(false\)/);
  const discardFn = preview.slice(preview.indexOf('document.getElementById("accessory-discard")'), preview.indexOf('accessorySelect.addEventListener("change"'));
  assert.match(discardFn, /setAccessorySaveState\(false\)/);
});


test("P087 resets mapping state after a successful attach or removal", () => {
  const attachStart = preview.indexOf('document.getElementById("accessory-attach").addEventListener("click"');
  const attachEnd = preview.indexOf('document.getElementById("accessory-remove")', attachStart);
  const attachHandler = preview.slice(attachStart, attachEnd);
  assert.match(attachHandler, /accessoryHandles\.set\(assetId, \{handle, descriptor\}\);\s*setAccessorySaveState\(false\)/);
  const removeStart = preview.indexOf('document.getElementById("accessory-remove").addEventListener("click"');
  const removeEnd = preview.indexOf('const transformKinds', removeStart);
  const removeHandler = preview.slice(removeStart, removeEnd);
    assert.match(removeHandler, /accessoryHandles\\.delete\\(id\\);\\s*(?:resetAccessoryTransformInputs\\(\\);\\s*)?setAccessorySaveState\\(false\\)/);
});


test("P088 clears detached accessory transform values after removal", () => {
  const start = preview.indexOf('document.getElementById("accessory-remove").addEventListener("click"');
  const end = preview.indexOf('const transformKinds', start);
  const handler = preview.slice(start, end);
  assert.match(handler, /accessoryHandles\.delete\(id\);\s*resetAccessoryTransformInputs\(\);\s*setAccessorySaveState\(false\)/);
});
