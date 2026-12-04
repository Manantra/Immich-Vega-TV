// SPDX-License-Identifier: GPL-3.0-only
// Separate finite offline fixture; no network, personal media or mutable image cache.
import type {ImmichTransport} from './client';
import {demoFetch} from './demo.ts';
import {extendedArtwork} from './extendedDemoArtwork.ts';

const id = (n: number) => '87654321-4321-4321-8321-'+String(n).padStart(12,'0');
const names = ['Amber ridge','Blue peaks','Violet dusk','Quiet valley','Copper hills','Moonrise',
  'Morning coast','Tidal reflections','Island light','Lagoon','Coral shore','Evening sea',
  'City at dawn','Tall windows','Courtyard','Harbor blocks','Terraces','Night skyline'];
const photos = names.map((name,i)=>({id:id(i+1),type:'IMAGE',originalFileName:name+' (synthetic).png',
  fileCreatedAt:new Date(Date.UTC(2026,10,28-i,12)).toISOString(),isFavorite:i%3===0}));
const indexes = Array.from({length:18},(_,i)=>i);
const collections: {en:string;de:string;indices:number[]}[] = [
  {en:'All demo photos',de:'Alle Demofotos',indices:indexes},
  {en:'Mountain landscapes',de:'Berglandschaften',indices:indexes.slice(0,6)},
  {en:'Coasts and islands',de:'Küsten und Inseln',indices:indexes.slice(6,12)},
  {en:'Architecture',de:'Architektur',indices:indexes.slice(12,18)},
  ...Array.from({length:9},(_,i)=>({en:'Color study '+(i+1),de:'Farbstudie '+(i+1),indices:[i,i+9]})),
];
const albums=collections.map((c,i)=>({id:id(101+i),albumName:c.en,assetCount:c.indices.length,
  albumThumbnailAssetId:photos[c.indices[0]].id}));
export function extendedAlbumName(albumId:string,language:'en'|'de'):string|undefined {
  const index=albums.findIndex(a=>a.id===albumId);
  return collections[index]?.[language];
}

const alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
function bytes(encoded:string):Uint8Array {
  const padding=encoded.endsWith('==')?2:encoded.endsWith('=')?1:0;
  const result=new Uint8Array(encoded.length/4*3-padding);
  for(let i=0,j=0;i<encoded.length;i+=4,j+=3){
    const value=(alphabet.indexOf(encoded[i])<<18)|(alphabet.indexOf(encoded[i+1])<<12)|
      (Math.max(0,alphabet.indexOf(encoded[i+2]))<<6)|Math.max(0,alphabet.indexOf(encoded[i+3]));
    result[j]=(value>>>16)&255;
    if(j+1<result.length)result[j+1]=(value>>>8)&255;
    if(j+2<result.length)result[j+2]=value&255;
  }
  return result;
}
const json=(data:unknown)=>new Response(JSON.stringify(data),{headers:{'Content-Type':'application/json'}});
const fail=(status:number)=>new Response(null,{status});
export const extendedDemoFetch:ImmichTransport=async(input,init)=>{
  const match=/^https:\/\/demo\.invalid(\/[^?#]*)(?:\?([^#]*))?$/.exec(input);
  if(!match||init.redirect!=='error'||init.credentials!=='omit'||new Headers(init.headers).get('x-api-key')!=='demo-only')return fail(403);
  if(init.signal?.aborted)throw new Error('aborted');
  const path=match[1],query=match[2]??'';
  if(path==='/api/albums'&&init.method==='GET'&&!query)return json(albums);
  if(path==='/api/server/version'&&init.method==='GET'&&!query)return json({major:3});
  // People and video remain the original tiny, explicitly synthetic fixtures.
  if(path==='/api/people'||/^\/api\/people\/[0-9a-f-]+\/thumbnail$/.test(path))return demoFetch(input,init);
  if(path==='/api/search/metadata'&&init.method==='POST'&&!query){
    let body;
    try{body=JSON.parse(String(init.body));}catch{return fail(400);}
    if(!body||!Number.isSafeInteger(body.page)||body.page<1)return fail(400);
    if(body.type==='VIDEO')return demoFetch(input,init);
    if(body.type!=='IMAGE')return fail(400);
    if(body.personIds)return demoFetch(input,init);
    let selected=photos;
    if(body.albumIds){
      if(!Array.isArray(body.albumIds)||body.albumIds.length!==1)return fail(400);
      const album=albums.findIndex(a=>a.id===body.albumIds[0]);
      if(album<0)return fail(404);
      selected=collections[album].indices.map(i=>photos[i]);
    }else if(body.visibility!=='timeline')return fail(400);
    if(body.isFavorite===true)selected=selected.filter(p=>p.isFavorite);
    // Server-style pagination: one full local gallery page, then six more.
    const size=12, start=(body.page-1)*size;
    return json({assets:{items:selected.slice(start,start+size),nextPage:start+size<selected.length?String(body.page+1):null}});
  }
  const i=photos.findIndex(p=>path==='/api/assets/'+p.id+'/thumbnail');
  if(i>=0&&init.method==='GET'&&(query==='size=thumbnail'||query==='size=preview')){
    const quality=query==='size=preview'?'preview':'thumbnail';
    return new Response(bytes(extendedArtwork[i][quality]),{headers:{'Content-Type':'image/png'}});
  }
  // Existing person galleries use only the original synthetic photo identities.
  if(/^\/api\/assets\/12345678-1234-4234-8234-12345678900[234]\/thumbnail$/.test(path)
      &&init.method==='GET'&&(query==='size=thumbnail'||query==='size=preview'))return demoFetch(input,init);
  return fail(404);
};

// A second, strict synthetic API dialect exercises the same assets through
// the Immich 3.2+ search contract. It is not a real server implementation.
// Keep the original numbered fixture independent for legacy regression tests.
function object(value:unknown):Record<string,unknown>|null {
  return value!==null&&typeof value==='object'&&!Array.isArray(value)?value as Record<string,unknown>:null;
}
function exactKeys(value:Record<string,unknown>,keys:string[]):boolean {
  return Object.keys(value).length===keys.length&&keys.every(key=>Object.prototype.hasOwnProperty.call(value,key));
}
function equals(value:unknown,expected:unknown):boolean {
  if(Array.isArray(expected))return Array.isArray(value)&&value.length===expected.length&&expected.every((v,i)=>equals(value[i],v));
  const e=object(expected),v=object(value);
  return e!==null?v!==null&&exactKeys(v,Object.keys(e))&&Object.keys(e).every(k=>equals(v[k],e[k])):value===expected;
}
const modernPersonIds=['12345678-1234-4234-8234-123456789011','12345678-1234-4234-8234-123456789012'];
export const modernExtendedDemoFetch:ImmichTransport=async(input,init)=>{
  const match=/^https:\/\/demo\.invalid(\/[^?#]*)(?:\?([^#]*))?$/.exec(input);
  if(!match||init.redirect!=='error'||init.credentials!=='omit'||new Headers(init.headers).get('x-api-key')!=='demo-only')return fail(403);
  if(init.signal?.aborted)throw new Error('aborted');
  const path=match[1],query=match[2]??'';
  if(path==='/api/server/version'&&init.method==='GET'&&!query&&init.body==null)
    return json({major:3,minor:4,patch:2,prerelease:null,featureLevel:0});
  if(path!=='/api/search/metadata'){
    // Delegate only known read routes; the legacy demo is never a fallback
    // for an invalid modern search request.
    if(init.method!=='GET'||init.body!=null)return fail(404);
    if((path==='/api/albums'&&!query)||
      (path==='/api/people'&&query==='withHidden=false&size=12&page=1')||
      (modernPersonIds.some(id=>path==='/api/people/'+id+'/thumbnail')&&!query)||
      (/^\/api\/assets\/[0-9a-f-]+\/thumbnail$/.test(path)&&(query==='size=thumbnail'||query==='size=preview')))
      return extendedDemoFetch(input,init);
    return fail(404);
  }
  if(init.method!=='POST'||query||typeof init.body!=='string'||init.body.length>16384||
     new Headers(init.headers).get('content-type')!=='application/json')return fail(400);
  let body:Record<string,unknown>|null;
  try{body=object(JSON.parse(init.body));}catch{return fail(400);}
  if(!body||!exactKeys(body,['filter','orderBy','size',...(Object.prototype.hasOwnProperty.call(body,'cursor')?['cursor']:[])]))return fail(400);
  if(!equals(body.orderBy,{field:'fileCreatedAt',direction:'desc'}))return fail(400);
  const filter=object(body.filter);
  if(!filter)return fail(400);
  let scope:string,selected:typeof photos=photos;
  let delegated:Record<string,unknown>|undefined;
  const image={type:{eq:'IMAGE'},visibility:{eq:'timeline'}};
  const album=object(filter.albumIds);
  const person=object(filter.personIds);
  if(equals(filter,image)&&body.size===50){
    scope='timeline';
  }else if(equals(filter,{...image,isFavorite:{eq:true}})&&body.size===50){
    scope='favorites';selected=photos.filter(p=>p.isFavorite);
  }else if(album&&Array.isArray(album.any)&&album.any.length===1&&typeof album.any[0]==='string'&&
      equals(filter,{type:{eq:'IMAGE'},visibility:{in:['timeline','archive']},albumIds:{any:[album.any[0]]}})&&body.size===50){
    const albumId=album.any[0];
    const index=albums.findIndex(a=>a.id===albumId);
    if(index<0)return fail(404);
    scope='album:'+albums[index].id;selected=collections[index].indices.map(i=>photos[i]);
  }else if(person&&Array.isArray(person.any)&&person.any.length===1&&typeof person.any[0]==='string'&&
      equals(filter,{...image,personIds:{any:[person.any[0]]}})&&body.size===50){
    const personId=person.any[0];
    if(!modernPersonIds.includes(personId))return fail(404);
    scope='person:'+personId;
    delegated={personIds:[personId],visibility:'timeline',type:'IMAGE',page:1,size:50};
  }else if(equals(filter,{type:{eq:'VIDEO'},visibility:{eq:'timeline'}})&&body.size===12){
    scope='videos';delegated={visibility:'timeline',type:'VIDEO',page:1,size:12};
  }else return fail(400);
  // A finite deterministic token specific to a known search, not an arbitrary
  // offset accepted from the caller. The fixture has at most two pages.
  const cursor='synthetic-v342:'+scope+':next';
  if(delegated){
    if('cursor' in body)return fail(400);
    const response=await demoFetch(input,{...init,body:JSON.stringify(delegated)});
    if(!response.ok)return response;
    const raw=await response.json() as {assets:{items:Record<string,unknown>[];nextPage:unknown}};
    if(raw.assets.nextPage!==null)return fail(500);
    const items=raw.assets.items.map(a=>({...a,visibility:'timeline',isTrashed:false,
      isFavorite:a.isFavorite===true,duration:a.type==='VIDEO'?20000:null}));
    return json({assets:{count:items.length,items,facets:[],nextCursor:null,nextPage:null,total:items.length},
      albums:{count:0,items:[],facets:[],nextPage:null,total:0}});
  }
  // Deliberately keep the existing 12+6 demo pagination so remote tests
  // exercise the cursor even though the real request asks for up to 50.
  const start='cursor' in body?12:0;
  if(start&& (body.cursor!==cursor||selected.length<=12))return fail(400);
  const items=selected.slice(start,start+12).map(a=>({...a,visibility:'timeline',isTrashed:false,duration:null}));
  return json({assets:{count:items.length,items,facets:[],nextCursor:start+12<selected.length?cursor:null,nextPage:null,total:selected.length},
    albums:{count:0,items:[],facets:[],nextPage:null,total:0}});
};
