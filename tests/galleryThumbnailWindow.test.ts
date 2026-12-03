// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createGalleryThumbnailWindow,thumbnailWindow} from '../src/ui/galleryThumbnailWindow.ts';
import type {ThumbnailTile} from '../src/ui/galleryThumbnailWindow.ts';
import type {ViewerSourceImage} from '../src/ui/viewerLifecycle.ts';
const page=Array.from({length:12},(_,i)=>'12345678-1234-4234-8234-'+String(i+1).padStart(12,'0'));
async function settle(){for(let i=0;i<20;i++)await Promise.resolve();}
function fixture(){
  type Job={id:string;signal:AbortSignal;resolve:(image:ViewerSourceImage)=>void;reject:()=>void};
  let job:Job|null=null,snapshot:readonly ThumbnailTile[]=[],failure=0,peak=0,serial=0;
  let invalidation:(()=>void)|undefined;
  const held=new Set<string>(),events:string[]=[];
  const owner=createGalleryThumbnailWindow({
    viewerImage:(id,signal,quality)=>{
      assert.equal(quality,'thumbnail');assert.equal(job,null);assert.ok(held.size<2);
      events.push('start '+id);return new Promise((resolve,reject)=>{job={id,signal,resolve,reject:()=>reject(Error('test'))};});
    },
    subscribeInvalidation:listener=>{invalidation=listener;return ()=>{invalidation=undefined;};},
  },{
    change:tiles=>{snapshot=tiles;assert.ok(tiles.filter(t=>t.uri).length<=2);},
    cleanupFailed:()=>{failure++;},
  });
  const complete=async(result:'released'|'failed'='released',quality:'thumbnail'|'preview'='thumbnail')=>{
    assert.ok(job);const current=job;job=null;
    const uri='file://synthetic/'+(++serial);held.add(uri);peak=Math.max(peak,held.size);
    current.resolve({uri,quality,release:()=>{
      assert.ok(held.delete(uri));events.push('release '+current.id);return result;
    }});await settle();
  };
  return {owner,held,events,complete,job:()=>job,tiles:()=>snapshot,peak:()=>peak,failure:()=>failure,
    invalidate:()=>invalidation?.(),reject:async()=>{assert.ok(job);const current=job;job=null;current.reject();await settle();}};
}
test('window keeps all 12 cards with focused and adjacent thumbnail targets',()=>{
  assert.deepEqual(thumbnailWindow(page,0),page.slice(0,2));
  assert.deepEqual(thumbnailWindow(page,11),[page[11],page[10]]);
  assert.deepEqual(thumbnailWindow(page.slice(0,1),0),[page[0]]);
  assert.deepEqual(thumbnailWindow([],0),[]);
  for(const [ids,focus] of [[page,12],[page,-1],[page,0.5],[[page[0],page[0]],0],[[...page,page[0]],0],[['../other'],0]] as const)
    assert.throws(()=>thumbnailWindow(ids,focus));
});
test('sequentially load two thumbnails; focus changes keep shared lease and release before next start',async()=>{
  const f=fixture();f.owner.show(page,0);assert.equal(f.tiles().length,12);
  await f.complete();await f.complete();
  const old=f.tiles()[1].uri;
  f.owner.show(page,1);
  assert.equal(f.tiles()[0].uri,undefined);assert.equal(f.tiles()[1].uri,old);
  assert.deepEqual(f.events.slice(-2),['release '+page[0],'start '+page[2]]);
  await f.complete();assert.equal(f.held.size,2);
  assert.equal(f.peak(),2);f.owner.close();assert.equal(f.held.size,0);
});
test('rapid focus changes cancel obsolete request and release late result before loading new targets',async()=>{
  const f=fixture();f.owner.show(page,0);const old=f.job()!;
  f.owner.show(page,5);f.owner.show(page,8);
  assert.equal(old.signal.aborted,true);assert.equal(f.job(),old);
  await f.complete();
  assert.deepEqual(f.events,['start '+page[0],'release '+page[0],'start '+page[8]]);
  await f.complete();await f.complete();
  assert.deepEqual(f.tiles().filter(t=>t.uri).map(t=>t.id),page.slice(8,10));
  f.owner.close();assert.equal(f.held.size,0);
});
test('page replacement retains only common targets and exposes no prior-page URI',async()=>{
  const f=fixture();f.owner.show(page,0);await f.complete();await f.complete();
  f.owner.show(page.slice(6),0);assert.equal(f.tiles().length,6);
  assert.ok(f.tiles().every(t=>!t.uri));assert.equal(f.held.size,0);
  await f.complete();await f.complete();f.owner.close();assert.equal(f.held.size,0);
});
test('background/session invalidation clears ready tiles and abandons pending work',async()=>{
  const f=fixture();f.owner.show(page,0);await f.complete();
  const job=f.job()!;f.invalidate();
  assert.equal(job.signal.aborted,true);assert.ok(f.tiles().every(t=>!t.uri));
  await f.complete();f.owner.show(page,4);f.owner.close();assert.equal(f.held.size,0);assert.equal(f.job(),null);
});
test('request failure does not retry in same window, retry allowed after leaving',async()=>{
  const f=fixture();f.owner.show(page,0);await f.reject();await f.complete();
  assert.equal(f.tiles()[0].state,'failed');f.owner.show(page,0);assert.equal(f.job(),null);
  f.owner.show(page,4);await f.complete();await f.complete();
  f.owner.show(page,0);assert.equal(f.job()?.id,page[0]);f.owner.close();await f.complete();
});
test('renderer failure rejects stale callbacks and releases matching lease once',async()=>{
  const f=fixture();f.owner.show(page,0);await f.complete();await f.complete();
  const uri=f.tiles()[0].uri!;
  f.owner.loadFailed(page[0],'wrong');assert.equal(f.held.size,2);
  f.owner.loadFailed(page[0],uri);f.owner.loadFailed(page[0],uri);
  assert.equal(f.tiles()[0].state,'failed');assert.equal(f.held.size,1);
  f.owner.close();assert.equal(f.held.size,0);
});
test('release failure stops window and never starts another request',async()=>{
  const f=fixture();f.owner.show(page,0);await f.complete('failed');await f.complete();
  f.owner.show(page,5);assert.equal(f.failure(),1);assert.equal(f.held.size,0);
  assert.equal(f.job(),null);assert.ok(f.tiles().every(t=>!t.uri));f.owner.close();
});
test('preview response cannot enter thumbnail window',async()=>{
  const f=fixture();f.owner.show(page,0);await f.complete('released','preview');
  assert.equal(f.held.size,0);assert.equal(f.job(),null);assert.ok(f.tiles().every(t=>!t.uri));
});
test('empty page clears held leases, no further loading',async()=>{
  const f=fixture();f.owner.show(page,0);await f.complete();await f.complete();
  f.owner.show([],0);assert.deepEqual(f.tiles(),[]);assert.equal(f.held.size,0);f.owner.close();
});

test('reentrant focus update from a snapshot cannot start before abandoned leases release',async()=>{
  let held=0,redirect=false,peak=0,starts:string[]=[];
  const owner=createGalleryThumbnailWindow({
    viewerImage:async(id,_signal,quality)=>{
      starts.push(id);assert.ok(held<2);held++;peak=Math.max(peak,held);
      return {uri:'file://synthetic/'+id,quality,release:()=>{held--;return 'released';}};
    },
  },{
    change:()=>{
      if(redirect){redirect=false;owner.show(page,9);}
    },
    cleanupFailed:()=>assert.fail('cleanup'),
  });
  owner.show(page,0);await settle();assert.equal(held,2);
  redirect=true;owner.show(page,4);await settle();
  assert.deepEqual(starts,[page[0],page[1],page[9],page[10]]);
  assert.equal(peak,2);owner.close();assert.equal(held,0);
});
