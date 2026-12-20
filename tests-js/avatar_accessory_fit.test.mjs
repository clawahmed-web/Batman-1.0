import test from "node:test";
import assert from "node:assert/strict";
import { diagnoseBatmanAccessoryFit } from "../app/dashboard/static/avatar_accessory_fit.js";

test("reports a normal accessory-to-avatar size ratio without claiming collision validation", () => {
  const result = diagnoseBatmanAccessoryFit({
    avatarSize:{x:0.6,y:1.8,z:0.4},
    accessorySize:{x:0.18,y:0.22,z:0.12}
  });
  assert.equal(result.status,"ok");
  assert.match(result.message,/heuristic/);
  assert.match(result.message,/visually/);
});
test("warns when an accessory is oversized or unusually tiny", () => {
  assert.equal(diagnoseBatmanAccessoryFit({
    avatarSize:{x:1,y:2,z:1}, accessorySize:{x:1,y:1,z:1}
  }).status,"warning");
  assert.equal(diagnoseBatmanAccessoryFit({
    avatarSize:{x:1,y:2,z:1}, accessorySize:{x:0.001,y:0.002,z:0.001}
  }).status,"warning");
});
test("rejects invalid or zero bounds instead of returning a misleading result", () => {
  assert.throws(() => diagnoseBatmanAccessoryFit({
    avatarSize:{x:0,y:2,z:1}, accessorySize:{x:1,y:1,z:1}
  }),/finite positive/);
});
