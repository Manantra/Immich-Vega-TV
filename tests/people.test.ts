// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {ImmichClient} from '../src/immich/client.ts';
import {demoFetch} from '../src/immich/demo.ts';
const id = '12345678-1234-4234-8234-123456789012';
const png = () => new Response(new Uint8Array([137,80,78,71]), {headers:{'Content-Type':'image/png'}});
test('people request excludes hidden people and uses page-sized results', async () => {
  const client = new ImmichClient('https://example.test','dummy',async input => {
    assert.equal(input,'https://example.test/api/people?withHidden=false&size=12&page=2');
    return Response.json({people:[{id,name:'Visible',isHidden:false},{id,name:'Hidden',isHidden:true}],hasNextPage:true});
  });
  assert.deepEqual(await client.people(2),{people:[{id,name:'Visible'}],nextPage:3});
});
test('offline person gallery, portrait and unnamed fallback data', async () => {
  const client = new ImmichClient('https://demo.invalid','demo-only',demoFetch);
  const page = await client.people();
  assert.equal(page.people.length,2);
  assert.equal(page.people[1].name,'');
  assert.equal((await client.personPhotos(page.people[0].id)).photos.length,2);
  assert.equal((await client.personPhotos(page.people[1].id)).photos.length,1);
  assert.ok((await client.personThumbnail(page.people[0].id)).startsWith('data:image/png;base64,'));
});
test('person photos explicitly request timeline visibility', async () => {
  const client = new ImmichClient('https://example.test','dummy',async (_input,init) => {
    assert.deepEqual(JSON.parse(String(init?.body)),{personIds:[id],visibility:'timeline',type:'IMAGE',page:1,size:50});
    return Response.json({assets:{items:[],nextPage:null}});
  });
  await client.personPhotos(id);
  await assert.rejects(client.personPhotos('../private'),{message:'response'});
});
test('viewer requests preview instead of downloading original', async () => {
  const client = new ImmichClient('https://example.test','dummy',async input => {
    assert.equal(input,'https://example.test/api/assets/'+id+'/thumbnail?size=preview');
    return png();
  });
  assert.equal((await client.viewerImage(id)).quality,'preview');
});
test('oversized preview falls back to thumbnail', async () => {
  const calls:string[] = [];
  const client = new ImmichClient('https://example.test','dummy',async input => {
    calls.push(String(input));
    return String(input).endsWith('size=preview') ?
      new Response(null,{headers:{'Content-Type':'image/png','Content-Length':String(7*1024*1024)}}) : png();
  });
  assert.equal((await client.viewerImage(id)).quality,'thumbnail');
  assert.equal(calls.length,2);
});
test('permission failure does not retry the preview request', async () => {
  let count = 0;
  const client = new ImmichClient('https://example.test','dummy',async () => {
    count++; return new Response(null,{status:403});
  });
  await assert.rejects(client.viewerImage(id),{message:'permission'});
  assert.equal(count,1);
});
