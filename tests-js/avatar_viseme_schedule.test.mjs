import test from "node:test";
import assert from "node:assert/strict";
import { createBatmanVisemeScheduler } from "../app/dashboard/static/avatar_viseme_schedule.js";

test("rejects malformed and non-finite schedules", () => {
  const clock = createBatmanVisemeScheduler();
  assert.equal(clock.push("bad", 0.02, 10), false);
  assert.equal(clock.push([[0.5, NaN, 0]], 0.02, 10), false);
  assert.equal(clock.size, 0);
});

test("samples frames against audible time and clears after playback", () => {
  const clock = createBatmanVisemeScheduler();
  assert.equal(clock.push([[0.2, 0.3, 0.1], [0.8, 0.9, -0.4]], 0.02, 10), true);
  assert.deepEqual(clock.sample(9.99), null);
  assert.deepEqual(clock.sample(10), [0.2, 0.3, 0.1]);
  assert.deepEqual(clock.sample(10.02), [0.8, 0.9, -0.4]);
  assert.deepEqual(clock.sample(10.1), null);
  assert.equal(clock.size, 0);
});

test("appends contiguous batches instead of replacing the audible schedule", () => {
  const clock = createBatmanVisemeScheduler();
  clock.push([[0.1, 0.2, 0]], 0.02, 20);
  clock.push([[0.9, 0.8, 0]], 0.02, 20.02);
  assert.deepEqual(clock.sample(20.02), [0.9, 0.8, 0]);
  assert.equal(clock.size, 2);
});

test("clamps viseme values and bounds queued frames", () => {
  const clock = createBatmanVisemeScheduler({ maxFrames: 32 });
  clock.push([[2, -1, -4], ...Array.from({ length: 100 }, () => [0.5, 0.5, 0.5])], 0.02, 1);
  assert.equal(clock.size, 32);
  assert.deepEqual(clock.sample(1), [1, 0, -1]);
});

test("drops fully late batches instead of rewinding already sampled speech", () => {
  const clock = createBatmanVisemeScheduler();
  clock.push([[0.1, 0.2, 0], [0.3, 0.4, 0], [0.5, 0.6, 0]], 0.02, 30);
  assert.deepEqual(clock.sample(30.02), [0.3, 0.4, 0]);
  assert.equal(clock.push([[0.9, 0.9, 0]], 0.02, 30), false);
  assert.deepEqual(clock.sample(30.04), [0.5, 0.6, 0]);
});

test("trims elapsed prefix from a partially late batch", () => {
  const clock = createBatmanVisemeScheduler();
  clock.push([[0.1, 0.1, 0], [0.3, 0.3, 0], [0.5, 0.5, 0]], 0.02, 40);
  assert.deepEqual(clock.sample(40.02), [0.3, 0.3, 0]);
  assert.equal(clock.push([[0.2, 0.2, 0], [0.8, 0.7, 0]], 0.02, 40), true);
  assert.deepEqual(clock.sample(40.02), [0.8, 0.7, 0]);
  assert.deepEqual(clock.sample(40.04), [0.5, 0.5, 0]);
});

test("does not rewind after a backwards wall-clock adjustment", () => {
  const clock = createBatmanVisemeScheduler();
  clock.push([[0.2, 0.2, 0], [0.7, 0.7, 0]], 0.02, 50);
  assert.deepEqual(clock.sample(50.02), [0.7, 0.7, 0]);
  assert.deepEqual(clock.sample(50.01), null);
  assert.deepEqual(clock.sample(50.04), null);
});
