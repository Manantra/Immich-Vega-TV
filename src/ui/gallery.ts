// SPDX-License-Identifier: GPL-3.0-only
export const PAGE_SIZE = 12;
export const SLIDE_SECONDS = [5, 10, 15] as const;
export type SlideSeconds = typeof SLIDE_SECONDS[number];
export function stepPhoto(index: number, count: number, delta: number): number {
  if (!Number.isSafeInteger(count) || count <= 0) return -1;
  if (!Number.isSafeInteger(index) || index < 0 || index >= count || !Number.isSafeInteger(delta)) return -1;
  return ((index + delta) % count + count) % count;
}
export function galleryPage(index: number, count: number): number {
  if (!Number.isSafeInteger(count) || count <= 0) return 0;
  if (!Number.isSafeInteger(index) || index < 0) return 0;
  return Math.floor(Math.min(index, count - 1) / PAGE_SIZE);
}
export function pageRange(page: number, count: number): {start: number; end: number} {
  const valid = Number.isSafeInteger(page) && page >= 0 ? page : 0;
  const start = Math.min(valid, galleryPage(count - 1, count)) * PAGE_SIZE;
  return {start, end: Math.min(start + PAGE_SIZE, Math.max(0, count))};
}
