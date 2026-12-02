// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {ImmichClient, ImmichError, normalizeServer} from '../src/immich/client.ts';

const id = '12345678-1234-4234-8234-123456789012';
const photo = {id, type: 'IMAGE', originalFileName: 'photo.jpg'};
const video = {id, type: 'VIDEO', originalFileName: 'video.mp4'};
function mock(data: unknown, status = 200): typeof fetch {
  return async () => new Response(JSON.stringify(data), {status, headers: {'Content-Type': 'application/json'}});
}
test('normalizes HTTPS URL and API suffix', () => {
  assert.equal(normalizeServer(' https://example.test/api/ '), 'https://example.test/api');
  assert.equal(normalizeServer('https://example.test:8443/sub'), 'https://example.test:8443/sub/api');
});
test('rejects insecure or ambiguous URLs', () => {
  for (const url of ['http://example.test', 'file:///tmp/x', 'https://user:pass@example.test', 'https://example.test/?x=1', 'https://example.test/#secret', 'invalid'])
    assert.throws(() => normalizeServer(url), ImmichError);
});
test('auth stays in header and request rejects redirects', async () => {
  const fetcher: typeof fetch = async (input, init) => {
    assert.equal(input, 'https://example.test/api/server/version');
    assert.equal(new Headers(init?.headers).get('x-api-key'), 'dummy-key');
    assert.equal(init?.redirect, 'error');
    return new Response(JSON.stringify({major: 3}));
  };
  assert.equal(await new ImmichClient('https://example.test', 'dummy-key', fetcher).version(), 3);
});
test('maps HTTP failures without exposing response body', async () => {
  for (const [status, kind] of [[401, 'auth'], [403, 'permission'], [500, 'server']] as const) {
    await assert.rejects(new ImmichClient('https://example.test', 'dummy-key', mock({secret: 'private'}, status)).albums(),
      {name: 'ImmichError', message: kind});
  }
});
test('validates album response', async () => {
  const a = {id, albumName: 'Test album', assetCount: 2};
  assert.deepEqual(await new ImmichClient('https://example.test', 'dummy-key', mock([a])).albums(), [a]);
  await assert.rejects(new ImmichClient('https://example.test', 'dummy-key', mock([{id: '../bad'}])).albums(), {message: 'response'});
});
test('v2 reads embedded assets and filters videos', async () => {
  const client = new ImmichClient('https://example.test', 'dummy-key', mock({assets: [photo, video]}));
  assert.deepEqual(await client.albumPhotos(id, 2), {photos: [photo], nextPage: null});
});
test('v3 uses metadata search and returns next page', async () => {
  const fetcher: typeof fetch = async (input, init) => {
    assert.equal(input, 'https://example.test/api/search/metadata');
    assert.equal(init?.method, 'POST');
    assert.deepEqual(JSON.parse(String(init?.body)), {albumIds: [id], type: 'IMAGE', page: 1, size: 50});
    return new Response(JSON.stringify({assets: {items: [photo], nextPage: '2'}}));
  };
  assert.deepEqual(await new ImmichClient('https://example.test', 'dummy-key', fetcher).albumPhotos(id, 3), {photos: [photo], nextPage: 2});
});
test('rejects unexpected server versions and invalid asset IDs', async () => {
  const client = new ImmichClient('https://example.test', 'dummy-key', mock({major: 4}));
  await assert.rejects(client.version(), {message: 'unsupported'});
  await assert.rejects(client.preview('../bad'), {message: 'response'});
});
test('converts an authenticated image to a credential-free data URI', async () => {
  const fetcher: typeof fetch = async () => new Response(new Uint8Array([255, 216, 255]), {headers: {'Content-Type': 'image/jpeg'}});
  assert.equal(await new ImmichClient('https://example.test', 'dummy-key', fetcher).preview(id), 'data:image/jpeg;base64,/9j/');
});
test('rejects unexpected preview content', async () => {
  const client = new ImmichClient('https://example.test', 'dummy-key', mock({error: true}));
  await assert.rejects(client.preview(id), {message: 'response'});
});

test('album cover is optional and validated before image requests', async () => {
  const a = {id, albumName: 'Covered', assetCount: 1};
  const cover = {...a, albumThumbnailAssetId: id};
  const client = new ImmichClient('https://example.test', 'dummy-key', mock([cover, {...a, albumThumbnailAssetId: null}]));
  assert.deepEqual(await client.albums(), [{...a, coverId: id}, a]);
  await assert.rejects(new ImmichClient('https://example.test', 'dummy-key',
    mock([{...a, albumThumbnailAssetId: '../private'}])).albums(), {message: 'response'});
});


test('no implicit platform fetch is allowed without an explicit transport', async () => {
  const client = new ImmichClient('https://example.test', 'synthetic-only');
  await assert.rejects(client.version(), {message: 'unsupported'});
});

test('incomplete platform URL implementation fails closed', () => {
  const original = globalThis.URL;
  try {
    // Simulate a platform whose URL class exposes only href.
    globalThis.URL = class { href = 'https://example.test'; } as unknown as typeof URL;
    assert.throws(() => normalizeServer('https://example.test'), {message: 'config'});
  } finally { globalThis.URL = original; }
});
