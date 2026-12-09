// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {adjacentLoadedPage, libraryFocusTarget, loadedPagePosition, preferredCardIndex} from '../src/ui/browseFocus.ts';

const ids = Array.from({length: 27}, (_,i) => 'album-' + i);
test('library returns to the selected category or visible album', () => {
  for (const target of ['open-timeline','open-favorites','open-people','open-videos'] as const)
    assert.equal(libraryFocusTarget(target, ids, 0), target);
  assert.equal(libraryFocusTarget({albumId:'album-14'}, ids, 1), 'album-card-14');
  assert.equal(libraryFocusTarget({albumId:'album-14'}, ids, 0), 'open-timeline');
  assert.equal(libraryFocusTarget({albumId:'missing'}, ids, 1), 'open-timeline');
  assert.equal(libraryFocusTarget({albumId:'album-0'}, [], 0), 'open-timeline');
});
test('album and person restoration uses identity, not stale index', () => {
  assert.equal(libraryFocusTarget({albumId:'b'}, ['b','a'], 0), 'album-card-0');
  assert.equal(preferredCardIndex(['p2','p1'], 0, 'p1'), 1);
  assert.equal(preferredCardIndex(['p2'], 0, 'p1'), 0);
  assert.equal(preferredCardIndex([], 0, 'p1'), -1);
  assert.equal(preferredCardIndex(ids, 1, 'album-4'), 12);
  assert.equal(preferredCardIndex(ids, 999, null), 24);
});
test('page indicator counts loaded items only and handles empty or clamped pages', () => {
  assert.deepEqual(loadedPagePosition(0,0), {current:0,total:0});
  assert.deepEqual(loadedPagePosition(0,1), {current:1,total:1});
  assert.deepEqual(loadedPagePosition(0,12), {current:1,total:1});
  assert.deepEqual(loadedPagePosition(1,13), {current:2,total:2});
  assert.deepEqual(loadedPagePosition(9,27), {current:3,total:3});
  assert.deepEqual(loadedPagePosition(-1,27), {current:1,total:3});
  assert.deepEqual(loadedPagePosition(NaN,27), {current:1,total:3});
  assert.deepEqual(loadedPagePosition(0,NaN), {current:0,total:0});
});
test('page changes clamp at both ends, including empty and partial pages', () => {
  assert.equal(adjacentLoadedPage(0,27,-1),0);
  assert.equal(adjacentLoadedPage(0,27,1),1);
  assert.equal(adjacentLoadedPage(1,27,1),2);
  assert.equal(adjacentLoadedPage(2,27,1),2);
  assert.equal(adjacentLoadedPage(99,27,-1),1);
  assert.equal(adjacentLoadedPage(0,0,1),0);
});
