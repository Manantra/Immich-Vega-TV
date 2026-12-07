// SPDX-License-Identifier: GPL-3.0-only
// Actual app client against disposable partner fixtures; no native playback.
import {readFileSync} from 'node:fs';
import {ImmichClient,ImmichError,searchPageNumber} from '../../src/immich/client.ts';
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
async function rejected(action:()=>Promise<unknown>,kinds:string[]) {
  let failure:unknown;
  try {await action();}catch(e){failure=e;}
  require(failure instanceof ImmichError&&kinds.includes(failure.kind));
}
async function run(){
  require(admitted);
  stage='input';
  const raw=readFileSync(0,'utf8');
  require(raw.length<=8192);
  const input=JSON.parse(raw);
  require(input!==null&&typeof input==='object'&&Object.keys(input).sort().join(',')==='archive,key,ownAlbum,ownPhoto,phase,photos,privateAlbum,videos');
  const {archive,key,ownAlbum,ownPhoto,phase,photos,privateAlbum,videos}=input;
  const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
  require(typeof key==='string'&&/^[\x21-\x7e]{1,512}$/.test(key));
  require(['before','granted','visible','hidden','revoked'].includes(phase));
  require(Array.isArray(photos)&&photos.length===53&&Array.isArray(videos)&&videos.length===13);
  const all=[archive,ownAlbum,ownPhoto,privateAlbum,...photos,...videos];
  require(all.every(v=>typeof v==='string'&&uuid.test(v))&&new Set(all).size===all.length);
  const client=new ImmichClient(fixtureOrigin,key,fixtureTransport(key));
  const visible=phase==='visible';
  const shared=phase==='granted'||visible||phase==='hidden';
  stage='version';
  require(await client.versionForLiveConnection()===3);
  stage='own';
  const albums=await client.albums();ids(albums,[ownAlbum]);require(albums[0].assetCount===1);
  const own=await client.albumPhotos(ownAlbum,3);ids(own.photos,[ownPhoto]);require(own.nextPage===null);
  image(await client.preview(ownPhoto));
  stage='timeline';
  const expected=visible?[ownPhoto,...photos.slice().reverse()]:[ownPhoto];
  const first=await client.libraryPhotos();ids(first.photos,expected.slice(0,50));
  if(visible){
    const next=first.nextPage;
    require(next!==null&&typeof next!=='number'&&searchPageNumber(next)===2);
    require(client.previousSearchPage(next)===1);
    const second=await client.libraryPhotos(false,next);ids(second.photos,expected.slice(50));require(second.nextPage===null);
    const replay=await client.libraryPhotos(false,next);ids(replay.photos,expected.slice(50));require(replay.nextPage===null);
    await rejected(()=>client.libraryVideos(next),['config']);
    await rejected(()=>client.albumPhotos(ownAlbum,3,next),['config']);
  }else require(first.nextPage===null);
  stage='videos';
  const expectedVideos=visible?videos.slice().reverse():[];
  const firstVideo=await client.libraryVideos();ids(firstVideo.videos,expectedVideos.slice(0,12));
  if(visible){
    const next=firstVideo.nextPage;
    require(next!==null&&typeof next!=='number'&&searchPageNumber(next)===2);
    require(client.previousSearchPage(next)===1);
    const second=await client.libraryVideos(next);ids(second.videos,expectedVideos.slice(12));require(second.nextPage===null);
    const replay=await client.libraryVideos(next);ids(replay.videos,expectedVideos.slice(12));require(replay.nextPage===null);
    await rejected(()=>client.libraryPhotos(false,next),['config']);
  }else require(firstVideo.nextPage===null);
  stage='direct';
  if(shared){
    image(await client.preview(photos[0]));
    const viewer=await client.viewerImage(photos[0]);image(viewer.uri);require(viewer.quality==='preview');
  }else{
    await rejected(()=>client.preview(photos[0]),['permission','server']);
    await rejected(()=>client.viewerImage(photos[0]),['permission','server']);
  }
  stage='unshared';
  await rejected(()=>client.albumPhotos(privateAlbum,3),['permission','server']);
  await rejected(()=>client.preview(archive),['permission','server']);
  await rejected(()=>client.viewerImage(archive),['permission','server']);
  console.log('PASS client partner '+phase);
}
run().catch(()=>{console.error('FAIL partner client stage '+stage);process.exitCode=1;});
