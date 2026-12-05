// SPDX-License-Identifier: GPL-3.0-only
// Execute the unmodified app client on synthetic actual-server fixtures only.
import {readFileSync} from 'node:fs';
import {ImmichClient,ImmichError,searchPageNumber} from '../../src/immich/client.ts';
import type {PhotoPage,SearchPage} from '../../src/immich/client.ts';
import {fixtureOrigin,fixtureTransport} from './client-transport.ts';

const admitted=process.env.GITHUB_ACTIONS==='true'&&
  process.env.RUNNER_ENVIRONMENT==='github-hosted'&&
  process.env.GITHUB_EVENT_NAME==='workflow_dispatch'&&
  process.env.GITHUB_REPOSITORY==='Manantra/Immich-Vega-TV'&&
  process.env.GITHUB_REF==='refs/heads/feature/immich-photo-mvp'&&
  process.env.IMMICH_HOSTED_CONTRACT_APPROVED==='1';
let stage='admission';
function require(ok:unknown):asserts ok {if(!ok)throw new Error('contract mismatch');}
async function errorKind(action:()=>Promise<unknown>,kind:string){
  let error:unknown;
  try {await action();}catch(e){error=e;}
  require(error instanceof ImmichError&&error.kind===kind);
}
function ids(actual:{id:string}[],expected:string[]){
  require(JSON.stringify(actual.map(item=>item.id))===JSON.stringify(expected));
}
async function twoPages(client:ImmichClient,load:(page:SearchPage)=>Promise<PhotoPage>,expected:string[]){
  require(expected.length>50&&expected.length<=100);
  const first=await load(1);ids(first.photos,expected.slice(0,50));
  const next=first.nextPage;
  require(next!==null&&typeof next!=='number'&&searchPageNumber(next)===2);
  require(client.previousSearchPage(next)===1);
  const second=await load(next);ids(second.photos,expected.slice(50));
  require(second.nextPage===null);
  const replay=await load(next);ids(replay.photos,expected.slice(50));
  require(replay.nextPage===null);
  return next;
}
function image(uri:string){require(/^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+/]+={0,2}$/.test(uri));}

async function run(){
  require(admitted);
  stage='fixture-input';
  const input=readFileSync(0,'utf8');
  require(input.length<4096);
  const {key,limited,wrong,album,photos,phase}=JSON.parse(input);
  const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
  require([key,limited,wrong].every(v=>typeof v==='string'&&/^[\x21-\x7e]{1,512}$/.test(v)));
  require(uuid.test(album)&&Array.isArray(photos)&&photos.length===55&&photos.every(v=>uuid.test(v))&&new Set(photos).size===55);
  const clientFor=(secret:string)=>new ImmichClient(fixtureOrigin,secret,fixtureTransport(secret));
  const client=clientFor(key);
  if(phase==='revoked'){
    stage='revoked';
    await errorKind(()=>client.albums(),'auth');
    console.log('PASS client revoked key');
    return;
  }
  require(phase==='active');
  stage='version';
  const major=await client.version();require(major===3);
  stage='albums';
  const albums=await client.albums();ids(albums,[album]);require(albums[0].assetCount===54);
  stage='timeline';
  const timelineCursor=await twoPages(client,p=>client.libraryPhotos(false,p),photos.slice(0,53).reverse());
  stage='favorites';
  await twoPages(client,p=>client.libraryPhotos(true,p),[photos[0],...photos.slice(2,53)].reverse());
  await errorKind(()=>client.libraryPhotos(true,timelineCursor),'config');
  stage='album-photos';
  await twoPages(client,p=>client.albumPhotos(album,major,p),photos.slice(0,54).reverse());
  await errorKind(()=>client.albumPhotos(album,major,timelineCursor),'config');
  const foreign=clientFor(key);require(await foreign.version()===3);
  await errorKind(()=>foreign.libraryPhotos(false,timelineCursor),'config');
  stage='people-video';
  const people=await client.people();require(people.people.length===0&&people.nextPage===null);
  const videos=await client.libraryVideos();require(videos.videos.length===0&&videos.nextPage===null);
  stage='images';
  image(await client.preview(photos[0]));
  const viewer=await client.viewerImage(photos[0]);image(viewer.uri);require(viewer.quality==='preview');
  const economy=await client.viewerImage(photos[0],undefined,'thumbnail');
  image(economy.uri);require(economy.quality==='thumbnail');
  stage='permission-errors';
  const limitedClient=clientFor(limited);require(await limitedClient.version()===3);
  await errorKind(()=>limitedClient.libraryPhotos(),'permission');
  await errorKind(()=>clientFor(limited).preview(photos[0]),'permission');
  await errorKind(()=>clientFor(wrong).albums(),'auth');
  console.log('PASS client active contract');
}
run().catch(()=>{console.error('FAIL client stage '+stage);process.exitCode=1;});
