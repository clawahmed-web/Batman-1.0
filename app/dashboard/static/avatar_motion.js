const STATES = new Set(["IDLE", "LISTENING", "SPEAKING", "THINKING", "HAPPY", "CONCERNED", "FOCUSED", "STANDBY"]);

export function normalizeBatmanMotionState(value) {
  const requested = String(value || "").toUpperCase();
  const normalized = { PROCESSING: "THINKING", MUTED: "STANDBY" }[requested] || requested;
  return STATES.has(normalized) ? normalized : null;
}
const STYLES = {
  alfred: { tempo: 0.78, energy: 0.68, gesture: 0.55, poise: 0.72 },
  jarvis: { tempo: 1.00, energy: 0.82, gesture: 0.88, poise: 0.86 },
  edith: { tempo: 1.16, energy: 1.00, gesture: 0.96, poise: 0.58 },
  friday: { tempo: 1.08, energy: 0.76, gesture: 0.74, poise: 0.70 },
  ultron: { tempo: 0.68, energy: 0.92, gesture: 0.62, poise: 0.94 },
  vision: { tempo: 0.86, energy: 0.62, gesture: 0.50, poise: 0.92 },
  karen: { tempo: 0.96, energy: 0.72, gesture: 0.64, poise: 0.68 }
};
const DEFAULT_STYLE = { tempo: 0.94, energy: 0.76, gesture: 0.72, poise: 0.68 };
const clamp = (value, min, max) => Math.max(min, Math.min(max, value));

/**
 * Continuous, low-amplitude additive motion for a humanoid VRM.
 * Returns offsets, not absolute bone rotations: the imported model's base pose
 * and any source animation remain authoritative.
 */
export function computeBatmanMotionPose({
  time = 0,
  state = "IDLE",
  speaking = false,
  profileId = "alfred",
  reducedMotion = false
} = {}) {
  const t = Number.isFinite(time) ? Math.max(0, time) : 0;
  const normalizedState = normalizeBatmanMotionState(state) || "IDLE";
  const style = STYLES[String(profileId).toLowerCase()] || DEFAULT_STYLE;
  const scale = reducedMotion ? 0.28 : 1;
  const phase = t * style.tempo;
  const energy = style.energy;
  const sway = Math.sin(phase * 0.37);
  const breath = Math.sin(phase * 0.82 + 0.4);
  const secondaryBreath = Math.sin(phase * 0.41 + 1.1);
  const activeSpeech = Boolean(speaking) || normalizedState === "SPEAKING";
  const pulse = activeSpeech
    ? Math.pow(Math.max(0, Math.sin(phase * 1.31)), 7)
    : 0;
  const listening = normalizedState === "LISTENING" ? 1 : 0;
  const thinking = normalizedState === "THINKING" ? 1 : 0;
  const happy = normalizedState === "HAPPY" ? 1 : 0;
  const concerned = normalizedState === "CONCERNED" ? 1 : 0;
  const focused = normalizedState === "FOCUSED" ? 1 : 0;
  const standby = normalizedState === "STANDBY" ? 1 : 0;
  const gesture = pulse * style.gesture * energy;

  const pose = {
    hips: {
      x: scale * (breath * 0.003 - standby * 0.004),
      y: scale * sway * 0.012 * style.poise,
      z: scale * Math.sin(phase * 0.29 + 0.8) * 0.006
    },
    spine: {
      x: scale * (breath * 0.010 + listening * 0.006 - concerned * 0.006),
      y: scale * sway * 0.009,
      z: scale * Math.sin(phase * 0.33) * 0.006
    },
    chest: {
      x: scale * (breath * 0.016 + listening * 0.009 - concerned * 0.012 - standby * 0.012),
      y: scale * Math.sin(phase * 0.31 + 0.5) * 0.012,
      z: scale * Math.sin(phase * 0.27) * 0.008
    },
    upperChest: {
      x: scale * (breath * 0.008 + gesture * -0.025),
      y: scale * Math.sin(phase * 0.42 + 0.3) * 0.008,
      z: scale * Math.sin(phase * 0.24 + 0.7) * 0.006
    },
    head: {
      x: scale * (Math.sin(phase * 0.46 + 0.7) * 0.018 + listening * -0.018 + thinking * 0.035 + concerned * 0.025 + focused * -0.012 + gesture * -0.035),
      y: scale * (Math.sin(phase * 0.31) * 0.035 + thinking * 0.045 + gesture * 0.025),
      z: scale * (Math.sin(phase * 0.22 + 1.2) * 0.012 + happy * -0.012 + concerned * 0.018)
    },
    leftUpperArm: {
      x: scale * (Math.sin(phase * 0.52 + 0.4) * 0.012 + gesture * -0.13 + thinking * -0.025),
      y: scale * (gesture * -0.055 + happy * -0.018),
      z: scale * (Math.sin(phase * 0.39) * 0.010 + gesture * -0.045)
    },
    rightUpperArm: {
      x: scale * (Math.sin(phase * 0.49 + 1.3) * 0.012 + gesture * 0.12 + thinking * -0.012),
      y: scale * (gesture * 0.05 + happy * 0.018),
      z: scale * (Math.sin(phase * 0.36 + 0.8) * 0.010 + gesture * 0.04)
    },
    leftLowerArm: {
      x: scale * (gesture * -0.10 + thinking * -0.018),
      y: scale * gesture * -0.025,
      z: scale * gesture * -0.035
    },
    rightLowerArm: {
      x: scale * (gesture * 0.09),
      y: scale * gesture * 0.022,
      z: scale * gesture * 0.03
    },
    leftUpperLeg: {
      x: scale * (Math.sin(phase * 0.37 + 0.2) * 0.004 + sway * 0.003),
      y: scale * Math.sin(phase * 0.23) * 0.003,
      z: scale * Math.sin(phase * 0.31) * 0.003
    },
    rightUpperLeg: {
      x: scale * (Math.sin(phase * 0.37 + Math.PI + 0.2) * 0.004 + sway * 0.003),
      y: scale * Math.sin(phase * 0.23 + Math.PI) * 0.003,
      z: scale * Math.sin(phase * 0.31 + Math.PI) * 0.003
    }
  };

  for (const rotation of Object.values(pose)) {
    for (const axis of ["x", "y", "z"]) rotation[axis] = clamp(rotation[axis], -0.18, 0.18);
  }
  return pose;
}

export function blendBatmanMotionPoses(fromPose, toPose, weight) {
  const amount = clamp(Number.isFinite(weight) ? weight : 0, 0, 1);
  const result = {};
  for (const [bone, target] of Object.entries(toPose || {})) {
    const source = fromPose?.[bone] || target;
    result[bone] = {};
    for (const axis of ["x", "y", "z"]) {
      result[bone][axis] = source[axis] + (target[axis] - source[axis]) * amount;
    }
  }
  return result;
}

/**
 * Layers subtle motion over the currently evaluated VRM pose.
 * Call beforeVrmUpdate(), then vrm.update(delta), then update(delta).
 * This removes the previous additive offset before the source animation runs,
 * preventing cumulative rotation and allowing imported clips to keep control.
 */
export function createBatmanMotionController(THREE, vrm, profileId, options = {}) {
  if (!THREE?.Quaternion || !THREE?.Euler || !vrm?.humanoid) {
    throw new TypeError("A Three.js runtime and humanoid VRM are required");
  }
  const defaultNames = ["hips", "spine", "chest", "upperChest", "head",
    "leftUpperArm", "rightUpperArm", "leftLowerArm", "rightLowerArm",
    "leftUpperLeg", "rightUpperLeg"];
  const names = Array.isArray(options.allowedBones)
    ? defaultNames.filter((name) => options.allowedBones.includes(name))
    : defaultNames;
  const bones = new Map();
  for (const name of names) {
    const node = vrm.humanoid.getNormalizedBoneNode(name);
    if (node?.quaternion) {
      bones.set(name, {
        node,
        lastOffset: new THREE.Quaternion(),
        applied: false
      });
    }
  }
  let elapsed = 0;
  let state = "IDLE";
  let previousState = "IDLE";
  let transitionProgress = 1;
  let speaking = false;
  let resumeState = "IDLE";
  let disposed = false;
  const reducedMotion = options.reducedMotion ??
    Boolean(globalThis.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches);

  function beforeVrmUpdate() {
    if (disposed) return;
    for (const entry of bones.values()) {
      if (!entry.applied) continue;
      entry.node.quaternion.multiply(entry.lastOffset.clone().invert());
      entry.applied = false;
    }
  }

  function setState(nextState) {
    const value = normalizeBatmanMotionState(nextState);
    if (!value) return false;
    if (value === state) {
      speaking = value === "SPEAKING";
      return true;
    }
    previousState = state;
    if (value === "SPEAKING") {
      if (state !== "SPEAKING") resumeState = state;
      speaking = true;
    } else {
      speaking = false;
      resumeState = value;
    }
    state = value;
    transitionProgress = 0;
    return true;
  }

  function setSpeaking(active) {
    if (Boolean(active)) return setState("SPEAKING");
    if (state === "SPEAKING") return setState(resumeState || "IDLE");
    speaking = false;
    return true;
  }

  function update(delta) {
    if (disposed) return;
    const dt = clamp(Number.isFinite(delta) ? delta : 0, 0, 0.05);
    elapsed += dt;
    transitionProgress = Math.min(1, transitionProgress + dt / 0.32);
    const nextPose = computeBatmanMotionPose({
      time: elapsed, state, speaking, profileId, reducedMotion
    });
    const previousPose = transitionProgress < 1
      ? computeBatmanMotionPose({
          time: elapsed,
          state: previousState,
          speaking: previousState === "SPEAKING",
          profileId,
          reducedMotion
        })
      : nextPose;
    const blend = transitionProgress * transitionProgress * (3 - 2 * transitionProgress);
    const pose = transitionProgress < 1
      ? blendBatmanMotionPoses(previousPose, nextPose, blend)
      : nextPose;
    for (const [name, entry] of bones) {
      const value = pose[name];
      if (!value) continue;
      const offset = new THREE.Quaternion().setFromEuler(
        new THREE.Euler(value.x, value.y, value.z, "XYZ")
      );
      entry.node.quaternion.multiply(offset);
      entry.lastOffset.copy(offset);
      entry.applied = true;
    }
  }

  function dispose() {
    beforeVrmUpdate();
    disposed = true;
    bones.clear();
  }

  return {
    beforeVrmUpdate,
    update,
    setState,
    setSpeaking,
    dispose,
    getState: () => state,
    getBoneCount: () => bones.size
  };
}
