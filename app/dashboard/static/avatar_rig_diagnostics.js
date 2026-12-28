const CORE_GROUPS = {
  locomotion: ["hips", "spine", "head"],
  upperBody: ["chest", "leftUpperArm", "rightUpperArm"],
  lowerBody: ["leftUpperLeg", "rightUpperLeg"]
};
const OPTIONAL_BONES = [
  "upperChest", "neck", "leftEye", "rightEye", "jaw",
  "leftLowerArm", "rightLowerArm", "leftLowerLeg", "rightLowerLeg",
  "leftHand", "rightHand", "leftFoot", "rightFoot"
];

function safeBone(humanoid, name) {
  try { return Boolean(humanoid?.getNormalizedBoneNode?.(name)); }
  catch (_) { return false; }
}

/** Inspect a VRM rig and describe feature-safe fallbacks without mutating it. */
export function diagnoseBatmanHumanoidRig(vrm) {
  if (!vrm?.scene || !vrm?.humanoid) {
    return {
      validVrm: false,
      status: "unsupported",
      presentBones: [],
      missingCore: Object.values(CORE_GROUPS).flat(),
      missingOptional: OPTIONAL_BONES,
      features: {
        fullBodyMotion: false, upperBodyMotion: false, headAttention: false,
        eyeAttention: false, handGestures: false, legMotion: false
      },
      fallbacks: ["Use a static framed preview; do not start humanoid procedural animation."],
      warnings: ["The asset does not expose a usable VRM humanoid rig."]
    };
  }

  const all = [...new Set([...Object.values(CORE_GROUPS).flat(), ...OPTIONAL_BONES])];
  const presentBones = all.filter(name => safeBone(vrm.humanoid, name));
  const present = new Set(presentBones);
  const missingCore = Object.values(CORE_GROUPS).flat().filter(name => !present.has(name));
  const missingOptional = OPTIONAL_BONES.filter(name => !present.has(name));
  const locomotion = CORE_GROUPS.locomotion.every(name => present.has(name));
  const upperBody = CORE_GROUPS.upperBody.every(name => present.has(name));
  const lowerBody = CORE_GROUPS.lowerBody.every(name => present.has(name));
  const headAttention = present.has("head");
  const eyeAttention = present.has("leftEye") || present.has("rightEye");
  const handGestures = present.has("leftUpperArm") && present.has("rightUpperArm") &&
    present.has("leftLowerArm") && present.has("rightLowerArm");
  const features = {
    fullBodyMotion: locomotion && upperBody && lowerBody,
    upperBodyMotion: locomotion && upperBody,
    headAttention,
    eyeAttention,
    handGestures,
    legMotion: locomotion && lowerBody
  };
  const fallbacks = [];
  const warnings = [];
  if (!locomotion) {
    fallbacks.push("Disable procedural bone motion; retain the model's imported animation and camera framing.");
    warnings.push("Core hips/spine/head chain is incomplete.");
  } else if (!upperBody) {
    fallbacks.push("Use torso breathing and head movement only; skip arm gestures.");
  }
  if (!lowerBody) fallbacks.push("Skip leg motion; preserve imported lower-body animation.");
  if (!eyeAttention) fallbacks.push("Use subtle head-only attention; never synthesize missing eye bones.");
  if (!handGestures) fallbacks.push("Disable hand-specific gestures and keep arm movement conservative.");
  if (missingOptional.length) warnings.push("Optional humanoid bones are absent; affected features will be reduced.");
  return {
    validVrm: true,
    status: missingCore.length === 0 ? "full" : (locomotion ? "partial" : "limited"),
    presentBones,
    missingCore,
    missingOptional,
    features,
    fallbacks,
    warnings
  };
}

/** Return only the bones justified by the diagnostic report. */
export function selectBatmanMotionBones(report) {
  if (!report?.validVrm || !report.features?.headAttention ||
      !report.presentBones?.includes("hips") || !report.presentBones?.includes("spine")) return [];
  const present = new Set(report.presentBones);
  const selected = ["hips", "spine", "head"].filter(name => present.has(name));
  if (report.features.upperBodyMotion) {
    selected.push(...["chest", "upperChest"].filter(name => present.has(name)));
    selected.push(...["leftUpperArm", "rightUpperArm"].filter(name => present.has(name)));
    if (report.features.handGestures) {
      selected.push(...["leftLowerArm", "rightLowerArm"].filter(name => present.has(name)));
    }
  }
  if (report.features.legMotion) {
    selected.push(...["leftUpperLeg", "rightUpperLeg"].filter(name => present.has(name)));
  }
  return [...new Set(selected)];
}
