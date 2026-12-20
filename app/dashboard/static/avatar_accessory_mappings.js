import { validateBatmanAccessoryDescriptor } from "./avatar_accessory_attachment.js";

const PROFILE_ID = /^[a-z][a-z0-9_-]{0,31}$/;
const SHA256 = /^[a-f0-9]{64}$/;

export function batmanAccessoryMappingKey(profileId, modelSha256, assetSha256) {
  if (!PROFILE_ID.test(profileId || "") || !SHA256.test(modelSha256 || "") || !SHA256.test(assetSha256 || ""))
    throw new TypeError("A valid profile, model hash and asset hash are required");
  return "batman.avatar-accessory.v1:" + profileId + ":" + modelSha256 + ":" + assetSha256;
}

export function saveBatmanAccessoryMapping(storage, descriptor) {
  if (!storage || typeof storage.setItem !== "function") throw new TypeError("Persistent storage is unavailable");
  const clean = validateBatmanAccessoryDescriptor(descriptor, descriptor.profileId, descriptor.compatibleModelSha256);
  const key = batmanAccessoryMappingKey(clean.profileId, clean.compatibleModelSha256, clean.assetSha256);
  storage.setItem(key, JSON.stringify(clean));
  return clean;
}

export function loadBatmanAccessoryMapping(storage, profileId, modelSha256, assetSha256) {
  if (!storage || typeof storage.getItem !== "function") throw new TypeError("Persistent storage is unavailable");
  const key = batmanAccessoryMappingKey(profileId, modelSha256, assetSha256);
  const raw = storage.getItem(key);
  if (raw == null) return null;
  try {
    const parsed = JSON.parse(raw);
    return validateBatmanAccessoryDescriptor(parsed, profileId, modelSha256).assetSha256 === assetSha256
      ? validateBatmanAccessoryDescriptor(parsed, profileId, modelSha256)
      : null;
  } catch {
    if (typeof storage.removeItem === "function") storage.removeItem(key);
    return null;
  }
}

export function removeBatmanAccessoryMapping(storage, profileId, modelSha256, assetSha256) {
  const key = batmanAccessoryMappingKey(profileId, modelSha256, assetSha256);
  if (storage && typeof storage.removeItem === "function") storage.removeItem(key);
}
