const clamp = (value, min, max) => Math.max(min, Math.min(max, value));

export function computeBatmanAttentionTarget({ time = 0, state = "IDLE", speaking = false, reducedMotion = false } = {}) {
  const t = Number.isFinite(time) ? Math.max(0, time) : 0;
  const normalized = String(state || "IDLE").toUpperCase();
  const activeSpeech = Boolean(speaking) || normalized === "SPEAKING";
  const idleYaw = Math.sin(t * 0.31) * 0.10 + Math.sin(t * 0.13 + 0.8) * 0.035;
  const idlePitch = Math.sin(t * 0.23 + 0.4) * 0.035;
  let yaw = idleYaw;
  let pitch = idlePitch;
  if (normalized === "LISTENING") { yaw *= 0.35; pitch += 0.045; }
  if (normalized === "THINKING" || normalized === "PROCESSING") { yaw = -0.18 + idleYaw * 0.18; pitch = 0.13 + idlePitch * 0.2; }
  if (normalized === "FOCUSED") { yaw *= 0.2; pitch = -0.025 + idlePitch * 0.15; }
  if (normalized === "STANDBY" || normalized === "MUTED") { yaw *= 0.35; pitch = -0.035 + idlePitch * 0.2; }
  if (activeSpeech) { yaw *= 0.45; pitch = 0.015 + Math.sin(t * 1.7) * 0.025; }
  const scale = reducedMotion ? 0.28 : 1;
  return {
    head: { yaw: clamp(yaw * 0.34 * scale, -0.10, 0.10), pitch: clamp(pitch * 0.30 * scale, -0.075, 0.075) },
    eyes: { yaw: clamp(yaw * 0.95 * scale, -0.24, 0.24), pitch: clamp(pitch * 0.90 * scale, -0.18, 0.18) }
  };
}

/**
 * Adds subtle state-aware gaze to normalized VRM head/eye bones.
 * Offsets are removed before vrm.update() and reapplied afterwards so
 * imported clips remain authoritative and rotations never accumulate.
 */
export function createBatmanAttentionController(THREE, vrm, options = {}) {
  if (!THREE?.Quaternion || !THREE?.Euler || !vrm?.humanoid) {
    throw new TypeError("A Three.js runtime and humanoid VRM are required");
  }
  const reducedMotion = options.reducedMotion ?? Boolean(globalThis.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches);
  const names = [
    ["head", "head"], ["leftEye", "eyes"], ["rightEye", "eyes"]
  ];
  const bones = new Map();
  for (const [name, kind] of names) {
    const node = vrm.humanoid.getNormalizedBoneNode(name);
    if (node?.quaternion) bones.set(name, { node, kind, lastOffset: new THREE.Quaternion(), applied: false });
  }
  let elapsed = 0;
  let eyeYaw = 0;
  let eyePitch = 0;
  let headYaw = 0;
  let headPitch = 0;
  let targetEyeYaw = 0;
  let targetEyePitch = 0;
  let targetHeadYaw = 0;
  let targetHeadPitch = 0;
  let disposed = false;

  function setTarget(state = "IDLE", speaking = false, time = elapsed) {
    const target = computeBatmanAttentionTarget({ time, state, speaking, reducedMotion });
    targetEyeYaw = target.eyes.yaw;
    targetEyePitch = target.eyes.pitch;
    targetHeadYaw = target.head.yaw;
    targetHeadPitch = target.head.pitch;
    return target;
  }
  function beforeVrmUpdate() {
    if (disposed) return;
    for (const entry of bones.values()) {
      if (!entry.applied) continue;
      entry.node.quaternion.multiply(entry.lastOffset.clone().invert());
      entry.applied = false;
    }
  }
  function update(delta, state = "IDLE", speaking = false) {
    if (disposed) return;
    const dt = clamp(Number.isFinite(delta) ? delta : 0, 0, 0.05);
    elapsed += dt;
    const target = setTarget(state, speaking, elapsed);
    const blend = 1 - Math.exp(-dt * 5.5);
    eyeYaw += (targetEyeYaw - eyeYaw) * blend;
    eyePitch += (targetEyePitch - eyePitch) * blend;
    headYaw += (targetHeadYaw - headYaw) * blend;
    headPitch += (targetHeadPitch - headPitch) * blend;
    for (const entry of bones.values()) {
      const isHead = entry.kind === "head";
      const yaw = isHead ? headYaw : eyeYaw;
      const pitch = isHead ? headPitch : eyePitch;
      const offset = new THREE.Quaternion().setFromEuler(
        new THREE.Euler(pitch, yaw, 0, "YXZ")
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
    beforeVrmUpdate, update, setTarget, dispose,
    getBoneCount: () => bones.size,
    getTarget: () => ({
      yaw: targetEyeYaw,
      pitch: targetEyePitch,
      eyes: { yaw: targetEyeYaw, pitch: targetEyePitch },
      head: { yaw: targetHeadYaw, pitch: targetHeadPitch }
    })
  };
}
