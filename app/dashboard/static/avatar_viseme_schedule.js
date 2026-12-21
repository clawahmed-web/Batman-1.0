const clamp = (value, min, max) => Math.max(min, Math.min(max, value));

export function createBatmanVisemeScheduler(options = {}) {
  const maxFrames = clamp(Math.floor(Number(options.maxFrames) || 1024), 32, 4096);
  let frames = [];
  let start = 0;
  let hop = 0.02;
  // Highest wall-clock position already observed by sample(); never replay it.
  let lastSampledAt = -Infinity;

  function push(batch, interval, audibleAt) {
    if (!Array.isArray(batch) || !Number.isFinite(interval) || !Number.isFinite(audibleAt)) return false;
    const clean = batch.slice(0, Math.min(512, maxFrames)).filter(frame =>
      Array.isArray(frame) && frame.length >= 3 && frame.slice(0, 3).every(Number.isFinite)
    ).map(frame => [
      clamp(frame[0], 0, 1),
      clamp(frame[1], 0, 1),
      clamp(frame[2], -1, 1)
    ]);
    if (!clean.length) return false;
    const step = clamp(interval, 0.001, 0.1);
    // Audio callbacks can arrive late. Discard frames whose audible window has
    // already passed, and trim the elapsed prefix from partially late batches.
    if (Number.isFinite(lastSampledAt)) {
      const elapsed = Math.max(0, Math.ceil((lastSampledAt - audibleAt) / step - 1e-7));
      if (elapsed >= clean.length) return false;
      if (elapsed > 0) {
        clean.splice(0, elapsed);
        audibleAt += elapsed * step;
      }
    }
    if (frames.length && Math.abs(hop - step) < 1e-6) {
      const offset = Math.round((audibleAt - start) / step);
      if (offset >= 0 && offset <= frames.length + 1) {
        const merged = frames.slice(0, offset).concat(clean);
        const overflow = Math.max(0, merged.length - maxFrames);
        frames = merged.slice(overflow);
        start += overflow * step;
        return true;
      }
    }
    frames = clean.slice(-maxFrames);
    start = audibleAt;
    hop = step;
    return true;
  }

  function sample(now = Date.now() / 1000) {
    if (!Number.isFinite(now)) return null;
    // A wall-clock adjustment must not move the avatar backwards in its queue.
    if (now < lastSampledAt) return null;
    lastSampledAt = now;
    if (!frames.length) return null;
    // Floating-point wall-clock subtraction can put an exact frame boundary
    // a few ulps below its integer index; bias by a tiny fraction of one frame.
    const index = Math.floor((now - start) / hop + 1e-7);
    if (index < 0) return null;
    if (index >= frames.length) {
      // Retire the completed batch without resetting the monotonic cursor.
      frames = [];
      start = 0;
      hop = 0.02;
      return null;
    }
    const frame = frames[index];
    if (index > 64) {
      frames = frames.slice(index);
      start += index * hop;
    }
    return [...frame];
  }

  function clear() {
    frames = [];
    start = 0;
    hop = 0.02;
    lastSampledAt = -Infinity;
  }

  return { push, sample, clear, get size() { return frames.length; } };
}
