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
  require(input.length<8192);
  const {key,limited,wrong,album,photos,phase,videos,people,second}=JSON.parse(input);
  const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
  require([key,limited,wrong].every(v=>typeof v==='string'&&/^[\x21-\x7e]{1,512}$/.test(v)));
  require(uuid.test(album)&&Array.isArray(photos)&&photos.length===55&&photos.every(v=>uuid.test(v))&&new Set(photos).size===55);
  require(Array.isArray(videos)&&videos.length===14&&videos.every((v,i)=>Array.isArray(v)&&
    v.length===2&&uuid.test(v[0])&&v[1]===1000+(i+1)*250)&&
    new Set([...photos,...videos.map(v=>v[0])]).size===69);
  require(Array.isArray(people)&&people.length===3&&people.every(v=>uuid.test(v))&&new Set(people).size===3);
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
  const major=await client.versionForLiveConnection();require(major===3);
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
  const foreign=clientFor(key);require(await foreign.versionForLiveConnection()===3);
  await errorKind(()=>foreign.libraryPhotos(false,timelineCursor),'config');
  stage='people-video';
  const peoplePage=await client.people();
  require(peoplePage.nextPage===null&&peoplePage.people.length===2);
  const peopleById=new Map(peoplePage.people.map(p=>[p.id,p.name]));
  require(peopleById.get(people[0])==='Synthetic person A'&&peopleById.get(people[1])==='Synthetic person B');
  stage='person-photos';
  const personA=await client.personPhotos(people[0]);
  ids(personA.photos,[photos[2],photos[1],photos[0]]);require(personA.nextPage===null);
  const personB=await client.personPhotos(people[1]);
  ids(personB.photos,[photos[4],photos[3]]);require(personB.nextPage===null);
  await errorKind(()=>client.personPhotos(people[0],timelineCursor),'config');
  stage='person-images';
  for(const person of people.slice(0,2))image(await client.personThumbnail(person));
  stage='video-pages';
  const expected=videos.slice(0,13).reverse();
  function checkVideos(actual:Awaited<ReturnType<ImmichClient['libraryVideos']>>,offset:number,count:number){
    const subset=expected.slice(offset,offset+count);
    ids(actual.videos,subset.map(v=>v[0]));
    for(let i=0;i<subset.length;i++){
      const millis=subset[i][1];
      const duration='00:00:'+String(Math.floor(millis/1000)).padStart(2,'0')+'.'+String(millis%1000).padStart(3,'0');
      require(actual.videos[i].type==='VIDEO'&&actual.videos[i].duration===duration);
    }
  }
  const firstVideo=await client.libraryVideos();
  checkVideos(firstVideo,0,12);
  const videoCursor=firstVideo.nextPage;
  require(videoCursor!==null&&typeof videoCursor!=='number'&&searchPageNumber(videoCursor)===2);
  const secondVideo=await client.libraryVideos(videoCursor);
  checkVideos(secondVideo,12,1);require(secondVideo.nextPage===null);
  const previous=client.previousSearchPage(videoCursor);require(previous===1);
  checkVideos(await client.libraryVideos(previous),0,12);
  await errorKind(()=>client.libraryVideos(timelineCursor),'config');
  await errorKind(()=>client.libraryPhotos(false,videoCursor),'config');
  // Playback URL construction only; never request a video or range.
  require(client.videoPlaybackUrl(expected[0][0])===fixtureOrigin+'/api/assets/'+expected[0][0]+'/video/playback');
  let playbackRejected=false;
  try {await fixtureTransport(key)(client.videoPlaybackUrl(expected[0][0]),
    {method:'GET',headers:{'x-api-key':key},redirect:'error',credentials:'omit'});}
  catch {playbackRejected=true;}
  require(playbackRejected);
  stage='images';
  image(await client.preview(photos[0]));
  const viewer=await client.viewerImage(photos[0]);image(viewer.uri);require(viewer.quality==='preview');
  const economy=await client.viewerImage(photos[0],undefined,'thumbnail');
  image(economy.uri);require(economy.quality==='thumbnail');
  stage='permission-errors';
  const limitedClient=clientFor(limited);require(await limitedClient.versionForLiveConnection()===3);
  await errorKind(()=>limitedClient.libraryPhotos(),'permission');
  await errorKind(()=>clientFor(limited).preview(photos[0]),'permission');
  await errorKind(()=>limitedClient.people(),'permission');
  await errorKind(()=>limitedClient.personThumbnail(people[0]),'permission');
  await errorKind(()=>clientFor(wrong).albums(),'auth');
  stage='account-isolation';
  require(second&&typeof second.key==='string'&&/^[\x21-\x7e]{1,512}$/.test(second.key)&&
    second.key!==key&&second.key!==limited&&second.key!==wrong&&uuid.test(second.album)&&
    second.album!==album&&uuid.test(second.photo)&&!photos.includes(second.photo)&&
    !videos.some(v=>v[0]===second.photo));
  const other=clientFor(second.key);
  require(await other.versionForLiveConnection()===3);
  const ownAlbums=await other.albums();ids(ownAlbums,[second.album]);require(ownAlbums[0].assetCount===1);
  for(const favorite of [false,true]){
    const page=await other.libraryPhotos(favorite);
    ids(page.photos,[second.photo]);require(page.nextPage===null);
  }
  const ownPage=await other.albumPhotos(second.album,3);
  ids(ownPage.photos,[second.photo]);require(ownPage.nextPage===null);
  const otherPeople=await other.people();
  require(otherPeople.people.length===0&&otherPeople.nextPage===null);
  const otherVideos=await other.libraryVideos();
  require(otherVideos.videos.length===0&&otherVideos.nextPage===null);
  image(await other.preview(second.photo));
  async function deniedImage(action:()=>Promise<unknown>){
    let rejected=false;
    try{await action();}catch(e){rejected=e instanceof ImmichError&&(e.kind==='permission'||e.kind==='server');}
    require(rejected);
  }
  await deniedImage(()=>other.preview(photos[0]));
  await deniedImage(()=>other.personThumbnail(people[0]));
  await deniedImage(()=>client.preview(second.photo));
  await errorKind(()=>other.libraryPhotos(false,timelineCursor),'config');
  console.log('PASS client active contract');
}
run().catch(()=>{console.error('FAIL client stage '+stage);process.exitCode=1;});
