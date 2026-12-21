import test from "node:test";
import assert from "node:assert/strict";
import { computeBatmanExpressionWeights, createBatmanExpressionController } from "../app/dashboard/static/avatar_expression.js";
const mapping = { happy: ["happy", 0.18], thinking: ["surprised", 0.10], concerned: ["sad", 0.12], focused: ["angry", 0.10] };

test("expression targets are mutually exclusive, bounded and neutral-safe", () => {
  assert.deepEqual(computeBatmanExpressionWeights("happy", mapping), { happy: 0.18, surprised: 0, sad: 0, angry: 0 });
  assert.deepEqual(computeBatmanExpressionWeights("unknown", mapping), { happy: 0, surprised: 0, sad: 0, angry: 0 });
});
test("emotion transitions converge smoothly without snapping", () => {
  const values = new Map();
  const controller = createBatmanExpressionController({ setValue: (name, value) => values.set(name, value) }, mapping);
  controller.update(1 / 60, "happy", 0, 0);
  assert.ok(values.get("happy") > 0 && values.get("happy") < 0.18);
  for (let i = 0; i < 120; i++) controller.update(1 / 60, "happy", 0, 0);
  assert.ok(Math.abs(values.get("happy") - 0.18) < 0.001);
  controller.update(1 / 60, "concerned", 0, 0);
  assert.ok(values.get("happy") > 0 && values.get("sad") > 0);
  controller.dispose();
  assert.equal(values.get("happy"), 0);
});
test("speech mouth and blink channels stay independent from emotion blending", () => {
  const values = new Map();
  const controller = createBatmanExpressionController({ setValue: (name, value) => values.set(name, value) }, mapping);
  controller.update(0.05, "thinking", 0.32, 0.7);
  assert.ok(values.get("aa") > 0 && values.get("blink") > 0 && values.get("surprised") > 0);
  controller.update(0.05, "thinking", 0, 0);
  assert.ok(values.get("aa") < 0.32 && values.get("surprised") > 0);
  controller.dispose();
});
test("invalid managers are rejected and channel values are clamped", () => {
  assert.throws(() => createBatmanExpressionController(null, mapping), /expression manager/);
  const values = new Map();
  const controller = createBatmanExpressionController({ setValue: (name, value) => values.set(name, value) }, mapping, { transitionSeconds: 0 });
  controller.update(0.1, "happy", 2, -1);
  assert.ok(values.get("aa") <= 1 && values.get("aa") >= 0);
  assert.ok(values.get("blink") <= 1 && values.get("blink") >= 0);
  controller.dispose();
});
