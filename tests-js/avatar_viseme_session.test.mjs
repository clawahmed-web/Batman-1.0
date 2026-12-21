import test from "node:test";
import assert from "node:assert/strict";
import { createBatmanVisemeGenerationGuard } from "../app/dashboard/static/avatar_viseme_session.js";

test("accepts only frames from the current speech generation", () => {
  const guard = createBatmanVisemeGenerationGuard();
  assert.equal(guard.current, 0);
  assert.equal(guard.accepts(0), true);
  assert.equal(guard.accepts(1), false);
  assert.equal(guard.set(1), true);
  assert.equal(guard.accepts(0), false);
  assert.equal(guard.accepts(1), true);
});

test("generation can only move forward and repeated current generation is safe", () => {
  const guard = createBatmanVisemeGenerationGuard(4);
  assert.equal(guard.set(4), true);
  assert.equal(guard.set(3), false);
  assert.equal(guard.current, 4);
  assert.equal(guard.set(5), true);
  assert.equal(guard.current, 5);
});

test("rejects unsafe, fractional, negative and non-numeric generation values", () => {
  const guard = createBatmanVisemeGenerationGuard();
  for (const value of [-1, 0.5, NaN, Infinity, "1", Number.MAX_SAFE_INTEGER + 1]) {
    assert.equal(guard.set(value), false);
    assert.equal(guard.accepts(value), false);
  }
  assert.equal(guard.current, 0);
});

test("invalid initial generation fails closed to zero", () => {
  const guard = createBatmanVisemeGenerationGuard(-5);
  assert.equal(guard.current, 0);
  assert.equal(guard.accepts(0), true);
});
