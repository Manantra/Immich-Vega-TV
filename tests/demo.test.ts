// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {inflateSync} from 'node:zlib';
import {ImmichClient} from '../src/immich/client.ts';
import {demoFetch, syntheticPng} from '../src/immich/demo.ts';
test('offline demo navigates version, albums, photos and preview', async () => {
  const client = new ImmichClient('https://demo.invalid', 'demo-only', demoFetch);
  const version = await client.version();
  const albums = await client.albums();
  assert.ok(albums[0].coverId);
  assert.ok((await client.preview(albums[0].coverId!)).startsWith('data:image/png;base64,'));
  const page = await client.albumPhotos(albums[0].id, version);
  assert.equal(page.photos.length, 3);
  assert.equal(page.nextPage, null);
  const preview = await client.preview(page.photos[0].id);
  assert.ok(preview.startsWith('data:image/png;base64,'));
});
test('synthetic PNG is valid, decodable RGB scanline data', () => {
  const png = Buffer.from(syntheticPng(0));
  assert.deepEqual([...png.subarray(0,8)], [137,80,78,71,13,10,26,10]);
  assert.equal(png.readUInt32BE(16), 96);
  assert.equal(png.readUInt32BE(20), 54);
  const len = png.readUInt32BE(33);
  assert.equal(png.toString('ascii', 37, 41), 'IDAT');
  const raw = inflateSync(png.subarray(41,41+len));
  assert.equal(raw.length, 54*(1+96*3));
  assert.notDeepEqual(syntheticPng(0), syntheticPng(1));
});
test('demo rejects requests for a different origin', async () => {
  assert.equal((await demoFetch('https://example.test/api/albums', {redirect:'error', credentials:'omit', headers:{'x-api-key':'demo-only'}})).status, 403);
});
