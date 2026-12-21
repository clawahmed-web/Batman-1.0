const clamp = (value, min, max) => Math.max(min, Math.min(max, value));

export function computeBatmanExpressionWeights(expression = "neutral", mapping = {}) {
  const weights = {};
  for (const [preset, descriptor] of Object.entries(mapping)) {
    const [name, weight] = descriptor;
    if (typeof name === "string" && Number.isFinite(weight)) weights[name] = preset === expression ? clamp(weight, 0, 1) : 0;
  }
  return weights;
}

export function createBatmanExpressionController(manager, mapping = {}, options = {}) {
  if (!manager || typeof manager.setValue !== "function") throw new TypeError("A VRM expression manager is required");
  const duration = clamp(Number(options.transitionSeconds) || 0.24, 0.08, 1.2);
  const names = [...new Set([...Object.values(mapping).map(item => item?.[0]).filter(name => typeof name === "string"), "aa", "blink"])];
  const current = new Map(names.map(name => [name, 0]));
  let target = computeBatmanExpressionWeights("neutral", mapping);
  let mouthTarget = 0;
  let blinkTarget = 0;
  let disposed = false;
  function setTarget(expression = "neutral", mouth = mouthTarget, blink = blinkTarget) {
    target = computeBatmanExpressionWeights(expression, mapping);
    mouthTarget = clamp(Number.isFinite(mouth) ? mouth : 0, 0, 1);
    blinkTarget = clamp(Number.isFinite(blink) ? blink : 0, 0, 1);
  }
  function update(delta, expression, mouth = 0, blink = 0) {
    if (disposed) return;
    setTarget(expression, mouth, blink);
    const dt = clamp(Number.isFinite(delta) ? delta : 0, 0, 0.1);
    const blend = 1 - Math.exp(-dt / duration);
    for (const name of names) {
      const previous = current.get(name) || 0;
      const desired = name === "aa" ? mouthTarget : name === "blink" ? blinkTarget : (target[name] || 0);
      const next = previous + (desired - previous) * blend;
      current.set(name, next);
      manager.setValue(name, next);
    }
  }
  function dispose() {
    if (disposed) return;
    for (const name of names) manager.setValue(name, 0);
    current.clear();
    disposed = true;
  }
  return { update, setTarget, dispose, getWeights: () => Object.fromEntries(current) };
}
