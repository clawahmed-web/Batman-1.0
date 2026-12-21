import test from "node:test";
import assert from "node:assert/strict";
import { computeBatmanMotionPose, createBatmanMotionController, normalizeBatmanMotionState } from "../app/dashboard/static/avatar_motion.js";

test("state aliases normalize consistently and unknown states are rejected", () => {
  assert.equal(normalizeBatmanMotionState("PROCESSING"), "THINKING");
  assert.equal(normalizeBatmanMotionState("MUTED"), "STANDBY");
  assert.equal(normalizeBatmanMotionState("listening"), "LISTENING");
  assert.equal(normalizeBatmanMotionState("not-a-state"), null);
  assert.deepEqual(
    computeBatmanMotionPose({ time: 1.5, state: "MUTED" }),
    computeBatmanMotionPose({ time: 1.5, state: "STANDBY" })
  );
});

test("idle motion continuously drives torso, head, arms and legs", () => {
  const first = computeBatmanMotionPose({ time: 1.2, profileId: "alfred" });
  const later = computeBatmanMotionPose({ time: 3.7, profileId: "alfred" });
  for (const bone of ["hips", "spine", "chest", "head", "leftUpperArm", "rightUpperArm", "leftUpperLeg", "rightUpperLeg"]) {
    assert.ok(first[bone], `missing ${bone}`);
    assert.ok(Object.values(first[bone]).some((value) => value !== 0), `${bone} has no motion`);
    assert.notDeepEqual(first[bone], later[bone], `${bone} is frozen`);
  }
});

test("speaking adds restrained gesture pulses without freezing idle motion", () => {
  const idle = computeBatmanMotionPose({ time: 2.1, state: "IDLE", profileId: "jarvis" });
  const speaking = computeBatmanMotionPose({ time: 2.1, state: "SPEAKING", speaking: true, profileId: "jarvis" });
  assert.notDeepEqual(speaking.leftUpperArm, idle.leftUpperArm);
  assert.notDeepEqual(speaking.rightUpperArm, idle.rightUpperArm);
  assert.notDeepEqual(speaking.head, idle.head);
});

test("assistant motion styles differ while sharing the same motion states", () => {
  const jarvis = computeBatmanMotionPose({ time: 2.4, state: "SPEAKING", speaking: true, profileId: "jarvis" });
  const edith = computeBatmanMotionPose({ time: 2.4, state: "SPEAKING", speaking: true, profileId: "edith" });
  assert.notDeepEqual(jarvis.leftUpperArm, edith.leftUpperArm);
  assert.notDeepEqual(jarvis.head, edith.head);
});

test("listening, thinking and standby have distinct body language", () => {
  const listening = computeBatmanMotionPose({ time: 4, state: "LISTENING" });
  const thinking = computeBatmanMotionPose({ time: 4, state: "THINKING" });
  const standby = computeBatmanMotionPose({ time: 4, state: "STANDBY" });
  assert.notDeepEqual(listening.head, thinking.head);
  assert.notDeepEqual(listening.chest, standby.chest);
  assert.notDeepEqual(thinking.head, standby.head);
});

test("reduced motion scales every offset and outputs remain bounded", () => {
  const normal = computeBatmanMotionPose({ time: 3.2, state: "SPEAKING", speaking: true });
  const reduced = computeBatmanMotionPose({ time: 3.2, state: "SPEAKING", speaking: true, reducedMotion: true });
  for (const bone of Object.keys(normal)) {
    for (const axis of ["x", "y", "z"]) {
      assert.ok(Math.abs(reduced[bone][axis]) <= Math.abs(normal[bone][axis]) + 1e-12);
      assert.ok(Math.abs(normal[bone][axis]) <= 0.18);
    }
  }
});

test("unknown state and assistant fall back safely", () => {
  const unknown = computeBatmanMotionPose({ time: 1, state: "not-a-state", profileId: "unknown" });
  const idle = computeBatmanMotionPose({ time: 1, state: "IDLE", profileId: "unknown" });
  assert.deepEqual(unknown, idle);
});

test("state transitions blend continuously between previous and next motion", async () => {
  const { blendBatmanMotionPoses } = await import("../app/dashboard/static/avatar_motion.js");
  const from = { head: { x: 0, y: 0.1, z: 0 } };
  const to = { head: { x: 0.2, y: -0.1, z: 0.04 } };
  assert.deepEqual(blendBatmanMotionPoses(from, to, 0), from);
  assert.deepEqual(blendBatmanMotionPoses(from, to, 1), to);
  assert.deepEqual(blendBatmanMotionPoses(from, to, 0.5), {
    head: { x: 0.1, y: 0, z: 0.02 }
  });
});

class FakeEuler {
  constructor(x = 0, y = 0, z = 0, order = "XYZ") {
    Object.assign(this, { x, y, z, order });
  }
}

class FakeQuaternion {
  constructor(x = 0, y = 0, z = 0, w = 1) {
    Object.assign(this, { x, y, z, w });
  }
  clone() { return new FakeQuaternion(this.x, this.y, this.z, this.w); }
  copy(other) { Object.assign(this, other); return this; }
  multiply(q) {
    const ax = this.x, ay = this.y, az = this.z, aw = this.w;
    this.x = ax * q.w + aw * q.x + ay * q.z - az * q.y;
    this.y = ay * q.w + aw * q.y + az * q.x - ax * q.z;
    this.z = az * q.w + aw * q.z + ax * q.y - ay * q.x;
    this.w = aw * q.w - ax * q.x - ay * q.y - az * q.z;
    return this;
  }
  invert() {
    const norm = this.x ** 2 + this.y ** 2 + this.z ** 2 + this.w ** 2;
    this.x = -this.x / norm;
    this.y = -this.y / norm;
    this.z = -this.z / norm;
    this.w = this.w / norm;
    return this;
  }
  setFromEuler(e) {
    const c1 = Math.cos(e.x / 2), c2 = Math.cos(e.y / 2), c3 = Math.cos(e.z / 2);
    const s1 = Math.sin(e.x / 2), s2 = Math.sin(e.y / 2), s3 = Math.sin(e.z / 2);
    this.x = s1 * c2 * c3 + c1 * s2 * s3;
    this.y = c1 * s2 * c3 - s1 * c2 * s3;
    this.z = c1 * c2 * s3 + s1 * s2 * c3;
    this.w = c1 * c2 * c3 - s1 * s2 * s3;
    return this;
  }
}

test("controller restores the state that was active before speech", () => {
  const vrm = { humanoid: { getNormalizedBoneNode: () => null } };
  const controller = createBatmanMotionController(
    { Quaternion: FakeQuaternion, Euler: FakeEuler }, vrm, "jarvis", { reducedMotion: true }
  );
  assert.equal(controller.setState("LISTENING"), true);
  assert.equal(controller.getState(), "LISTENING");
  assert.equal(controller.setSpeaking(true), true);
  assert.equal(controller.getState(), "SPEAKING");
  assert.equal(controller.setSpeaking(false), true);
  assert.equal(controller.getState(), "LISTENING");
  assert.equal(controller.setState("THINKING"), true);
  assert.equal(controller.setSpeaking(true), true);
  assert.equal(controller.setSpeaking(false), true);
  assert.equal(controller.getState(), "THINKING");
  assert.equal(controller.setState("MUTED"), true);
  assert.equal(controller.getState(), "STANDBY");
  assert.equal(controller.setState("PROCESSING"), true);
  assert.equal(controller.getState(), "THINKING");
  assert.equal(controller.setState("invalid"), false);
  assert.equal(controller.getState(), "THINKING");
  controller.dispose();
});

test("motion controller applies reversible additive offsets over the source pose", () => {
  const nodes = new Map(["hips", "spine", "chest", "head", "leftUpperArm", "rightUpperArm"].map(
    (name) => [name, { quaternion: new FakeQuaternion() }]
  ));
  const vrm = { humanoid: { getNormalizedBoneNode: (name) => nodes.get(name) || null } };
  const controller = createBatmanMotionController(
    { Quaternion: FakeQuaternion, Euler: FakeEuler }, vrm, "jarvis", { reducedMotion: true }
  );
  const head = nodes.get("head");
  const identity = new FakeQuaternion();
  controller.update(1 / 60);
  assert.notDeepEqual(head.quaternion, identity);
  controller.beforeVrmUpdate();
  for (const axis of ["x", "y", "z", "w"]) {
    assert.ok(Math.abs(head.quaternion[axis] - identity[axis]) < 1e-10);
  }

  const sourcePose = new FakeQuaternion().setFromEuler(new FakeEuler(0.12, -0.08, 0.03));
  head.quaternion.copy(sourcePose);
  controller.update(1 / 60);
  controller.beforeVrmUpdate();
  for (const axis of ["x", "y", "z", "w"]) {
    assert.ok(Math.abs(head.quaternion[axis] - sourcePose[axis]) < 1e-10);
  }
  controller.dispose();
  assert.equal(controller.getBoneCount(), 0);
});

test("allowedBones restricts procedural motion to rig-approved nodes", () => {
  const nodes = new Map(["hips", "spine", "head", "leftUpperArm"].map(
    name => [name, { quaternion: new FakeQuaternion() }]
  ));
  const vrm = { humanoid: { getNormalizedBoneNode: name => nodes.get(name) || null } };
  const controller = createBatmanMotionController(
    { Quaternion: FakeQuaternion, Euler: FakeEuler }, vrm, "jarvis",
    { reducedMotion: true, allowedBones: ["hips", "spine", "head"] }
  );
  assert.equal(controller.getBoneCount(), 3);
  controller.update(1 / 60);
  assert.notDeepEqual(nodes.get("head").quaternion, new FakeQuaternion());
  assert.deepEqual(nodes.get("leftUpperArm").quaternion, new FakeQuaternion());
  controller.dispose();
});
