// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createViewerLifecycle} from '../src/ui/viewerLifecycle.ts';
import type {ViewerSourceImage,ViewerSource} from '../src/ui/viewerLifecycle.ts';
import type {ReleaseResult} from '../src/immich/fileImageLeases.ts';
const id='synthetic-photo';
function fixture(){
  let resolve!:(image:ViewerSourceImage)=>void,reject!:(error:Error)=>void;
  const pending=new Promise<ViewerSourceImage>((yes,no)=>{resolve=yes;reject=no;});
  let signal:AbortSignal|undefined,loads=0,unsubscribes=0,releases=0,closed=false;
  const events:string[]=[],listeners=new Set<()=>void>();
  const source:ViewerSource={
    viewerImage:(photo,s,quality)=>{assert.equal(photo,id);assert.equal(quality,'preview');signal=s;loads++;return pending;},
    subscribeInvalidation:listener=>{
      if(closed){listener();return ()=>{unsubscribes++;};}
      listeners.add(listener);return ()=>{unsubscribes++;listeners.delete(listener);};
    }
  };
  const make=(result:ReleaseResult='released'):ViewerSourceImage=>({uri:'synthetic-image',quality:'preview',
    release:()=>{releases++;events.push('release');return result;}});
  const owner=createViewerLifecycle(source,id,'preview',{
    change:s=>events.push(s.kind),ready:()=>events.push('onReady'),failed:()=>events.push('onFailed'),
    cleanupFailed:()=>events.push('cleanupFailed')
  });
  return {owner,source,events,resolve,reject,make,
    invalidate:()=>{closed=true;for(const listener of [...listeners])listener();},
    counts:()=>({loads,unsubscribes,releases,listeners:listeners.size,aborted:signal?.aborted})};
}
test('image becomes ready only on matching renderer load, releases once on dispose',async()=>{
  const f=fixture(),image=f.make();
  const ready=f.owner.start();
  f.resolve(image);await ready;
  assert.deepEqual(f.events,['loading','rendering']);
  f.owner.loaded({...image});assert.deepEqual(f.events,['loading','rendering']);
  f.owner.loaded(image);f.owner.loaded(image);
  assert.deepEqual(f.events,['loading','rendering','ready','onReady']);
  f.owner.dispose();f.owner.dispose();f.owner.loadFailed(image);f.owner.loaded(image);
  assert.deepEqual(f.events,['loading','rendering','ready','onReady','release']);
  assert.deepEqual(f.counts(),{loads:1,unsubscribes:1,releases:1,listeners:0,aborted:true});
});
test('late result after navigation is released, never published',async()=>{
  const f=fixture(),image=f.make();
  const ready=f.owner.start();
  f.owner.dispose();f.resolve(image);await ready;
  f.owner.loaded(image);
  assert.deepEqual(f.events,['loading','release']);
  assert.equal(f.counts().aborted,true);
  assert.equal(f.counts().releases,1);
});
test('late rejection after disposal does not affect the next viewer',async()=>{
  const f=fixture(),ready=f.owner.start();
  f.owner.dispose();f.reject(Error('private'));await ready;
  assert.deepEqual(f.events,['loading']);assert.equal(f.counts().releases,0);
});
test('renderer failure clears logical source, pauses slideshow and releases',async()=>{
  for(const loaded of [false,true]){
    const f=fixture(),image=f.make('deferred'),ready=f.owner.start();
    f.resolve(image);await ready;
    if(loaded)f.owner.loaded(image);
    f.owner.loadFailed({...image});
    assert.ok(!f.events.includes('failed'));
    f.owner.loadFailed(image);f.owner.loadFailed(image);f.owner.loaded(image);
    f.owner.dispose();
    assert.deepEqual(f.events.slice(-3),['failed','onFailed','release']);
    assert.equal(f.counts().releases,1);
    assert.equal(f.counts().aborted,true);
  }
});
test('session invalidation clears ready or loading viewer, including late result',async()=>{
  for(const delivered of [false,true]){
    const f=fixture(),image=f.make('inactive'),ready=f.owner.start();
    if(delivered){f.resolve(image);await ready;f.owner.loaded(image);}
    f.invalidate();
    if(!delivered){f.resolve(image);await ready;}
    f.owner.loaded(image);f.owner.dispose();f.invalidate();
    assert.deepEqual(f.events.slice(-3),['failed','onFailed','release']);
    assert.equal(f.counts().releases,1);assert.equal(f.counts().listeners,0);
  }
});
test('already closed session never starts an image request',async()=>{
  const f=fixture();f.invalidate();await f.owner.start();
  assert.deepEqual(f.events,['loading','failed','onFailed']);
  assert.deepEqual(f.counts(),{loads:0,unsubscribes:1,releases:0,listeners:0,aborted:undefined});
});
test('request failure signals unavailable but no resource was acquired',async()=>{
  const f=fixture(),ready=f.owner.start();
  f.reject(Error('private'));await ready;
  assert.deepEqual(f.events,['loading','failed','onFailed']);
  assert.equal(f.counts().releases,0);assert.equal(f.counts().listeners,0);
});
test('cleanup failure or throw is reported without retry',async()=>{
  for(const throws of [false,true]){
    const f=fixture(),image=f.make('failed'),ready=f.owner.start();
    if(throws)image.release=()=>{throw Error('private');};
    f.resolve(image);await ready;
    f.owner.dispose();f.owner.dispose();
    assert.equal(f.events.filter(x=>x==='cleanupFailed').length,1);
    assert.equal(f.events.filter(x=>x==='onFailed').length,0);
  }
});
test('ordinary demo image needs no release or invalidation subscription',async()=>{
  const events:string[]=[];
  const image={uri:'data:image/png;base64,AAAA',quality:'thumbnail'} as const;
  const owner=createViewerLifecycle({viewerImage:async(_id,_signal,quality)=>{
    assert.equal(quality,'thumbnail');return image;
  }},id,'thumbnail',{
    change:s=>events.push(s.kind),ready:()=>events.push('ready callback'),
    failed:()=>events.push('failed callback'),cleanupFailed:()=>events.push('cleanup failed'),
  });
  await owner.start();await owner.start();
  owner.loaded(image);owner.dispose();
  assert.deepEqual(events,['loading','rendering','ready','ready callback']);
});
test('disposed viewer never starts a request',async()=>{
  const f=fixture();f.owner.dispose();await f.owner.start();assert.deepEqual(f.events,[]);
  assert.equal(f.counts().loads,0);
});
