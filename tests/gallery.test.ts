// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {stepPhoto, galleryPage, pageRange, PAGE_SIZE, SLIDE_SECONDS} from '../src/ui/gallery.ts';
import {strings} from '../src/ui/strings.ts';
test('slideshow wraps in both directions', () => {
  assert.equal(stepPhoto(2, 3, 1), 0);
  assert.equal(stepPhoto(0, 3, -1), 2);
  assert.equal(stepPhoto(0, 1, 1), 0);
});
test('invalid photo indices do not produce a valid selection', () => {
  assert.equal(stepPhoto(0, 0, 1), -1);
  assert.equal(stepPhoto(-1, 3, 1), -1);
  assert.equal(stepPhoto(3, 3, 1), -1);
  assert.equal(stepPhoto(1, 3, NaN), -1);
});
test('gallery limits visible thumbnails and clamps page indices', () => {
  assert.deepEqual(pageRange(0, 30), {start: 0, end: PAGE_SIZE});
  assert.deepEqual(pageRange(1, 30), {start: 12, end: 24});
  assert.deepEqual(pageRange(99, 30), {start: 24, end: 30});
  assert.deepEqual(pageRange(0, 0), {start: 0, end: 0});
  assert.equal(galleryPage(24, 30), 2);
  assert.equal(galleryPage(30, 30), 2);
});
test('language dictionaries cover the same UI keys', () => {
  assert.deepEqual(Object.keys(strings.en).sort(), Object.keys(strings.de).sort());
  assert.ok(Object.values(strings.de).every(Boolean));
  assert.deepEqual(SLIDE_SECONDS, [5, 10, 15]);
});
