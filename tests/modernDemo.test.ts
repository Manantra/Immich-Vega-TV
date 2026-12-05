// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {ImmichClient, searchPageNumber} from '../src/immich/client.ts';
import type {PhotoPage, SecureRequestInit} from '../src/immich/client.ts';
import {extendedDemoFetch, modernExtendedDemoFetch} from '../src/immich/extendedDemo.ts';
import {DEMO_VIDEO_ID} from '../src/immich/demo.ts';

const origin='https://demo.invalid';
const path=origin+'/api/search/metadata';
const get={method:'GET',redirect:'error',credentials:'omit',headers:{'x-api-key':'demo-only'}} as const;
const orderBy={field:'fileCreatedAt',direction:'desc'};
const filter={type:{eq:'IMAGE'},visibility:{eq:'timeline'}};
const body={filter,orderBy,size:50};
const post=(value:unknown):SecureRequestInit=>({...get,method:'POST',
  headers:{...get.headers,'Content-Type':'application/json'},body:JSON.stringify(value)});
const modern=()=>new ImmichClient(origin,'demo-only',modernExtendedDemoFetch);
const legacy=()=>new ImmichClient(origin,'demo-only',extendedDemoFetch);
async function all(first:PhotoPage,next:(page:NonNullable<PhotoPage['nextPage']>)=>Promise<PhotoPage>){
  const photos=[...first.photos];
  if(first.nextPage!==null){
    const last=await next(first.nextPage);
    assert.equal(last.nextPage,null);
    photos.push(...last.photos);
  }
  return photos;
}

test('modern demo negotiates v3.4.2 and preserves two-page timeline and media quality',async()=>{
  const version=await (await modernExtendedDemoFetch(origin+'/api/server/version',get)).json();
  assert.deepEqual(version,{major:3,minor:4,patch:2,prerelease:null,featureLevel:0});
  const c=modern(),old=legacy();
  assert.equal(await c.version(),3);assert.equal(await old.version(),3);
  const first=await c.libraryPhotos();
  assert.equal(first.photos.length,12);
  assert.deepEqual(first.nextPage,{kind:'cursor',number:2});
  assert.equal(searchPageNumber(first.nextPage!),2);
  const last=await c.libraryPhotos(false,first.nextPage!);
  assert.equal(last.photos.length,6);assert.equal(last.nextPage,null);
  const actual=[...first.photos,...last.photos];
  assert.equal(new Set(actual.map(p=>p.id)).size,18);
  assert.deepEqual(actual,await all(await old.libraryPhotos(),page=>old.libraryPhotos(false,page)));
  // Verify original artwork and request sizes survive across the boundary.
  for(const p of [first.photos[0],last.photos[0],last.photos[5]]){
    assert.equal(await c.preview(p.id),await old.preview(p.id));
    assert.deepEqual(await c.viewerImage(p.id),await old.viewerImage(p.id));
    assert.deepEqual(await c.viewerImage(p.id,undefined,'thumbnail'),await old.viewerImage(p.id,undefined,'thumbnail'));
  }
});

test('all thirteen modern album galleries and favorites match the independent legacy fixture',async()=>{
  const c=modern(),old=legacy(),major=await c.version();
  await old.version();
  const albums=await c.albums();
  assert.equal(albums.length,13);
  assert.deepEqual(albums,await old.albums());
  for(const album of albums){
    const first=await c.albumPhotos(album.id,major);
    const actual=await all(first,page=>c.albumPhotos(album.id,major,page));
    const expected=await all(await old.albumPhotos(album.id,major),page=>old.albumPhotos(album.id,major,page));
    assert.deepEqual(actual,expected);
    assert.equal(actual.length,album.assetCount);
    assert.ok(actual.some(p=>p.id===album.coverId));
  }
  assert.equal((await c.libraryPhotos(true)).photos.length,6);
  assert.deepEqual(await c.libraryPhotos(true),await old.libraryPhotos(true));
});

test('people metadata, thumbnails and video duration work with the modern dialect',async()=>{
  const c=modern(),old=legacy();await c.version();await old.version();
  const people=await c.people();
  assert.deepEqual(people,await old.people());
  assert.equal(people.people.length,2);
  for(const person of people.people){
    assert.deepEqual(await c.personPhotos(person.id),await old.personPhotos(person.id));
    assert.equal(await c.personThumbnail(person.id),await old.personThumbnail(person.id));
    const p=(await c.personPhotos(person.id)).photos[0];
    assert.ok(p);
    assert.equal(await c.preview(p.id),await old.preview(p.id));
  }
  const videos=await c.libraryVideos();
  assert.deepEqual(videos,await old.libraryVideos());
  assert.equal(videos.videos[0].id,DEMO_VIDEO_ID);
  assert.equal(videos.videos[0].duration,'00:00:20.000');
});

test('modern fixture accepts only exact reviewed nested filters and scoped finite cursors',async()=>{
  const first=await modernExtendedDemoFetch(path,post(body));
  assert.equal(first.status,200);
  const {assets}=await first.json();
  assert.equal(assets.items.length,12);
  assert.equal(typeof assets.nextCursor,'string');assert.equal(assets.nextPage,null);
  assert.equal((await modernExtendedDemoFetch(path,post({...body,cursor:assets.nextCursor}))).status,200);
  const c=modern();await c.version();const album=(await c.albums())[0];
  const albumFilter={type:{eq:'IMAGE'},visibility:{in:['timeline','archive']},albumIds:{any:[album.id]}};
  const albumResponse=await modernExtendedDemoFetch(path,post({...body,filter:albumFilter}));
  const albumCursor=(await albumResponse.json()).assets.nextCursor;
  assert.notEqual(albumCursor,assets.nextCursor);
  for(const bad of [
    {...body,page:1},{...body,filter:{type:'IMAGE',visibility:'timeline'}},
    {...body,filter:{type:{eq:'IMAGE'}}},{...body,filter:{...filter,visibility:{eq:'locked'}}},
    {...body,filter:{...filter,visibility:{eq:'hidden'}}},{...body,filter:{...filter,or:[{}]}},
    {...body,filter:{...filter,isFavorite:{eq:false}}},{...body,filter:{...filter,extra:1}},
    {...body,orderBy:{field:'rating',direction:'asc'}},{...body,size:1000},
    {...body,cursor:albumCursor},{...body,cursor:'synthetic-v342:timeline:other'},
    {...body,cursor:null},{...body,filter:albumFilter,cursor:assets.nextCursor},
    {...body,filter:{...filter,isFavorite:{eq:true}},cursor:assets.nextCursor},
    null,[],{visibility:'timeline',type:'IMAGE',page:1,size:50},
  ])assert.equal((await modernExtendedDemoFetch(path,post(bad))).status,400,JSON.stringify(bad));
  assert.equal((await modernExtendedDemoFetch(path,post({...body,filter:{...albumFilter,albumIds:{any:['12345678-1234-4234-8234-123456789012']}}}))).status,404);
});

test('modern fixture rejects foreign origins, keys, mutation routes and aborted requests',async()=>{
  assert.equal((await modernExtendedDemoFetch('https://example.test/api/search/metadata',post(body))).status,403);
  assert.equal((await modernExtendedDemoFetch(path,{...post(body),headers:{'x-api-key':'wrong','Content-Type':'application/json'}})).status,403);
  assert.equal((await modernExtendedDemoFetch(path,{...post(body),redirect:'follow' as never})).status,403);
  assert.equal((await modernExtendedDemoFetch(origin+'/api/albums',{...get,method:'DELETE'})).status,404);
  assert.equal((await modernExtendedDemoFetch(origin+'/api/people',{...get,method:'POST'})).status,404);
  assert.equal((await modernExtendedDemoFetch(origin+'/api/assets/'+DEMO_VIDEO_ID+'/video/playback',get)).status,404);
  assert.equal((await modernExtendedDemoFetch(origin+'/api/assets/'+DEMO_VIDEO_ID+'/thumbnail?size=original',get)).status,404);
  assert.equal((await modernExtendedDemoFetch(path,{...post(body),body:'{'})).status,400);
  const controller=new AbortController();controller.abort();
  await assert.rejects(modernExtendedDemoFetch(path,{...post(body),signal:controller.signal}));
});
