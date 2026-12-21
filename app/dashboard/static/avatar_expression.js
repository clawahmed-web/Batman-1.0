const clamp = (value, min, max) => Math.max(min, Math.min(max, value));

export function computeBatmanExpressionWeights(expression = "neutral", mapping = {}) {
  const weights = {};
  if (!mapping || typeof mapping !== "object" || Array.isArray(mapping)) return weights;
  for (const [preset, descriptor] of Object.entries(mapping)) {
    if (!Array.isArray(descriptor) || descriptor.length < 2) continue;
    const [name, weight] = descriptor;
    if (typeof name !== "string" || !name.trim() || !Number.isFinite(weight)) continue;
    weights[name] = preset === expression ? clamp(weight, 0, 1) : 0;
  }
  return weights;
}

/**
 * Convert the playback pipeline's [level, openness, width] frame into the
 * five standard VRM mouth presets. This deliberately consumes the signal
 * from the audio that is actually playing; it does not synthesize a speaking
 * waveform from elapsed time or a boolean speaking flag.
 */
export function computeBatmanVisemeWeights(frame) {
  let level, openness, width;
  if (Array.isArray(frame)) [level, openness, width] = frame;
  else if (frame && typeof frame === "object") ({ level, openness, width } = frame);
  else return { aa: 0, ih: 0, ou: 0, ee: 0, oh: 0 };

  if (![level, openness, width].every(Number.isFinite)) {
    return { aa: 0, ih: 0, ou: 0, ee: 0, oh: 0 };
  }
  level = clamp(level, 0, 1);
  openness = clamp(openness, 0, 1);
  width = clamp(width, -1, 1);
  if (level < 0.012) return { aa: 0, ih: 0, ou: 0, ee: 0, oh: 0 };

  const spread = Math.max(0, width);
  const round = Math.max(0, -width);
  const weights = {
    aa: level * openness * (1 - 0.22 * spread),
    ih: level * (1 - openness) * spread,
    ou: level * (1 - openness) * round,
    ee: level * openness * spread,
    oh: level * openness * round
  };
  const peak = Math.max(1, ...Object.values(weights));
  return Object.fromEntries(Object.entries(weights).map(([name, value]) => [name, clamp(value / peak, 0, 1)]));
}

export function createBatmanExpressionController(manager, mapping = {}, options = {}) {
  if (!manager || typeof manager.setValue !== "function") throw new TypeError("A VRM expression manager is required");
  const duration = clamp(Number(options.transitionSeconds) || 0.24, 0.08, 1.2);
  const visemeNames = ["aa", "ih", "ou", "ee", "oh"];
  const validMapping = mapping && typeof mapping === "object" && !Array.isArray(mapping) ? mapping : {};
  const names = [...new Set([
    ...Object.values(validMapping)
      .filter(item => Array.isArray(item) && typeof item[0] === "string" && item[0].trim())
      .map(item => item[0]),
    ...visemeNames,
    "blink"
  ])];
  const current = new Map(names.map(name => [name, 0]));
  let target = computeBatmanExpressionWeights("neutral", validMapping);
  let visemeTarget = computeBatmanVisemeWeights(null);
  let blinkTarget = 0;
  let disposed = false;

  function setTarget(expression = "neutral", blink = blinkTarget) {
    if (disposed) return false;
    target = computeBatmanExpressionWeights(expression, validMapping);
    blinkTarget = clamp(Number.isFinite(blink) ? blink : 0, 0, 1);
    return true;
  }

  function setVisemeFrame(frame) {
    if (disposed) return false;
    visemeTarget = computeBatmanVisemeWeights(frame);
    return true;
  }

  function update(delta, expression, _legacyMouth = 0, blink = 0, frame = undefined) {
    if (disposed) return;
    setTarget(expression, blink);
    if (frame !== undefined) setVisemeFrame(frame);
    const dt = clamp(Number.isFinite(delta) ? delta : 0, 0, 0.1);
    const blend = 1 - Math.exp(-dt / duration);
    for (const name of names) {
      const previous = current.get(name) || 0;
      const desired = name === "blink"
        ? blinkTarget
        : visemeNames.includes(name)
          ? visemeTarget[name] || 0
          : target[name] || 0;
      const next = previous + (desired - previous) * blend;
      current.set(name, next);
      manager.setValue(name, next);
    }
  }

  function dispose() {
    if (disposed) return [];
    // Mark closed before touching the external manager: a throwing setter must
    // not leave a half-disposed controller that can still receive audio frames.
    disposed = true;
    const failedNames = [];
    for (const name of names) {
      try { manager.setValue(name, 0); }
      catch (_) { failedNames.push(name); }
    }
    current.clear();
    target = {};
    visemeTarget = computeBatmanVisemeWeights(null);
    blinkTarget = 0;
    return failedNames;
  }

  return {
    update,
    setTarget,
    setVisemeFrame,
    dispose,
    getWeights: () => Object.fromEntries(current)
  };
}
