// SPDX-License-Identifier: GPL-3.0-only
// Execute the unmodified app client on synthetic actual-server fixtures only.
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
function require(ok:unknown):asserts ok {if(!ok)throw new Error('contract mismatch');}
async function errorKind(action:()=>Promise<unknown>,kind:string){
  let error:unknown;
  try {await action();}catch(e){error=e;}
  require(error instanceof ImmichError&&error.kind===kind);
}
function ids(actual:{id:string}[],expected:string[]){
  require(JSON.stringify(actual.map(item=>item.id))===JSON.stringify(expected));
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
  require(uuid.test(album)&&Array.isArray(photos)&&photos.length===5&&photos.every(v=>uuid.test(v)));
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
  const albums=await client.albums();ids(albums,[album]);require(albums[0].assetCount===4);
  stage='timeline';
  const timeline=await client.libraryPhotos();ids(timeline.photos,[photos[2],photos[1],photos[0]]);
  require(timeline.nextPage===null);
  stage='favorites';
  const favorites=await client.libraryPhotos(true);ids(favorites.photos,[photos[2],photos[0]]);
  require(favorites.nextPage===null);
  stage='album-photos';
  const albumPhotos=await client.albumPhotos(album,major);
  ids(albumPhotos.photos,[photos[3],photos[2],photos[1],photos[0]]);
  require(albumPhotos.nextPage===null);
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
