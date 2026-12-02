// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {ImmichClient} from '../src/immich/client.ts';
import {demoFetch} from '../src/immich/demo.ts';

test('timeline and favorites use the read-only search API and explicit visibility', async () => {
  const calls: unknown[] = [];
  const transport: typeof fetch = async (input, init) => {
    assert.equal(input, 'https://example.test/api/search/metadata');
    assert.equal(init?.method, 'POST');
    calls.push(JSON.parse(String(init?.body)));
    return new Response(JSON.stringify({assets:{items:[],nextPage:null}}));
  };
  const client = new ImmichClient('https://example.test', 'dummy-key', transport);
  await client.libraryPhotos();
  await client.libraryPhotos(true, 2);
  assert.deepEqual(calls, [
    {visibility:'timeline',type:'IMAGE',page:1,size:50},
    {visibility:'timeline',isFavorite:true,type:'IMAGE',page:2,size:50},
  ]);
  await assert.rejects(client.libraryPhotos(false, 0), {message:'config'});
});
test('offline timeline pages and favorites select the intended photos', async () => {
  const client = new ImmichClient('https://demo.invalid','demo-only',demoFetch);
  const first = await client.libraryPhotos();
  assert.equal(first.photos.length,2);
  assert.equal(first.nextPage,2);
  const last = await client.libraryPhotos(false,2);
  assert.equal(last.photos.length,1);
  assert.equal(last.nextPage,null);
  assert.equal(new Set([...first.photos,...last.photos].map(p=>p.id)).size,3);
  assert.ok(first.photos[0].takenAt! > first.photos[1].takenAt!);
  const favorites = await client.libraryPhotos(true);
  assert.deepEqual(favorites.photos.map(p=>p.id),[first.photos[0].id,last.photos[0].id]);
  assert.equal(favorites.nextPage,null);
});
test('malformed dates are ignored without discarding valid photo IDs', async () => {
  const id='12345678-1234-4234-8234-123456789012';
  const client = new ImmichClient('https://example.test','dummy-key',async () =>
    new Response(JSON.stringify({assets:{items:[{id,type:'IMAGE',originalFileName:'test.png',fileCreatedAt:'invalid'}],nextPage:null}})));
  assert.deepEqual((await client.libraryPhotos()).photos,[{id,type:'IMAGE',originalFileName:'test.png'}]);
});
