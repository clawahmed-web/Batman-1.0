import test from "node:test";
import assert from "node:assert/strict";
import { computeBatmanExpressionWeights, computeBatmanVisemeWeights, createBatmanExpressionController } from "../app/dashboard/static/avatar_expression.js";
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
  controller.setVisemeFrame([0.8, 0.7, 0.1]);
  controller.update(0.05, "thinking", 0, 0.7);
  assert.ok(values.get("aa") > 0 && values.get("ee") > 0 && values.get("blink") > 0 && values.get("surprised") > 0);
  controller.setVisemeFrame([0, 0, 0]);
  controller.update(0.05, "thinking", 0, 0);
  assert.ok(values.get("aa") < 0.32 && values.get("surprised") > 0);
  controller.dispose();
});
test("invalid managers are rejected and channel values are clamped", () => {
  assert.throws(() => createBatmanExpressionController(null, mapping), /expression manager/);
  const values = new Map();
  const controller = createBatmanExpressionController({ setValue: (name, value) => values.set(name, value) }, mapping, { transitionSeconds: 0 });
  controller.update(0.1, "happy", 2, -1);
  controller.setVisemeFrame([4, 2, -3]);
  controller.update(0.1, "happy", 0, -1);
  assert.ok(values.get("aa") <= 1 && values.get("aa") >= 0);
  assert.ok(values.get("blink") <= 1 && values.get("blink") >= 0);
  controller.dispose();
});

test("audio viseme frames produce distinct bounded VRM mouth shapes", () => {
  const open = computeBatmanVisemeWeights([0.9, 0.95, 0]);
  const spread = computeBatmanVisemeWeights([0.9, 0.25, 0.9]);
  const rounded = computeBatmanVisemeWeights([0.9, 0.25, -0.9]);
  assert.ok(open.aa > open.ih);
  assert.ok(spread.ee > spread.oh);
  assert.ok(rounded.oh > rounded.ee);
  for (const weights of [open, spread, rounded]) {
    for (const value of Object.values(weights)) assert.ok(value >= 0 && value <= 1);
  }
});

test("silence and malformed viseme frames close every mouth channel", () => {
  assert.deepEqual(computeBatmanVisemeWeights([0, 0.9, 0.8]), {aa:0, ih:0, ou:0, ee:0, oh:0});
  assert.deepEqual(computeBatmanVisemeWeights([1, NaN, 0]), {aa:0, ih:0, ou:0, ee:0, oh:0});
  assert.deepEqual(computeBatmanVisemeWeights(null), {aa:0, ih:0, ou:0, ee:0, oh:0});
});

test("setVisemeFrame accepts the playback tuple and decays smoothly to silence", () => {
  const values = new Map();
  const controller = createBatmanExpressionController({setValue:(name,value)=>values.set(name,value)}, mapping);
  assert.equal(controller.setVisemeFrame([0.8, 0.9, -0.1]), true);
  controller.update(0.05, "neutral");
  assert.ok(values.get("aa") > 0);
  controller.setVisemeFrame([0,0,0]);
  controller.update(0.05, "neutral");
  assert.ok(values.get("aa") > 0);
  for(let i=0;i<100;i++) controller.update(0.05, "neutral");
  assert.ok(values.get("aa") < 0.001);
  controller.dispose();
});


test("malformed expression mappings are ignored without crashing the controller", () => {
  assert.deepEqual(computeBatmanExpressionWeights("happy", null), {});
  assert.deepEqual(computeBatmanExpressionWeights("happy", []), {});
  assert.deepEqual(computeBatmanExpressionWeights("happy", {
    missing: null,
    wrongShape: "happy",
    noWeight: ["happy"],
    invalidWeight: ["sad", NaN],
    happy: ["joy", 2]
  }), { joy: 1 });
  const values = new Map();
  const controller = createBatmanExpressionController(
    { setValue: (name, value) => values.set(name, value) },
    { broken: null, valid: ["happy", 0.2] }
  );
  controller.update(0.05, "valid");
  assert.ok(values.get("happy") > 0);
  controller.dispose();
});

test("disposal attempts every channel and permanently closes a failing manager", () => {
  const attempted = [];
  const manager = {
    setValue(name, value) {
      attempted.push([name, value]);
      if (name === "ih" && value === 0) throw new Error("manager already tearing down");
    }
  };
  const controller = createBatmanExpressionController(manager, mapping);
  controller.setVisemeFrame([0.8, 0.9, 0.2]);
  controller.update(0.05, "happy");
  const managedCount = Object.keys(controller.getWeights()).length;
  const zeroWritesBeforeDispose = attempted.filter(([, value]) => value === 0).length;
  const failed = controller.dispose();
  assert.ok(failed.includes("ih"));
  assert.equal(
    attempted.filter(([, value]) => value === 0).length - zeroWritesBeforeDispose,
    managedCount
  );
  const count = attempted.length;
  assert.deepEqual(controller.getWeights(), {});
  assert.equal(controller.setVisemeFrame([1, 1, 1]), false);
  assert.equal(controller.setTarget("concerned"), false);
  controller.update(0.1, "concerned");
  assert.equal(attempted.length, count);
  assert.deepEqual(controller.dispose(), []);
});
