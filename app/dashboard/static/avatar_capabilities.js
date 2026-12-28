/**
 * Model-aware VRM capability inspection.
 * Reports only capabilities discoverable on the currently loaded asset.
 */
const REQUIRED_BONES = [
  "hips", "spine", "chest", "upperChest", "head",
  "leftShoulder", "rightShoulder", "leftUpperArm", "rightUpperArm",
  "leftLowerArm", "rightLowerArm", "leftUpperLeg", "rightUpperLeg"
];

const EXPRESSION_PRESETS = {
  happy: "happy",
  thinking: "surprised",
  concerned: "sad",
  focused: "angry",
  speaking: "aa",
  blinking: "blink"
};

function safeName(value) {
  return String(value || "").trim();
}

export function inspectBatmanVrmCapabilities(vrm) {
  if (!vrm || !vrm.scene) {
    throw new TypeError("A loaded VRM instance is required");
  }

  const bones = [];
  for (const name of REQUIRED_BONES) {
    try {
      if (vrm.humanoid && vrm.humanoid.getNormalizedBoneNode(name)) bones.push(name);
    } catch (_) {
      // A malformed or partial humanoid must not break the preview.
    }
  }

  const expressions = [];
  const manager = vrm.expressionManager;
  for (const [preset, expressionName] of Object.entries(EXPRESSION_PRESETS)) {
    try {
      if (manager && typeof manager.getExpression === "function" &&
          manager.getExpression(expressionName)) {
        expressions.push(preset);
      }
    } catch (_) {
      // Keep unsupported expressions out of the capability list.
    }
  }

  const meshes = new Set();
  const materials = new Set();
  vrm.scene.traverse((object) => {
    if (!object || !object.isMesh) return;
    const meshName = safeName(object.name);
    if (meshName) meshes.add(meshName);
    const list = Array.isArray(object.material)
      ? object.material
      : (object.material ? [object.material] : []);
    for (const material of list) {
      const materialName = safeName(material && material.name);
      if (materialName) materials.add(materialName);
    }
  });

  const materialNames = [...materials].sort();
  const materialMatches = {
    hair: materialNames.filter((name) => /hair/i.test(name)),
    eyes: materialNames.filter((name) => /eye|iris/i.test(name)),
    skin: materialNames.filter((name) => /skin|body|face/i.test(name)),
    outfit: materialNames.filter((name) => /cloth|outfit|shirt|jacket|suit|uniform/i.test(name))
  };

  return {
    bones: bones.sort(),
    expressions: expressions.sort(),
    meshes: [...meshes].sort(),
    materials: materialNames,
    materialMatches,
    supports: {
      height: true,
      shoulders: bones.some((name) => ["chest", "upperChest", "leftShoulder", "rightShoulder"].includes(name)),
      waist: bones.some((name) => ["spine", "hips"].includes(name)),
      faceShape: bones.includes("head"),
      musculature: bones.some((name) => /UpperArm|LowerArm|UpperLeg/.test(name)),
      hairColor: materialMatches.hair.length > 0,
      eyeColor: materialMatches.eyes.length > 0,
      skinColor: materialMatches.skin.length > 0,
      outfitColor: materialMatches.outfit.length > 0,
      proceduralBodyMotion: bones.includes("hips") && bones.includes("spine") &&
        bones.includes("chest") && bones.includes("head") &&
        bones.includes("leftUpperArm") && bones.includes("rightUpperArm"),
      hairMeshReplacement: false,
      outfitMeshReplacement: false
    }
  };
}

export function renderBatmanVrmCapabilities(container, report) {
  if (!container || !report) return;
  const supported = Object.entries(report.supports)
    .filter(([, available]) => available)
    .map(([name]) => name);
  const unavailable = Object.entries(report.supports)
    .filter(([, available]) => !available)
    .map(([name]) => name);
  const summary = [
    "MODEL CAPABILITIES",
    "Supported: " + (supported.join(", ") || "none detected"),
    "Unavailable: " + (unavailable.join(", ") || "none"),
    "Humanoid bones: " + (report.bones.join(", ") || "none detected"),
    "Expressions: " + (report.expressions.join(", ") || "none detected"),
    "Procedural body motion: " + (report.supports.proceduralBodyMotion ? "supported humanoid rig" : "required bones not detected"),
    "Meshes: " + (report.meshes.join(", ") || "unnamed"),
    "Materials: " + (report.materials.join(", ") || "unnamed")
  ];
  container.textContent = summary.join("\n");
  container.dataset.capabilities = JSON.stringify(report.supports);
}
