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

test('overlapping pages preserve existing order and select the first genuinely new photo', async () => {
  const {mergePhotoPage}=await import('../src/ui/gallery.ts');
  const photo=(id:string,name=id)=>({id,type:'IMAGE' as const,originalFileName:name});
  const first=mergePhotoPage([], {photos:[photo('a'),photo('a','updated'),photo('b')],nextPage:2});
  assert.deepEqual(first.photos,[photo('a','updated'),photo('b')]);
  assert.equal(first.firstNewIndex,0);
  const merged=mergePhotoPage(first.photos,{photos:[photo('b','new metadata'),photo('c'),photo('c')],nextPage:3});
  assert.deepEqual(merged.photos,[photo('a','updated'),photo('b','new metadata'),photo('c')]);
  assert.equal(merged.firstNewIndex,2);
  assert.equal(merged.nextPage,3);
  assert.deepEqual(first.photos,[photo('a','updated'),photo('b')]);
});
test('nonterminal empty or duplicate-only pages fail without changing the existing gallery', async () => {
  const {mergePhotoPage}=await import('../src/ui/gallery.ts');
  const p={id:'a',type:'IMAGE' as const,originalFileName:'a'};
  const handle=Object.freeze({kind:'cursor' as const,number:2});
  for(const nextPage of [2,handle]){
    assert.throws(()=>mergePhotoPage([],{photos:[],nextPage}),{message:'response'});
    assert.throws(()=>mergePhotoPage([p],{photos:[p,p],nextPage}),{message:'response'});
    assert.throws(()=>mergePhotoPage([p],{photos:[],nextPage}),{message:'response'});
  }
  assert.deepEqual(mergePhotoPage([p],{photos:[p],nextPage:null}),{photos:[p],nextPage:null,firstNewIndex:null});
  assert.deepEqual(mergePhotoPage([],{photos:[],nextPage:null}),{photos:[],nextPage:null,firstNewIndex:null});
});
