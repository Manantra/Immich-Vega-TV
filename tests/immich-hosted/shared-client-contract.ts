// SPDX-License-Identifier: GPL-3.0-only
// Actual app client, synthetic shared-album fixture only. No native renderer.
import {readFileSync} from 'node:fs';
import {ImmichClient,ImmichError} from '../../src/immich/client.ts';
import {fixtureOrigin,fixtureTransport} from './client-transport.ts';

const admitted=process.env.GITHUB_ACTIONS==='true'&&
  process.env.RUNNER_ENVIRONMENT==='github-hosted'&&
  process.env.GITHUB_EVENT_NAME==='workflow_dispatch'&&
  process.env.GITHUB_REPOSITORY==='Manantra/Immich-Vega-TV'&&
  process.env.GITHUB_REF==='refs/heads/feature/immich-photo-mvp'&&
  process.env.IMMICH_HOSTED_CONTRACT_APPROVED==='1';
let stage='admission';
function require(ok:unknown):asserts ok {if(!ok)throw Error('contract mismatch');}
function ids(actual:{id:string}[],expected:string[]) {
  require(JSON.stringify(actual.map(row=>row.id))===JSON.stringify(expected));
}
function image(uri:string) {require(/^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+/]+={0,2}$/.test(uri));}
async function denied(action:()=>Promise<unknown>) {
  let failure:unknown;
  try {await action();}catch(e){failure=e;}
  require(failure instanceof ImmichError&&(failure.kind==='permission'||failure.kind==='server'));
}
async function run(){
  require(admitted);
  stage='input';
  const raw=readFileSync(0,'utf8');
  require(raw.length<=4096);
  const input=JSON.parse(raw);
  require(input!==null&&typeof input==='object'&&Object.keys(input).sort().join(',')==='album,key,members,ownAlbum,ownPhoto,phase,privateAlbum,unsharedPhoto');
  const {album,key,members,ownAlbum,ownPhoto,phase,privateAlbum,unsharedPhoto}=input;
  const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
  require(typeof key==='string'&&/^[\x21-\x7e]{1,512}$/.test(key));
  require(phase==='before'||phase==='granted'||phase==='revoked');
  require(Array.isArray(members)&&members.length===3);
  const all=[album,ownAlbum,ownPhoto,privateAlbum,unsharedPhoto,...members];
  require(all.every(v=>typeof v==='string'&&uuid.test(v))&&new Set(all).size===all.length);
  const client=new ImmichClient(fixtureOrigin,key,fixtureTransport(key));
  stage='version';
  require(await client.versionForLiveConnection()===3);
  stage='albums';
  const albums=await client.albums();
  const expected=phase==='granted'?[album,ownAlbum]:[ownAlbum];
  require(albums.length===expected.length&&new Set(albums.map(a=>a.id)).size===expected.length&&albums.every(a=>expected.includes(a.id)));
  require(albums.find(a=>a.id===ownAlbum)?.assetCount===1);
  if(phase==='granted')require(albums.find(a=>a.id===album)?.assetCount===3);
  stage='own';
  const timeline=await client.libraryPhotos();ids(timeline.photos,[ownPhoto]);require(timeline.nextPage===null);
  const own=await client.albumPhotos(ownAlbum,3);ids(own.photos,[ownPhoto]);require(own.nextPage===null);
  image(await client.preview(ownPhoto));
  stage='shared';
  if(phase==='granted'){
    const page=await client.albumPhotos(album,3);ids(page.photos,[...members].reverse());require(page.nextPage===null);
    for(const id of members){
      image(await client.preview(id));
      const viewer=await client.viewerImage(id);image(viewer.uri);require(viewer.quality==='preview');
    }
  }else{
    // Exact server error semantics are independently checked in Python.
    await denied(()=>client.albumPhotos(album,3));
    for(const id of members){
      await denied(()=>client.preview(id));
      await denied(()=>client.viewerImage(id));
    }
  }
  stage='unshared';
  await denied(()=>client.albumPhotos(privateAlbum,3));
  await denied(()=>client.preview(unsharedPhoto));
  await denied(()=>client.viewerImage(unsharedPhoto));
  console.log('PASS client shared album '+phase);
}
run().catch(()=>{console.error('FAIL shared client stage '+stage);process.exitCode=1;});
