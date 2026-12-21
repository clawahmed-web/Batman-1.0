import test from "node:test";
import assert from "node:assert/strict";
import { computeBatmanAttentionTarget, createBatmanAttentionController } from "../app/dashboard/static/avatar_attention.js";

test("attention target is subtle, bounded and state-aware", () => {
  const idle = computeBatmanAttentionTarget({ time: 2, state: "IDLE" });
  const listening = computeBatmanAttentionTarget({ time: 2, state: "LISTENING" });
  const thinking = computeBatmanAttentionTarget({ time: 2, state: "THINKING" });
  const speaking = computeBatmanAttentionTarget({ time: 2, state: "SPEAKING" });
  assert.notDeepEqual(idle, listening);
  assert.notDeepEqual(listening, thinking);
  assert.notDeepEqual(thinking, speaking);
  for (const part of [idle.head, idle.eyes]) {
    assert.ok(Math.abs(part.yaw) <= 0.24);
    assert.ok(Math.abs(part.pitch) <= 0.18);
  }
});

test("reduced motion scales eye and head attention", () => {
  const normal = computeBatmanAttentionTarget({ time: 3, state: "THINKING" });
  const reduced = computeBatmanAttentionTarget({ time: 3, state: "THINKING", reducedMotion: true });
  for (const part of ["head", "eyes"]) for (const axis of ["yaw", "pitch"]) {
    assert.ok(Math.abs(reduced[part][axis]) <= Math.abs(normal[part][axis]) + 1e-12);
  }
});

test("head attention uses its own quieter target instead of double-scaling eye gaze", () => {
  const target = computeBatmanAttentionTarget({ time: 2, state: "THINKING" });
  assert.ok(Math.abs(target.head.yaw - target.eyes.yaw * (0.34 / 0.95)) < 1e-12);
  assert.ok(Math.abs(target.head.pitch - target.eyes.pitch / 0.90 * 0.30) < 1e-12);
  const nodes = new Map(["head", "leftEye", "rightEye"].map(name => [name, { quaternion: new FakeQuaternion() }]));
  const controller = createBatmanAttentionController({ Quaternion: FakeQuaternion, Euler: FakeEuler }, vrmFor(nodes));
  controller.setTarget("THINKING", false, 2);
  const applied = controller.getTarget();
  assert.deepEqual(applied.head, target.head);
  assert.deepEqual(applied.eyes, target.eyes);
  controller.dispose();
});

function vrmFor(nodes) {
  return { humanoid: { getNormalizedBoneNode: name => nodes.get(name) || null } };
}

class FakeEuler {
  constructor(x = 0, y = 0, z = 0, order = "XYZ") { Object.assign(this, { x, y, z, order }); }
}
class FakeQuaternion {
  constructor(x = 0, y = 0, z = 0, w = 1) { Object.assign(this, { x, y, z, w }); }
  clone() { return new FakeQuaternion(this.x, this.y, this.z, this.w); }
  copy(other) { Object.assign(this, other); return this; }
  multiply(q) {
    const ax=this.x, ay=this.y, az=this.z, aw=this.w;
    this.x=ax*q.w+aw*q.x+ay*q.z-az*q.y;
    this.y=ay*q.w+aw*q.y+az*q.x-ax*q.z;
    this.z=az*q.w+aw*q.z+ax*q.y-ay*q.x;
    this.w=aw*q.w-ax*q.x-ay*q.y-az*q.z;
    return this;
  }
  invert() {
    const n=this.x**2+this.y**2+this.z**2+this.w**2;
    this.x=-this.x/n; this.y=-this.y/n; this.z=-this.z/n; this.w=this.w/n;
    return this;
  }
  setFromEuler(e) {
    const c1=Math.cos(e.x/2),c2=Math.cos(e.y/2),c3=Math.cos(e.z/2);
    const s1=Math.sin(e.x/2),s2=Math.sin(e.y/2),s3=Math.sin(e.z/2);
    this.x=s1*c2*c3+c1*s2*s3; this.y=c1*s2*c3-s1*c2*s3;
    this.z=c1*c2*s3+s1*s2*c3; this.w=c1*c2*c3-s1*s2*s3;
    return this;
  }
}

test("controller layers gaze over source animation and restores the exact source pose", () => {
  const nodes = new Map(["head", "leftEye", "rightEye"].map(name => [name, { quaternion: new FakeQuaternion() }]));
  const vrm = { humanoid: { getNormalizedBoneNode: name => nodes.get(name) || null } };
  const controller = createBatmanAttentionController({ Quaternion: FakeQuaternion, Euler: FakeEuler }, vrm);
  const head = nodes.get("head");
  const identity = new FakeQuaternion();
  controller.update(1/60, "LISTENING", false);
  assert.notDeepEqual(head.quaternion, identity);
  controller.beforeVrmUpdate();
  for (const axis of ["x","y","z","w"]) assert.ok(Math.abs(head.quaternion[axis]-identity[axis]) < 1e-10);

  const source = new FakeQuaternion().setFromEuler(new FakeEuler(0.11,-0.07,0.04));
  head.quaternion.copy(source);
  controller.update(1/60, "THINKING", false);
  controller.beforeVrmUpdate();
  for (const axis of ["x","y","z","w"]) assert.ok(Math.abs(head.quaternion[axis]-source[axis]) < 1e-10);
  controller.dispose();
  assert.equal(controller.getBoneCount(), 0);
});

test("controller safely supports VRMs without eye bones", () => {
  const head = { quaternion: new FakeQuaternion() };
  const vrm = { humanoid: { getNormalizedBoneNode: name => name === "head" ? head : null } };
  const controller = createBatmanAttentionController({ Quaternion: FakeQuaternion, Euler: FakeEuler }, vrm);
  assert.equal(controller.getBoneCount(), 1);
  controller.update(1/60, "IDLE", false);
  controller.beforeVrmUpdate();
  controller.dispose();
});
