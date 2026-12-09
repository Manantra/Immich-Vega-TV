// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {inflateSync} from 'node:zlib';
import {createHash} from 'node:crypto';
import {ImmichClient} from '../src/immich/client.ts';
import {demoFetch, DEMO_VIDEO_ID} from '../src/immich/demo.ts';
import {extendedDemoFetch, extendedAlbumName} from '../src/immich/extendedDemo.ts';
import {galleryPage,pageRange,PAGE_SIZE} from '../src/ui/gallery.ts';

const client=()=>new ImmichClient('https://demo.invalid','demo-only',extendedDemoFetch);
const init={method:'GET',redirect:'error',credentials:'omit',headers:{'x-api-key':'demo-only'}} as const;
function crc32(data:Buffer) {
  let crc=-1;
  for(const byte of data){crc^=byte;for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);}
  return (~crc)>>>0;
}
function inspectPng(uri:string){
  assert.ok(uri.startsWith('data:image/png;base64,'));
  const png=Buffer.from(uri.split(',')[1],'base64');
  assert.deepEqual([...png.subarray(0,8)],[137,80,78,71,13,10,26,10]);
  const width=png.readUInt32BE(16),height=png.readUInt32BE(20);
  assert.deepEqual([...png.subarray(24,29)],[8,2,0,0,0]);
  let cursor=8;const kinds:string[]=[];const compressed:Buffer[]=[];
  while(cursor<png.length){
    const len=png.readUInt32BE(cursor),kind=png.toString('ascii',cursor+4,cursor+8);
    assert.ok(cursor+12+len<=png.length);
    assert.equal(crc32(png.subarray(cursor+4,cursor+8+len)),png.readUInt32BE(cursor+8+len));
    kinds.push(kind);
    if(kind==='IDAT')compressed.push(png.subarray(cursor+8,cursor+8+len));
    cursor+=12+len;
  }
  assert.deepEqual(kinds,['IHDR','IDAT','IEND']);
  const pixels=inflateSync(Buffer.concat(compressed));
  assert.equal(pixels.length,height*(width*3+1));
  for(let y=0;y<height;y++)assert.equal(pixels[y*(width*3+1)],0);
  return {width,height,bytes:png.length,hash:createHash('sha256').update(pixels).digest('hex')};
}
test('extended demo provides thirteen localized albums and one full plus one partial photo page',async()=>{
  const c=client(),version=await c.version(),albums=await c.albums();
  assert.equal(albums.length,13);
  assert.equal(new Set(albums.map(a=>a.id)).size,13);
  assert.equal(new Set(albums.map(a=>extendedAlbumName(a.id,'de'))).size,13);
  assert.equal(extendedAlbumName(albums[0].id,'en'),'All demo photos');
  assert.equal(extendedAlbumName(albums[0].id,'de'),'Alle Demofotos');
  assert.equal(extendedAlbumName('unknown','en'),undefined);
  assert.deepEqual(pageRange(0,albums.length),{start:0,end:12});
  assert.deepEqual(pageRange(1,albums.length),{start:12,end:13});
  assert.equal(albums[0].assetCount,18);
  const a=await c.albumPhotos(albums[0].id,version);
  const b=await c.albumPhotos(albums[0].id,version,a.nextPage!);
  assert.equal(a.photos.length,PAGE_SIZE);
  assert.equal(a.nextPage,2);
  assert.equal(b.photos.length,6);
  assert.equal(b.nextPage,null);
  const all=[...a.photos,...b.photos];
  assert.equal(new Set(all.map(p=>p.id)).size,18);
  assert.equal(galleryPage(12,18),1);
  assert.deepEqual(pageRange(1,18),{start:12,end:18});
  assert.deepEqual((await c.libraryPhotos()).photos,a.photos);
  assert.deepEqual((await c.libraryPhotos(false,2)).photos,b.photos);
  assert.equal((await c.libraryPhotos(true)).photos.length,6);
  for(const album of albums){
    const first=await c.albumPhotos(album.id,version);
    const rest=first.nextPage?await c.albumPhotos(album.id,version,first.nextPage):{photos:[]};
    const ids=[...first.photos,...rest.photos].map(p=>p.id);
    assert.equal(ids.length,album.assetCount);
    assert.ok(ids.includes(album.coverId!));
    assert.ok(ids.every(id=>all.some(p=>p.id===id)));
  }
});
test('all 36 original synthetic PNGs decode with correct CRCs, dimensions and bounded size',async()=>{
  const c=client();
  const first=await c.libraryPhotos(),second=await c.libraryPhotos(false,2);
  const hashes=new Set<string>();
  let total=0;
  for(const [i,p] of [...first.photos,...second.photos].entries()){
    const thumb=inspectPng(await c.preview(p.id));
    const preview=await c.viewerImage(p.id,undefined,'preview');
    assert.equal(preview.quality,'preview');
    const large=inspectPng(preview.uri);
    const smallDims=[[320,180],[180,320],[240,240]][i%3];
    const largeDims=[[960,540],[540,960],[720,720]][i%3];
    assert.deepEqual([thumb.width,thumb.height],smallDims);
    assert.deepEqual([large.width,large.height],largeDims);
    assert.ok(thumb.bytes<64*1024);
    assert.ok(large.bytes<256*1024);
    assert.equal((await c.viewerImage(p.id,undefined,'thumbnail')).uri,await c.preview(p.id));
    hashes.add(thumb.hash);hashes.add(large.hash);total+=thumb.bytes+large.bytes;
  }
  assert.equal(hashes.size,36);
  assert.ok(total<256*1024);
});
test('fixture rejects foreign origin, credentials, unknown identities and unsupported sizes',async()=>{
  const c=client(),p=(await c.libraryPhotos()).photos[0];
  const path='/api/assets/'+p.id+'/thumbnail';
  for(const [url,options,status] of [
    ['https://example.test'+path+'?size=thumbnail',init,403],
    ['https://demo.invalid'+path+'?size=thumbnail',{...init,headers:{'x-api-key':'not-demo'}},403],
    ['https://demo.invalid'+path+'?size=original',init,404],
    ['https://demo.invalid/api/assets/00000000-0000-0000-0000-000000000000/thumbnail?size=thumbnail',init,404],
    ['https://demo.invalid/api/albums',{...init,method:'DELETE'},404],
  ] as const)assert.equal((await extendedDemoFetch(url,options)).status,status);
  const controller=new AbortController();controller.abort();
  await assert.rejects(extendedDemoFetch('https://demo.invalid'+path+'?size=preview',{...init,signal:controller.signal}));
});
test('original smoke fixture is unchanged; extended people and bundled video remain synthetic',async()=>{
  const original=new ImmichClient('https://demo.invalid','demo-only',demoFetch),c=client();
  assert.equal((await original.albums()).length,1);
  assert.equal((await original.libraryPhotos(true)).photos.length,2);
  const people=await c.people();
  assert.equal(people.people.length,2);
  for(const person of people.people){
    assert.ok((await c.personThumbnail(person.id)).startsWith('data:image/png;base64,'));
    const gallery=await c.personPhotos(person.id);
    assert.ok(gallery.photos.length);
    assert.ok((await c.preview(gallery.photos[0].id)).startsWith('data:image/png;base64,'));
  }
  assert.deepEqual((await c.libraryVideos()).videos.map(v=>v.id),[DEMO_VIDEO_ID]);
});
