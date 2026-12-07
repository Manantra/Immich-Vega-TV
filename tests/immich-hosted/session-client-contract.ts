// SPDX-License-Identifier: GPL-3.0-only
// One actual read-only client across real fixture permission changes.
import {createInterface} from 'node:readline';
import {ImmichClient,ImmichError,searchPageNumber} from '../../src/immich/client.ts';
import {fixtureOrigin,fixtureTransport} from './client-transport.ts';
import type {SearchPage} from '../../src/immich/client.ts';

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
  require(failure instanceof ImmichError&&['permission','server'].includes(failure.kind));
}
async function run(){
  require(admitted);
  const input=createInterface({input:process.stdin,crlfDelay:Infinity});
  const lines=input[Symbol.asyncIterator]();
  async function line(max:number){
    const row=await lines.next();
    require(!row.done&&row.value.length<=max);
    return row.value;
  }
  async function expect(command:string){require(await line(64)===command);}
  try{
    stage='input';
    const data=JSON.parse(await line(8192));
    require(data!==null&&typeof data==='object'&&Object.keys(data).sort().join(',')==='album,key,ownAlbum,ownPhoto,photos,videos');
    const {album,key,ownAlbum,ownPhoto,photos,videos}=data;
    const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
    require(typeof key==='string'&&/^[\x21-\x7e]{1,512}$/.test(key));
    require(Array.isArray(photos)&&photos.length===54&&Array.isArray(videos)&&videos.length===13);
    const all=[album,ownAlbum,ownPhoto,...photos,...videos];
    require(all.every(v=>typeof v==='string'&&uuid.test(v))&&new Set(all).size===all.length);
    const transport=fixtureTransport(key);
    // Do not mistake unrelated HTTP 5xx failures for successful revocation.
    let unexpectedStatus=false;
    const client=new ImmichClient(fixtureOrigin,key,async(url,init)=>{
      const response=await transport(url,init);
      if(![200,400,403].includes(response.status))unexpectedStatus=true;
      return response;
    });
    function pass(phase:string){
      require(!unexpectedStatus);
      console.log('PASS session '+phase);
    }
    stage='version';require(await client.versionForLiveConnection()===3);
    const visiblePhotos=photos.slice(0,53).reverse(), visibleVideos=videos.slice().reverse();
    const albumPhotos=photos.slice().reverse();
    let albumCursor:SearchPage, photoCursor:SearchPage, videoCursor:SearchPage;
    const oldPhoto=photos[0];
    async function ownOnly(){
      ids(await client.albums(),[ownAlbum]);
      const own=await client.albumPhotos(ownAlbum,3);ids(own.photos,[ownPhoto]);require(own.nextPage===null);
      image(await client.preview(ownPhoto));
      const timeline=await client.libraryPhotos();ids(timeline.photos,[ownPhoto]);require(timeline.nextPage===null);
      const video=await client.libraryVideos();ids(video.videos,[]);require(video.nextPage===null);
    }
    function cursor(next:SearchPage|null){
      require(next!==null&&typeof next!=='number'&&searchPageNumber(next)===2);
      require(client.previousSearchPage(next)===1);
      return next;
    }
    async function directAllowed(){
      image(await client.preview(oldPhoto));
      const result=await client.viewerImage(oldPhoto);image(result.uri);require(result.quality==='preview');
    }
    async function directDenied(){
      await denied(()=>client.preview(oldPhoto));await denied(()=>client.viewerImage(oldPhoto));
    }
    stage='baseline';await ownOnly();await denied(()=>client.albumPhotos(album,3));await directDenied();
    pass('baseline');
    stage='album-granted';await expect('album-granted');
    const first=await client.albumPhotos(album,3);ids(first.photos,albumPhotos.slice(0,50));
    albumCursor=cursor(first.nextPage);
    const tail=await client.albumPhotos(album,3,albumCursor);ids(tail.photos,albumPhotos.slice(50));require(tail.nextPage===null);
    await directAllowed();
    pass('album-granted');
    stage='album-revoked';await expect('album-revoked');
    await denied(()=>client.albumPhotos(album,3,albumCursor));await denied(()=>client.albumPhotos(album,3));
    await directDenied();await ownOnly();
    pass('album-revoked');
    stage='partner-visible';await expect('partner-visible');
    ids(await client.albums(),[ownAlbum]);
    const timeline=[ownPhoto,...visiblePhotos];
    const p=await client.libraryPhotos();ids(p.photos,timeline.slice(0,50));photoCursor=cursor(p.nextPage);
    const p2=await client.libraryPhotos(false,photoCursor);ids(p2.photos,timeline.slice(50));require(p2.nextPage===null);
    const v=await client.libraryVideos();ids(v.videos,visibleVideos.slice(0,12));videoCursor=cursor(v.nextPage);
    const v2=await client.libraryVideos(videoCursor);ids(v2.videos,visibleVideos.slice(12));require(v2.nextPage===null);
    await directAllowed();await denied(()=>client.albumPhotos(album,3,albumCursor));
    pass('partner-visible');
    async function reducedTimeline(){
      // A server may invalidate a cursor whose search universe changed.
      // Accept only an explicit server/permission rejection, or an empty
      // terminal page; never accept a previously shared media identity.
      async function emptyOrRejected<T>(get:()=>Promise<T>,check:(page:T)=>void){
        let page:T;
        try{page=await get();}catch(e){
          require(e instanceof ImmichError&&['permission','server'].includes(e.kind));return;
        }
        check(page);
      }
      await emptyOrRejected(()=>client.libraryPhotos(false,photoCursor),p=>{ids(p.photos,[]);require(p.nextPage===null);});
      await emptyOrRejected(()=>client.libraryVideos(videoCursor),v=>{ids(v.videos,[]);require(v.nextPage===null);});
      await ownOnly();
    }
    stage='partner-hidden';await expect('partner-hidden');
    await reducedTimeline();await directAllowed();
    pass('partner-hidden');
    stage='partner-revoked';await expect('partner-revoked');
    await reducedTimeline();await directDenied();await denied(()=>client.albumPhotos(album,3,albumCursor));
    pass('partner-revoked');
    stage='finish';require((await lines.next()).done);
  }finally{input.close();}
}
run().catch(()=>{console.error('FAIL session stage '+stage);process.exitCode=1;});
