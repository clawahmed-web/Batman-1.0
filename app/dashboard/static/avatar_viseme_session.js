export function createBatmanVisemeGenerationGuard(initial = 0) {
  let current = Number.isSafeInteger(initial) && initial >= 0 ? initial : 0;

  return {
    get current() {
      return current;
    },
    set(next) {
      if (!Number.isSafeInteger(next) || next < current) return false;
      current = next;
      return true;
    },
    accepts(candidate) {
      return Number.isSafeInteger(candidate) && candidate === current;
    }
  };
}
