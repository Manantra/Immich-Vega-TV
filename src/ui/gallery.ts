// SPDX-License-Identifier: GPL-3.0-only
import {ImmichError} from '../immich/client.ts';
import type {Photo, PhotoPage} from '../immich/client.ts';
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

// Offset-based pagination can overlap when a server library changes during
// browsing. Preserve the existing order and accept genuine new identities,
// but do not silently advance a continuation that made no progress.
export function mergePhotoPage(existing: readonly Photo[], result: PhotoPage): PhotoPage & {firstNewIndex: number | null} {
  const merged = new Map<string, Photo>();
  for (const photo of existing) merged.set(photo.id, photo);
  const oldCount = merged.size;
  for (const photo of result.photos) merged.set(photo.id, photo);
  const firstNewIndex = merged.size > oldCount ? oldCount : null;
  if (result.nextPage !== null && firstNewIndex === null) throw new ImmichError('response');
  return {photos: [...merged.values()], nextPage: result.nextPage, firstNewIndex};
}
