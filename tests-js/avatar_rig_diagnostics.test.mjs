import test from "node:test";
import assert from "node:assert/strict";
import { diagnoseBatmanHumanoidRig } from "../app/dashboard/static/avatar_rig_diagnostics.js";

function rig(names) {
  const available = new Set(names);
  return { scene: {}, humanoid: { getNormalizedBoneNode(name) {
    if (name === "throws") throw new Error("bad bone");
    return available.has(name) ? { name } : null;
  } } };
}

test("full humanoid reports all supported motion layers", () => {
  const report = diagnoseBatmanHumanoidRig(rig([
    "hips","spine","head","chest","leftUpperArm","rightUpperArm",
    "leftUpperLeg","rightUpperLeg","leftLowerArm","rightLowerArm","leftEye","rightEye"
  ]));
  assert.equal(report.status, "full");
  assert.equal(report.features.fullBodyMotion, true);
  assert.equal(report.features.eyeAttention, true);
  assert.deepEqual(report.missingCore, []);
});

test("partial rig selects safe fallbacks instead of pretending full support", () => {
  const report = diagnoseBatmanHumanoidRig(rig(["hips","spine","head","chest","leftUpperArm","rightUpperArm"]));
  assert.equal(report.status, "partial");
  assert.equal(report.features.upperBodyMotion, true);
  assert.equal(report.features.fullBodyMotion, false);
  assert.equal(report.features.legMotion, false);
  assert.ok(report.fallbacks.some(item => item.includes("leg motion")));
});

test("missing head/spine disables procedural motion and preserves imported animation", () => {
  const report = diagnoseBatmanHumanoidRig(rig(["hips","chest"]));
  assert.equal(report.status, "limited");
  assert.equal(report.features.fullBodyMotion, false);
  assert.ok(report.fallbacks.some(item => item.includes("imported animation")));
});

test("non-VRM assets fail closed with a useful fallback", () => {
  const report = diagnoseBatmanHumanoidRig({ scene: {} });
  assert.equal(report.validVrm, false);
  assert.equal(report.status, "unsupported");
  assert.equal(report.features.headAttention, false);
});

import { selectBatmanMotionBones } from "../app/dashboard/static/avatar_rig_diagnostics.js";

test("motion bone selection disables unsafe layers and preserves supported core motion", () => {
  const partial = diagnoseBatmanHumanoidRig(rig(["hips","spine","head","chest","leftUpperArm","rightUpperArm"]));
  assert.deepEqual(selectBatmanMotionBones(partial), ["hips","spine","head","chest","leftUpperArm","rightUpperArm"]);
  const limited = diagnoseBatmanHumanoidRig(rig(["hips","chest"]));
  assert.deepEqual(selectBatmanMotionBones(limited), []);
});
