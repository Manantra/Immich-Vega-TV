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
