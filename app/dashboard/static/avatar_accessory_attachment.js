/**
 * P077: attach only rigid, locally loaded GLB accessories through an explicit
 * model-hash-bound descriptor. No network loading or inferred bone mapping.
 */
const PROFILE_ID = /^[a-z][a-z0-9_-]{0,31}$/;
const SHA256 = /^[a-f0-9]{64}$/;
const ANCHORS = new Set([
  "head", "hips", "chest", "upperChest", "spine",
  "leftShoulder", "rightShoulder"
]);
const finiteVector = (value, fallback, min, max) => {
  const source = value || fallback;
  if (!source || !["x", "y", "z"].every((key) =>
    Number.isFinite(source[key]) && source[key] >= min && source[key] <= max
  )) throw new TypeError("Accessory transform is outside the permitted range");
  return { x: source.x, y: source.y, z: source.z };
};

export function validateBatmanAccessoryDescriptor(descriptor, activeProfile, modelSha256) {
  if (!descriptor || typeof descriptor !== "object") throw new TypeError("Accessory mapping is required");
  if (!PROFILE_ID.test(activeProfile || "") || descriptor.profileId !== activeProfile)
    throw new Error("Accessory belongs to a different assistant profile");
  if (!SHA256.test(modelSha256 || "") || descriptor.compatibleModelSha256 !== modelSha256)
    throw new Error("Accessory is not approved for this exact VRM model");
  if (!ANCHORS.has(descriptor.anchorBone)) throw new Error("Unsupported accessory anchor");
  if (!SHA256.test(descriptor.assetSha256 || "")) throw new Error("Accessory asset hash is required");
  return Object.freeze({
    profileId: activeProfile,
    compatibleModelSha256: modelSha256,
    assetSha256: descriptor.assetSha256,
    anchorBone: descriptor.anchorBone,
    position: finiteVector(descriptor.position, { x: 0, y: 0, z: 0 }, -2, 2),
    rotation: finiteVector(descriptor.rotation, { x: 0, y: 0, z: 0 }, -Math.PI * 2, Math.PI * 2),
    scale: finiteVector(descriptor.scale, { x: 1, y: 1, z: 1 }, 0.01, 4)
  });
}

/**
 * accessoryGltf must already be loaded from the verified local catalog.
 * The returned disposer detaches and disposes only cloned resources.
 */
export function attachBatmanAccessory({ vrm, accessoryGltf, descriptor, catalogRecord, profileId, modelSha256 }) {
  const mapping = validateBatmanAccessoryDescriptor(descriptor, profileId, modelSha256);
  if (!catalogRecord || catalogRecord.profile_id !== profileId ||
      catalogRecord.sha256 !== mapping.assetSha256 ||
      catalogRecord.compatible_model_sha256 !== modelSha256 ||
      catalogRecord.attachment_status !== "catalogued_not_attached") {
    throw new Error("Accessory catalog record does not authorize this profile/model/asset combination");
  }
  if (!vrm || !vrm.humanoid || !vrm.scene || !accessoryGltf || !accessoryGltf.scene)
    throw new TypeError("Loaded VRM and accessory GLTF are required");
  const anchor = vrm.humanoid.getNormalizedBoneNode(mapping.anchorBone);
  if (!anchor || typeof anchor.add !== "function") throw new Error("The selected model has no compatible anchor bone");

  let unsafe = false;
  accessoryGltf.scene.traverse((node) => {
    if (node.isSkinnedMesh || (node.morphTargetInfluences && node.morphTargetInfluences.length))
      unsafe = true;
    if (node.isMesh && (!node.geometry || !node.material))
      unsafe = true;
  });
  if (unsafe) throw new Error("Only rigid mesh accessories with explicit bone mapping are supported");

  const instance = accessoryGltf.scene.clone(true);
  const ownedGeometries = new Set();
  const ownedMaterials = new Set();
  const ownedTextures = new Set();
  const textureCopies = new Map();
  function cloneTexture(texture) {
    if (!texture?.isTexture) return texture;
    if (textureCopies.has(texture)) return textureCopies.get(texture);
    const copy = texture.clone();
    copy.needsUpdate = true;
    textureCopies.set(texture, copy);
    ownedTextures.add(copy);
    return copy;
  }
  function cloneMaterial(material) {
    const copy = material.clone();
    ownedMaterials.add(copy);
    for (const [key, value] of Object.entries(copy)) {
      if (value?.isTexture) copy[key] = cloneTexture(value);
    }
    for (const uniform of Object.values(copy.uniforms || {})) {
      const value = uniform?.value;
      if (value?.isTexture) uniform.value = cloneTexture(value);
      else if (Array.isArray(value)) uniform.value = value.map(cloneTexture);
    }
    return copy;
  }
  instance.traverse((node) => {
    if (!node.isMesh) return;
    node.geometry = node.geometry.clone();
    ownedGeometries.add(node.geometry);
    const materials = Array.isArray(node.material) ? node.material : [node.material];
    const clones = materials.map(cloneMaterial);
    node.material = Array.isArray(node.material) ? clones : clones[0];
  });
  instance.position.set(mapping.position.x, mapping.position.y, mapping.position.z);
  instance.rotation.set(mapping.rotation.x, mapping.rotation.y, mapping.rotation.z);
  instance.scale.set(mapping.scale.x, mapping.scale.y, mapping.scale.z);
  instance.userData = { ...(instance.userData || {}), batmanAccessory: true, profileId, assetSha256: mapping.assetSha256 };
  anchor.add(instance);

  let detached = false;
  return {
    object: instance,
    detach() {
      if (detached) return false;
      detached = true;
      if (instance.parent) instance.parent.remove(instance);
      for (const geometry of ownedGeometries) geometry.dispose();
      for (const material of ownedMaterials) material.dispose();
      for (const texture of ownedTextures) texture.dispose();
      return true;
    }
  };
}
