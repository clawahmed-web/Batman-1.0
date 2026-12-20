/**
 * P080: conservative size-ratio diagnostics for a rigid accessory preview.
 * This is a heuristic, not collision detection or a guarantee of visual fit.
 */
function dimensions(value, label) {
  if (!value || !["x", "y", "z"].every((axis) => Number.isFinite(value[axis]) && value[axis] > 0))
    throw new TypeError(label + " bounds must have finite positive dimensions");
  return { x:value.x, y:value.y, z:value.z };
}

export function diagnoseBatmanAccessoryFit({ avatarSize, accessorySize }) {
  const avatar = dimensions(avatarSize, "Avatar");
  const accessory = dimensions(accessorySize, "Accessory");
  const avatarMax = Math.max(avatar.x, avatar.y, avatar.z);
  const accessoryMax = Math.max(accessory.x, accessory.y, accessory.z);
  const ratio = accessoryMax / avatarMax;
  if (!Number.isFinite(ratio) || ratio <= 0) throw new TypeError("Accessory size ratio is invalid");
  if (ratio > 0.4) return Object.freeze({
    status:"warning", ratio,
    message:"Fit warning: accessory is large relative to this avatar. Adjust its scale and inspect the preview."
  });
  if (ratio < 0.003) return Object.freeze({
    status:"warning", ratio,
    message:"Fit warning: accessory is very small relative to this avatar. Check units and scale."
  });
  return Object.freeze({
    status:"ok", ratio,
    message:"Size check passed (heuristic). Inspect placement and intersections visually."
  });
}
