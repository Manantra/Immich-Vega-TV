// SPDX-License-Identifier: GPL-3.0-only
// Only numeric indexes of the current loaded gallery, never images or IDs.
// Keep the selected first photo and shuffle the remaining indexes once.
export function shuffledSlides(count: number, start: number, random = Math.random): number[] {
  if (!Number.isSafeInteger(count) || count < 1 || !Number.isSafeInteger(start) || start < 0 || start >= count) return [];
  const rest = Array.from({length: count - 1}, (_, i) => i >= start ? i + 1 : i);
  for (let i = rest.length - 1; i > 0; i--) {
    const value = random();
    if (!Number.isFinite(value) || value < 0 || value >= 1) throw new RangeError('Invalid random sample');
    const j = Math.floor(value * (i + 1));
    [rest[i], rest[j]] = [rest[j], rest[i]];
  }
  return [start, ...rest];
}

// Sequential playback stops at the last photo when repeat is off.
// Shuffle traverses every loaded photo once per cycle, then repeats the
// same permutation if requested. No implicit network pagination.
export function nextSlide(index: number, count: number, order: readonly number[] | null, repeat: boolean): number | null {
  if (!Number.isSafeInteger(count) || count < 2 || !Number.isSafeInteger(index) || index < 0 || index >= count) return null;
  if (order === null) return index + 1 < count ? index + 1 : repeat ? 0 : null;
  if (order.length !== count) return null;
  const position = order.indexOf(index);
  if (position < 0) return null;
  const next = position + 1 < count ? order[position + 1] : repeat ? order[0] : null;
  return next !== null && Number.isSafeInteger(next) && next >= 0 && next < count && next !== index ? next : null;
}
