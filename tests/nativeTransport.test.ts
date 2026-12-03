// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {ImmichClient} from '../src/immich/client.ts';
import {createNativeTransport} from '../src/immich/nativeTransport.ts';
import type {NativeRequest} from '../src/immich/nativeTransport.ts';
const origin='https://example.test';
const key='dummy-key';
const photo='12345678-1234-4234-8234-123456789002';
const init={method:'GET',headers:{'x-api-key':key},redirect:'error',credentials:'omit'} as const;
const envelope=(body:string|Uint8Array,mime='application/json',status=200)=>
  JSON.stringify({error:'none',status,mime,body:Buffer.from(body).toString('base64')});
const bridge=(request:(r:NativeRequest)=>Promise<string>)=>({request,cancel:()=>true});
test('native adapter maps API root, key, read request and JSON',async()=>{
  const transport=createNativeTransport(origin+'/photos',bridge(async r=>{
    assert.equal(r.origin,origin);assert.equal(r.path,'/photos/api/server/version');
    assert.equal(r.key,key);assert.equal(r.method,'GET');assert.equal(r.maxBytes,65536);
    return envelope('{"major":3}');
  }));
  assert.equal(await new ImmichClient(origin+'/photos',key,transport).version(),3);
});
test('native adapter maps image bytes and endpoint-specific size limits',async()=>{
  const transport=createNativeTransport(origin,bridge(async r=>{
    assert.equal(r.path,'/api/assets/'+photo+'/thumbnail?size=thumbnail');
    assert.equal(r.maxBytes,2*1024*1024);
    return envelope(Uint8Array.from([255,216,255]),'image/jpeg');
  }));
  assert.equal(await new ImmichClient(origin,key,transport).preview(photo),'data:image/jpeg;base64,/9j/');
});
test('native adapter rejects cross-origin, path escapes, non-read APIs and unsafe options',async()=>{
  let called=0;
  const transport=createNativeTransport(origin,bridge(async()=>{called++;return envelope('{}');}));
  for(const url of ['https://other.test/api/albums',origin+'/api/../api/albums',
    origin+'/api/albums#fragment',origin+'/api/assets/'+photo+'/video/playback',origin+'/api/users']){
    await assert.rejects(transport(url,init),{message:'config'});
  }
  await assert.rejects(transport(origin+'/api/albums',{...init,method:'DELETE'}),{message:'config'});
  await assert.rejects(transport(origin+'/api/albums',{...init,credentials:'include'} as never),{message:'config'});
  assert.equal(called,0);
});
test('native adapter maps HTTP and native errors without exposing response content',async()=>{
  for(const [raw,kind] of [[envelope('secret','application/json',401),'auth'],
    [envelope('secret','application/json',403),'permission'],
    [JSON.stringify({error:'redirect',status:302}),'network'],
    [JSON.stringify({error:'limit'}),'response'],
    [JSON.stringify({error:'none',status:200,mime:'application/json',body:'%%%%'}),'response']] as const){
    const client=new ImmichClient(origin,key,createNativeTransport(origin,bridge(async()=>raw)));
    await assert.rejects(client.version(),{message:kind});
  }
});
test('native adapter forwards abort by ID and serializes simultaneous work',async()=>{
  let finish:(s:string)=>void=()=>{};
  let active='';
  const cancelled:string[]=[];
  const transport=createNativeTransport(origin,{
    request:r=>{active=r.id;return new Promise(resolve=>{finish=resolve;});},
    cancel:id=>{cancelled.push(id);return true;},
  });
  const controller=new AbortController();
  const pending=transport(origin+'/api/albums',{...init,signal:controller.signal});
  const next=transport(origin+'/api/albums',init);
  const firstId=active;
  controller.abort();
  assert.deepEqual(cancelled,[firstId]);
  assert.equal(active,firstId);
  finish(envelope('[]'));
  await assert.rejects(pending,{message:'network'});
  assert.notEqual(active,firstId);
  finish(envelope('[]'));
  assert.equal((await next).status,200);
});
test('metadata and full-size preview overtake queued thumbnail downloads',async()=>{
  const paths:string[]=[];
  let finish:(s:string)=>void=()=>{};
  const transport=createNativeTransport(origin,bridge(r=>{
    paths.push(r.path);
    return new Promise(resolve=>{finish=resolve;});
  }));
  const thumb=origin+'/api/assets/'+photo+'/thumbnail?size=thumbnail';
  const full=origin+'/api/assets/'+photo+'/thumbnail?size=preview';
  const active=transport(thumb,init);
  const queued=transport(thumb,init);
  const foreground=transport(full,init);
  const albums=transport(origin+'/api/albums',init);
  const image=envelope(Uint8Array.from([255,216,255]),'image/jpeg');
  finish(image);await active;
  assert.equal(paths[1],'/api/assets/'+photo+'/thumbnail?size=preview');
  finish(image);await foreground;
  assert.equal(paths[2],'/api/albums');
  finish(envelope('[]'));await albums;
  assert.equal(paths[3],'/api/assets/'+photo+'/thumbnail?size=thumbnail');
  finish(image);await queued;
});
test('client viewer cancellation reaches native request and prevents thumbnail fallback',async()=>{
  let finish:(s:string)=>void=()=>{};
  let calls=0;
  let requestId='';
  const cancelled:string[]=[];
  const transport=createNativeTransport(origin,{
    request:r=>{calls++;requestId=r.id;return new Promise(resolve=>{finish=resolve;});},
    cancel:id=>{cancelled.push(id);return true;},
  });
  const client=new ImmichClient(origin,key,transport);
  const controller=new AbortController();
  const pending=client.viewerImage(photo,controller.signal);
  controller.abort();
  finish(JSON.stringify({error:'limit'}));
  await assert.rejects(pending,{message:'network'});
  assert.deepEqual(cancelled,[requestId]);
  assert.equal(calls,1);
});
