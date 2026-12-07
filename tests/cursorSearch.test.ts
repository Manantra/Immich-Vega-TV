// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {ImmichClient, searchPageNumber} from '../src/immich/client.ts';
import type {SearchPage, SecureRequestInit} from '../src/immich/client.ts';

const id='12345678-1234-4234-8234-123456789012';
const second='12345678-1234-4234-8234-123456789013';
const photo={id,type:'IMAGE',originalFileName:'test.png',visibility:'timeline',isTrashed:false,isFavorite:true};
const video={...photo,type:'VIDEO',originalFileName:'test.mp4',duration:3723456};
const orderBy={field:'fileCreatedAt',direction:'desc'};
const page=(items:unknown[],nextCursor:unknown)=>({assets:{items,nextCursor,nextPage:null}});
type Reply=(body:Record<string,unknown>,n:number)=>unknown;
function fixture(reply:Reply,version:unknown={major:3,minor:4,patch:2}){
  const calls:Record<string,unknown>[]=[];
  const c=new ImmichClient('https://example.test/immich','synthetic',async(input,init:SecureRequestInit)=>{
    assert.equal(init.redirect,'error');assert.equal(init.credentials,'omit');
    assert.equal(new Headers(init.headers).get('x-api-key'),'synthetic');
    if(input.endsWith('/server/version'))return Response.json(version);
    assert.equal(input,'https://example.test/immich/api/search/metadata');
    assert.equal(init.method,'POST');
    const body=JSON.parse(String(init.body));calls.push(body);
    return Response.json(reply(body,calls.length));
  });
  return {c,calls};
}
test('version negotiation keeps v2 and v3.0/3.1 numbered pages, switches at 3.2',async()=>{
  for(const version of [{major:2,minor:7,patch:5},{major:3,minor:0},{major:3,minor:1},{major:3}]){
    const {c,calls}=fixture(()=>({assets:{items:[photo],nextPage:'2'}}),version);
    assert.equal(await c.version(),version.major);
    const first=await c.libraryPhotos();
    assert.equal(first.nextPage,2);
    assert.deepEqual(calls,[{visibility:'timeline',type:'IMAGE',page:1,size:50}]);
  }
  for(const minor of [2,3,4]){
    const {c,calls}=fixture(()=>page([photo],null),{major:3,minor,patch:0});
    await c.version();await c.libraryPhotos();
    assert.deepEqual(calls,[{filter:{type:{eq:'IMAGE'},visibility:{eq:'timeline'}},orderBy,size:50}]);
  }
});
test('modern filters are explicit and preserve scope for album, favorites, people and videos',async()=>{
  const {c,calls}=fixture(body=>{
    const f=body.filter as {type:{eq:string};albumIds?:unknown};
    return page([f.type.eq==='VIDEO'?video:f.albumIds?{...photo,visibility:'archive'}:photo],null);
  });
  const major=await c.version();
  await c.albumPhotos(id,major);
  await c.libraryPhotos(true);
  await c.personPhotos(second);
  const v=await c.libraryVideos();
  assert.equal(v.videos[0].duration,'01:02:03.456');
  assert.deepEqual(calls,[
    {filter:{type:{eq:'IMAGE'},visibility:{in:['timeline','archive']},albumIds:{any:[id]}},orderBy,size:50},
    {filter:{type:{eq:'IMAGE'},visibility:{eq:'timeline'},isFavorite:{eq:true}},orderBy,size:50},
    {filter:{type:{eq:'IMAGE'},visibility:{eq:'timeline'},personIds:{any:[second]}},orderBy,size:50},
    {filter:{type:{eq:'VIDEO'},visibility:{eq:'timeline'}},orderBy,size:12},
  ]);
});
test('opaque cursors round trip unchanged in request body, never in exposed page handle',async()=>{
  const token='opaque+/_-==';
  const {c,calls}=fixture((_body,n)=>page([n===1?photo:{...photo,id:second}],n===1?token:null));
  await c.version();
  const first=await c.libraryPhotos();
  assert.equal(searchPageNumber(first.nextPage!),2);
  assert.deepEqual(first.nextPage,{kind:'cursor',number:2});
  assert.equal(JSON.stringify(first.nextPage).includes(token),false);
  assert.equal(Object.isFrozen(first.nextPage),true);
  const last=await c.libraryPhotos(false,first.nextPage!);
  assert.equal(last.photos[0].id,second);assert.equal(last.nextPage,null);
  assert.equal(calls[1].cursor,token);
  assert.equal('page' in calls[1],false);
});
test('video pages can go backwards without guessing opaque cursor values',async()=>{
  const {c,calls}=fixture(body=>page([video],body.cursor==='two'?'three':body.cursor==='three'?null:'two'));
  await c.version();
  const a=await c.libraryVideos(),b=await c.libraryVideos(a.nextPage!),d=await c.libraryVideos(b.nextPage!);
  assert.equal(d.nextPage,null);
  const prev=c.previousSearchPage(b.nextPage!)!;
  assert.equal(prev,a.nextPage);
  assert.equal(c.previousSearchPage(prev),1);
  assert.equal(c.previousSearchPage(1),null);
  await c.libraryVideos(prev);
  assert.deepEqual(calls.map(x=>x.cursor),[undefined,'two','three','two']);
});
test('foreign, forged, wrong-query and stale cursors are rejected before transport',async()=>{
  const a=fixture(()=>page([photo],'next')),b=fixture(()=>page([photo],null));
  await a.c.version();await b.c.version();
  const next=(await a.c.libraryPhotos()).nextPage!;
  for(const call of [
    ()=>a.c.libraryPhotos(true,next),()=>a.c.albumPhotos(id,3,next),()=>a.c.personPhotos(second,next),
    ()=>a.c.libraryVideos(next),()=>b.c.libraryPhotos(false,next),
    ()=>a.c.libraryPhotos(false,{kind:'cursor',number:2}),()=>a.c.libraryPhotos(false,2),
  ])await assert.rejects(call(),{message:'config'});
  assert.equal(a.calls.length,1);assert.equal(b.calls.length,0);
  await a.c.version();
  await assert.rejects(a.c.libraryPhotos(false,next),{message:'config'});
  assert.throws(()=>a.c.previousSearchPage(next),{message:'config'});
});
test('malformed, oversized and missing cursors fail closed, never retry legacy search',async()=>{
  for(const cursor of [undefined,0,{},'', 'a b','a\nb','x'.repeat(4097)]){
    const {c,calls}=fixture(()=>page([photo],cursor));
    await c.version();await assert.rejects(c.libraryPhotos(),{message:'response'});
    assert.equal(calls.length,1);
  }
  const {c}=fixture(()=>page([],'next'));
  await c.version();await assert.rejects(c.libraryPhotos(),{message:'response'});
});
test('repeat and cyclic cursors cannot cause endless pagination',async()=>{
  const {c}=fixture(body=>page([photo],body.cursor==='a'?'b':'a'));
  await c.version();
  const a=await c.libraryPhotos(),b=await c.libraryPhotos(false,a.nextPage!);
  await assert.rejects(c.libraryPhotos(false,b.nextPage!),{message:'response'});
  const one=fixture(()=>page([photo],'a'));await one.c.version();
  const first=await one.c.libraryPhotos();
  await assert.rejects(one.c.libraryPhotos(false,first.nextPage!),{message:'response'});
});
test('modern server results with wrong visibility, type, trash or favorite flag are rejected',async()=>{
  for(const invalid of [{...photo,visibility:'hidden'},{...photo,visibility:'locked'},
    {...photo,visibility:'archive'},{...photo,visibility:undefined},{...photo,isTrashed:true},
    {...photo,isTrashed:undefined},{...photo,type:'VIDEO'},{...photo,isFavorite:false}]){
    const {c}=fixture(()=>page([invalid],null));await c.version();
    await assert.rejects(c.libraryPhotos(true),{message:'response'});
  }
  const {c}=fixture(()=>page(Array.from({length:51},()=>photo),null));await c.version();
  await assert.rejects(c.libraryPhotos(),{message:'response'});
});
test('malformed version responses cannot silently select a new search shape',async()=>{
  for(const version of [{major:3,minor:'2'},{major:3,minor:-1},{major:3,minor:2.1},{major:3,minor:4,patch:null}]){
    const {c,calls}=fixture(()=>page([],null),version);
    await assert.rejects(c.version(),{message:'response'});
    assert.equal(calls.length,0);
  }
});
test('legacy string durations and bounded integer milliseconds are displayed safely',async()=>{
  const values=['00:00:20.000','00:99:20',0,1001,3600000,2147483647,-1,1.5,2147483648,null];
  const {c}=fixture(()=>({assets:{items:values.map(duration=>({...video,duration})),nextPage:null}}),{major:2,minor:7});
  await c.version();
  assert.deepEqual((await c.libraryVideos()).videos.map(v=>v.duration),[
    '00:00:20.000',undefined,'00:00:00.000','00:00:01.001','01:00:00.000','596:31:23.647',
    undefined,undefined,undefined,undefined,
  ]);
});

test('a version refresh invalidates an in-flight modern search result',async()=>{
  let finish:(response:Response)=>void=()=>{};
  const c=new ImmichClient('https://example.test','synthetic',async input=>{
    if(input.endsWith('/server/version'))return Response.json({major:3,minor:4,patch:2});
    return new Promise(resolve=>{finish=resolve;});
  });
  await c.version();
  const pending=c.libraryPhotos();
  await c.version();
  finish(Response.json(page([photo],'old')));
  await assert.rejects(pending,{message:'response'});
});

test('provisional live admission accepts only the reviewed full version tuple',async()=>{
  const {c,calls}=fixture(()=>page([photo],null));
  assert.equal(await c.versionForLiveConnection(),3);
  assert.equal((await c.libraryPhotos()).photos[0].id,id);
  assert.deepEqual(calls,[{filter:{type:{eq:'IMAGE'},visibility:{eq:'timeline'}},orderBy,size:50}]);
  for(const version of [{major:2,minor:7,patch:5},{major:3,minor:2,patch:0},
    {major:3,minor:3,patch:6},{major:3,minor:4,patch:0},{major:3,minor:4,patch:1},
    {major:3,minor:4,patch:3},{major:3,minor:5,patch:0},{major:4,minor:0,patch:0},
    {major:3},{major:3,minor:4},{major:3,minor:4,patch:'2'},
    {major:'3',minor:4,patch:2},{major:3,minor:4,patch:null}]){
    const {c:other,calls:requests}=fixture(()=>page([],null),version);
    await assert.rejects(async()=>{
      await other.versionForLiveConnection();
      await other.libraryPhotos();
    },{message:'serverVersion'});
    assert.deepEqual(requests,[]);
  }
});

// A retained cursor is not a cached grant. Each replay must consult the server.
// Synthetic responses model an album revocation and a timeline scope reduction.
test('same client rechecks retained album cursor and media IDs after revocation',async()=>{
  let granted=true;
  const calls:{route:string;body?:Record<string,unknown>}[]=[];
  const c=new ImmichClient('https://example.test','synthetic',async(input,init)=>{
    assert.equal(new Headers(init.headers).get('x-api-key'),'synthetic');
    assert.equal(init.redirect,'error');assert.equal(init.credentials,'omit');
    const route=input.slice('https://example.test/api'.length);
    if(route==='/server/version')return Response.json({major:3,minor:4,patch:2});
    const body=init.body?JSON.parse(String(init.body)):undefined;
    calls.push({route,body});
    if(route==='/search/metadata'){
      assert.deepEqual(body.filter,{type:{eq:'IMAGE'},visibility:{in:['timeline','archive']},albumIds:{any:[id]}});
      if(!granted)return Response.json({message:'Not found or no album.read access'},{status:400});
      return Response.json(body.cursor?page([{...photo,id:second}],null):page([photo],'album-page'));
    }
    assert.ok(route.startsWith('/assets/'+second+'/thumbnail?size='));
    if(!granted)return Response.json({message:'Not found or no asset.view access'},{status:400});
    return new Response(new Uint8Array([255,216,255,1]),{headers:{'content-type':'image/jpeg'}});
  });
  assert.equal(await c.versionForLiveConnection(),3);
  const first=await c.albumPhotos(id,3);
  const cursor=first.nextPage!;
  assert.equal(searchPageNumber(cursor),2);
  assert.equal((await c.albumPhotos(id,3,cursor)).photos[0].id,second);
  assert.match(await c.preview(second),/^data:image\/jpeg;base64,/);
  assert.equal((await c.viewerImage(second)).quality,'preview');
  granted=false;
  await assert.rejects(c.albumPhotos(id,3,cursor),{message:'server'});
  await assert.rejects(c.albumPhotos(id,3),{message:'server'});
  await assert.rejects(c.preview(second),{message:'server'});
  await assert.rejects(c.viewerImage(second),{message:'server'});
  // The documented preview fallback can retry thumbnail after an HTTP 400,
  // but must independently fetch it and cannot return prior bytes.
  assert.deepEqual(calls.map(x=>x.route),[
    '/search/metadata','/search/metadata',
    '/assets/'+second+'/thumbnail?size=thumbnail',
    '/assets/'+second+'/thumbnail?size=preview',
    '/search/metadata','/search/metadata',
    '/assets/'+second+'/thumbnail?size=thumbnail',
    '/assets/'+second+'/thumbnail?size=preview',
    '/assets/'+second+'/thumbnail?size=thumbnail',
  ]);
  assert.equal(calls[4].body?.cursor,'album-page');
  assert.equal(calls[5].body?.cursor,undefined);
});
test('retained timeline cursors replay against changed partner scope, never cached pages',async()=>{
  let visible=true;
  const {c,calls}=fixture(body=>{
    const f=body.filter as {type:{eq:string};visibility:{eq:string}};
    assert.deepEqual(f.visibility,{eq:'timeline'});
    const item=f.type.eq==='VIDEO'?video:photo;
    if(!visible)return page(body.cursor?[]:f.type.eq==='VIDEO'?[]:[{...photo,id:second}],null);
    return body.cursor?page([item],null):page([item],f.type.eq==='VIDEO'?'video-next':'photo-next');
  });
  await c.versionForLiveConnection();
  const firstPhoto=await c.libraryPhotos(), firstVideo=await c.libraryVideos();
  const p=firstPhoto.nextPage!, v=firstVideo.nextPage!;
  assert.equal((await c.libraryPhotos(false,p)).photos.length,1);
  assert.equal((await c.libraryVideos(v)).videos.length,1);
  visible=false;
  assert.deepEqual(await c.libraryPhotos(false,p),{photos:[],nextPage:null});
  assert.deepEqual(await c.libraryVideos(v),{videos:[],nextPage:null});
  assert.equal((await c.libraryPhotos()).photos[0].id,second);
  assert.deepEqual(await c.libraryVideos(),{videos:[],nextPage:null});
  assert.deepEqual(calls.map(x=>x.cursor),[undefined,undefined,'photo-next','video-next','photo-next','video-next',undefined,undefined]);
  // Old objects are still owned by the UI/caller; this is not erasure proof.
  assert.equal(firstPhoto.photos[0].id,id);
  assert.equal(firstVideo.videos[0].id,id);
});
