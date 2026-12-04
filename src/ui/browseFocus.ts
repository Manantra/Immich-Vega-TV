// SPDX-License-Identifier: GPL-3.0-only
import {galleryPage, pageRange, PAGE_SIZE} from './gallery.ts';

export type LibraryFocus = 'open-timeline' | 'open-favorites' | 'open-people' | 'open-videos' | {albumId: string};

// Use stable item identity rather than an index that can point at a different item.
// Never persist the remembered album/person identity.
export function preferredCardIndex(ids: readonly string[], page: number, preferredId: string | null): number {
  const {start, end} = pageRange(page, ids.length);
  if (start === end) return -1;
  const index = preferredId === null ? -1 : ids.indexOf(preferredId);
  return index >= start && index < end ? index : start;
}

export function libraryFocusTarget(focus: LibraryFocus, albumIds: readonly string[], page: number): string {
  if (typeof focus === 'string') return focus;
  const {start, end} = pageRange(page, albumIds.length);
  const index = albumIds.indexOf(focus.albumId);
  return index >= start && index < end ? 'album-card-' + index : 'open-timeline';
}

export function loadedPagePosition(page: number, count: number): {current: number; total: number} {
  if (!Number.isSafeInteger(count) || count <= 0) return {current: 0, total: 0};
  const {start} = pageRange(page, count);
  return {current: galleryPage(start, count) + 1, total: galleryPage(count - 1, count) + 1};
}

export function adjacentLoadedPage(page: number, count: number, delta: -1 | 1): number {
  const {start} = pageRange(page, count);
  return galleryPage(start + delta * PAGE_SIZE, count);
}
