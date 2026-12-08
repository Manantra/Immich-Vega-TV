// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createScopedFileSession,createProductionScopedFileSession} from '../src/immich/managedFileSession.ts';
import type {ScopedFileModule,ImageScope} from '../src/immich/managedFileSession.ts';
import type {PollClock} from '../src/immich/managedSession.ts';
import {GALLERY_FILE_BYTES as cap,GALLERY_PAGE_BYTES as budget} from '../src/immich/fileImageLeases.ts';
import {createGalleryThumbnailPage,createGalleryThumbnailWindow} from '../src/ui/galleryThumbnailWindow.ts';
import type {ThumbnailTile} from '../src/ui/galleryThumbnailWindow.ts';

const server='https://example.test',key='dummy';
const page=Array.from({length:12},(_,i)=>'12345678-1234-4234-8234-'+String(i+2).padStart(12,'0'));
const version='done:{"error":"none","status":200,"mime":"application/json","body":"eyJtYWpvciI6Mn0="}';
const terminalError=(error:string)=>'done:'+JSON.stringify({error});
const tickMicrotasks=async()=>{for(let i=0;i<60;i++)await Promise.resolve();};
function fixture(initial:ImageScope='gallery',sessionKey=key,production=false){
  let scope=initial,active='',raw='pending',limit=0,last=0,now=0,nextTimer=0,closed=false;
  let directory=0;
  const timers=new Map<number,()=>void>(),files=new Map<string,number>(),calls:string[]=[],starts:{id:string;path:string;limit:number}[]=[];
  const clock:PollClock={now:()=>now,schedule:(cb,ms)=>{
    const n=++nextTimer;timers.set(n,cb);assert.equal(ms,50);return ()=>{timers.delete(n);};
  }};
  const tick=(ms=50)=>{now+=ms;const callbacks=[...timers.values()];timers.clear();for(const f of callbacks)f();};
  const module:ScopedFileModule={
    openSession:(...args)=>{assert.deepEqual(args,['https://example.test','/api',sessionKey,initial]);return 'token';},
    startRequest:(token,id,path,method,body,maxBytes)=>{
      assert.equal(token,'token');assert.ok(!closed&&!active);assert.equal(method,'GET');assert.equal(body,'');
      const n=Number(id.slice(7));assert.ok(n>last);last=n;
      if(path.includes('/thumbnail')){
        assert.ok(files.size<(scope==='gallery'?12:2));
        if(scope==='gallery'){
          assert.ok(path.endsWith('size=thumbnail'));
          const used=[...files.values()].reduce((a,b)=>a+b,0);
          assert.equal(maxBytes,Math.min(cap,budget-used));
        }
      }
      active=id;limit=maxBytes;raw='pending';starts.push({id,path,limit});calls.push('start '+id);return 'none';
    },
    takeRequest:(token,id)=>{
      assert.equal(token,'token');assert.equal(active,id);
      if(raw!=='pending'){
        if(raw.startsWith('file:'))files.set(id,JSON.parse(raw.slice(5)).byteLength);
        active='';calls.push('terminal '+id);
      }
      return raw;
    },
    releaseImage:(token,id)=>{
      assert.equal(token,'token');assert.equal(active,'');calls.push('release '+id);return files.delete(id);
    },
    cancel:(token,id)=>{assert.equal(token,'token');assert.equal(active,id);calls.push('cancel '+id);return true;},
    switchScope:(token,next)=>{
      assert.equal(token,'token');assert.ok(!closed&&!active);assert.notEqual(scope,next);
      calls.push('switch '+next);files.clear();scope=next;directory++;return true;
    },
    closeSession:token=>{assert.equal(token,'token');calls.push('close');closed=true;active='';files.clear();return true;},
  };
  const path=()=>{
    const dir='Ab12'+String(directory).padStart(2,'0');
    return (production?'/tmp/immich-image-store-v1/':'/tmp/immich-scoped-probe-v1/')+(scope==='gallery'?'gallery/gallery-page-'+dir+'/thumb-'+active.slice(7):'viewer/immich-probe-'+dir+'/'+active)+'.png';
  };
  const file=(bytes=187833,overrides:object={})=>{
    assert.ok(active);assert.ok(bytes<=limit);
    raw='file:'+JSON.stringify({status:200,mime:'image/png',byteLength:bytes,path:path(),sha256:'a'.repeat(64),...overrides});tick();
  };
  return {module,clock,files,starts,calls,timers,tick,file,complete:(terminal:string)=>{raw=terminal;tick();},
    session:()=>production?createProductionScopedFileSession(server,sessionKey,module,clock):createScopedFileSession(server,sessionKey,module,initial,clock)};
}
test('full page holds twelve thumbnails; thirteenth is local; metadata allowed; old generation cannot request after switch',async()=>{
  const f=fixture(),s=f.session(),g=s.source();
  const leases=[];
  for(const id of page){const p=g.viewerImage(id,undefined,'thumbnail');f.file();leases.push(await p);}
  assert.equal(f.files.size,12);assert.ok(leases.every(l=>l.quality==='thumbnail'));
  await assert.rejects(g.viewerImage(page[0],undefined,'thumbnail'),{message:'network'});
  await assert.rejects(g.viewerImage(page[0]),{message:'config'});
  assert.equal(f.starts.length,12);
  const v=s.client.version();f.complete(version);assert.equal(await v,2);
  let invalidated=0;g.subscribeInvalidation(()=>{invalidated++;f.calls.push('invalidate');});
  assert.equal(await s.switchScope('viewer'),true);assert.equal(invalidated,1);
  assert.deepEqual(f.calls.slice(-2),['invalidate','switch viewer']);assert.equal(f.files.size,0);
  assert.ok(leases.every(l=>l.release()==='inactive'));
  await assert.rejects(g.viewerImage(page[0],undefined,'thumbnail'),{message:'network'});
  g.subscribeInvalidation(()=>invalidated++)();assert.equal(invalidated,2);
  const view=s.source(),a=view.viewerImage(page[0]);f.file(1000000);const first=await a;
  const b=view.viewerImage(page[1]);f.file(1000000);const second=await b;
  assert.equal(first.quality,'preview');assert.equal(f.starts.at(-1)?.limit,6*1024*1024);
  await assert.rejects(view.viewerImage(page[2]),{message:'network'});
  assert.equal(await s.switchScope('gallery'),true);assert.equal(first.release(),'inactive');assert.equal(second.release(),'inactive');
  const next=s.source().viewerImage(page[0],undefined,'thumbnail');f.file();const fresh=await next;
  assert.equal(fresh.release(),'released');assert.equal(s.close(),true);
});
test('aggregate capacity reduces next reservation before native start and prevents excess',async()=>{
  const f=fixture(),s=f.session(),g=s.source(),leases=[];
  for(let i=0;i<8;i++){const p=g.viewerImage(page[i],undefined,'thumbnail');f.file(i===7?cap-1:cap);leases.push(await p);}
  const p=g.viewerImage(page[8],undefined,'thumbnail');assert.equal(f.starts.at(-1)?.limit,1);
  f.file(1);leases.push(await p);
  await assert.rejects(g.viewerImage(page[9],undefined,'thumbnail'),{message:'network'});
  assert.equal(f.starts.length,9);assert.equal(leases[0].release(),'released');
  const next=g.viewerImage(page[9],undefined,'thumbnail');assert.equal(f.starts.at(-1)?.limit,cap);
  f.file(cap);await next;s.close();
});
test('scope transition aborts active and queued image work and waits for terminal before switching',async()=>{
  const f=fixture(),s=f.session(),g=s.source();
  const first=g.viewerImage(page[0],undefined,'thumbnail');f.file();const lease=await first;
  const active=assert.rejects(g.viewerImage(page[1],undefined,'thumbnail'),{message:'network'});
  const queued=assert.rejects(g.viewerImage(page[2],undefined,'thumbnail'),{message:'network'});
  g.subscribeInvalidation(()=>{assert.equal(lease.release(),'deferred');f.calls.push('invalidate');});
  const switching=s.switchScope('viewer');
  assert.equal(await s.switchScope('gallery'),false);
  assert.throws(()=>s.source(),{message:'network'});
  await assert.rejects(s.client.version(),{message:'network'});
  assert.equal(f.starts.length,2);assert.ok(!f.calls.includes('switch viewer'));
  f.file();await Promise.all([active,queued]);assert.equal(await switching,true);
  assert.deepEqual(f.calls.slice(-6),['cancel immich-2','invalidate','terminal immich-2','release immich-1','release immich-2','switch viewer']);
  assert.equal(f.files.size,0);s.close();
});
test('late native terminal delivered just before switch cannot escape old generation',async()=>{
  const f=fixture(),s=f.session(),g=s.source();
  const old=assert.rejects(g.viewerImage(page[0],undefined,'thumbnail'),{message:'network'});
  f.file();const switched=s.switchScope('viewer');await old;assert.equal(await switched,true);
  assert.equal(f.files.size,0);
  const p=s.source().viewerImage(page[0]);f.file();const fresh=await p;
  assert.equal(fresh.quality,'preview');assert.equal(fresh.release(),'released');s.close();
});
test('metadata worker drains before scope switch, next scope begins only after terminal',async()=>{
  const f=fixture(),s=f.session(),g=s.source();
  const p=g.viewerImage(page[0],undefined,'thumbnail');f.file();const lease=await p;
  const meta=s.client.version();
  g.subscribeInvalidation(()=>{assert.equal(lease.release(),'deferred');});
  const switched=s.switchScope('viewer');assert.ok(!f.calls.includes('switch viewer'));
  f.complete(version);assert.equal(await meta,2);assert.equal(await switched,true);
  assert.deepEqual(f.calls.slice(-3),['terminal immich-2','release immich-1','switch viewer']);s.close();
});
test('failed native transition or close during pending switch never creates a new source',async()=>{
  for(const mode of ['false','throw','close']){
    const f=fixture(),s=f.session(),g=s.source();
    let notices=0;g.subscribeInvalidation(()=>notices++);
    if(mode==='close'){
      const request=assert.rejects(g.viewerImage(page[0],undefined,'thumbnail'),{message:'network'});
      const switched=s.switchScope('viewer');s.close();await request;assert.equal(await switched,false);
    }else{
      f.module.switchScope=()=>{if(mode==='throw')throw Error('private');return false;};
      assert.equal(await s.switchScope('viewer'),false);
    }
    assert.throws(()=>s.source(),{message:'network'});assert.equal(notices,1);assert.equal(f.timers.size,0);
    assert.deepEqual(f.calls.slice(-1),['close']);
  }
});
test('malformed or over-budget native file metadata closes scoped owner',async()=>{
  for(const overrides of [
    {path:'/tmp/immich-probe-store-v1/immich-probe-Ab12Cd/immich-1.png'},
    {path:'/tmp/immich-scoped-probe-v1/gallery/gallery-page-Ab12Cd/thumb-2.png'},
    {byteLength:cap+1},
  ]){
    const f=fixture(),s=f.session(),g=s.source();
    let notices=0;g.subscribeInvalidation(()=>notices++);
    const p=assert.rejects(g.viewerImage(page[0],undefined,'thumbnail'),{message:'network'});
    f.file(3,overrides);await p;assert.equal(notices,1);assert.throws(()=>s.source(),{message:'network'});
  }
});
test('full page controller uses scoped source and keeps all twelve leases across focus changes',async()=>{
  const f=fixture(),s=f.session();
  let tiles:readonly ThumbnailTile[]=[];
  const gallery=createGalleryThumbnailPage(s.source(),{change:next=>{tiles=next;},cleanupFailed:()=>assert.fail('cleanup')});
  gallery.show(page,3);
  assert.equal(f.starts[0].path,'/assets/'+page[3]+'/thumbnail?size=thumbnail');
  for(let i=0;i<12;i++){f.file();await tickMicrotasks();}
  assert.equal(tiles.filter(t=>t.uri).length,12);assert.equal(f.files.size,12);
  gallery.show(page,8);assert.equal(f.starts.length,12);
  assert.equal(await s.switchScope('viewer'),true);
  assert.ok(tiles.every(t=>!t.uri));assert.equal(f.files.size,0);
  assert.equal(f.calls.filter(c=>c.startsWith('release ')).length,12);
  gallery.close();s.close();
});
test('full page preserves cards on compressed budget exhaustion, no retry while page unchanged',async()=>{
  const f=fixture(),s=f.session();let tiles:readonly ThumbnailTile[]=[];
  const gallery=createGalleryThumbnailPage(s.source(),{change:next=>{tiles=next;},cleanupFailed:()=>assert.fail('cleanup')});
  gallery.show(page,0);
  for(let i=0;i<8;i++){f.file(cap);await tickMicrotasks();}
  assert.equal(tiles.length,12);assert.equal(tiles.filter(t=>t.uri).length,8);
  assert.equal(tiles.filter(t=>t.state==='failed').length,4);assert.equal(f.starts.length,8);
  gallery.show(page,11);await tickMicrotasks();assert.equal(f.starts.length,8);
  gallery.close();assert.equal(f.files.size,0);s.close();
});
test('native transfer limit error leaves a failed tile without upgrading, later requests still work',async()=>{
  const f=fixture(),s=f.session(),g=s.source();
  const a=assert.rejects(g.viewerImage(page[0],undefined,'thumbnail'),{message:'response'});
  f.complete(terminalError('limit'));await a;
  assert.equal(f.starts.length,1);
  const b=g.viewerImage(page[1],undefined,'thumbnail');f.file();(await b).release();s.close();
});

test('page replacement drains obsolete request and releases old files before new page loads',async()=>{
  const f=fixture(),s=f.session();
  let tiles:readonly ThumbnailTile[]=[];
  const gallery=createGalleryThumbnailPage(s.source(),{change:next=>{tiles=next;},cleanupFailed:()=>assert.fail('cleanup')});
  gallery.show(page,0);f.file();await tickMicrotasks();
  gallery.show(page.slice(6),0);
  assert.ok(tiles.every(t=>!t.uri));assert.equal(f.starts.length,2);
  assert.equal(f.calls.at(-1),'cancel immich-2');
  f.file();await tickMicrotasks();
  assert.deepEqual(f.calls.slice(-4),['terminal immich-2','release immich-1','release immich-2','start immich-3']);
  for(let i=0;i<6;i++){f.file();await tickMicrotasks();}
  assert.deepEqual(tiles.map(t=>t.id),page.slice(6));
  assert.equal(f.files.size,6);gallery.close();assert.equal(f.files.size,0);s.close();
});
test('failed release invalidates the entire scoped source before another request can start',async()=>{
  const f=fixture(),s=f.session(),g=s.source();
  const p=g.viewerImage(page[0],undefined,'thumbnail');f.file();const lease=await p;
  let notices=0;g.subscribeInvalidation(()=>notices++);
  f.module.releaseImage=()=>false;
  assert.equal(lease.release(),'failed');assert.equal(notices,1);
  assert.equal(await s.switchScope('viewer'),false);
  assert.throws(()=>s.source(),{message:'network'});
  assert.equal(f.starts.length,1);
});

test('navigation scopes drive actual managed page and viewer lifecycles in one session',async()=>{
  const {createScopedNavigation}=await import('../src/ui/scopedNavigation.ts');
  const {createViewerLifecycle}=await import('../src/ui/viewerLifecycle.ts');
  const f=fixture(),s=f.session(),nav=createScopedNavigation(s,page,5,()=>{});
  const initial=nav.snapshot();assert.equal(initial.kind,'gallery');
  if(initial.kind!=='gallery')assert.fail('gallery');
  let tiles:readonly ThumbnailTile[]=[];
  const gallery=createGalleryThumbnailPage(initial.source,{change:next=>{tiles=next;},cleanupFailed:()=>assert.fail('cleanup')});
  gallery.show(page,0);
  for(let i=0;i<12;i++){f.file();await tickMicrotasks();}
  assert.equal(tiles.filter(t=>t.uri).length,12);
  assert.ok(await nav.open(1));assert.ok(tiles.every(t=>!t.uri));assert.equal(f.files.size,0);
  const state=nav.snapshot();if(state.kind!=='viewer')assert.fail('viewer');
  let displayed:import('../src/ui/viewerLifecycle.ts').ViewerSourceImage|undefined;
  const viewer=createViewerLifecycle(state.source,page[state.index],'thumbnail',{
    change:state=>{displayed='image' in state?state.image:undefined;},
    ready:()=>nav.ready(state.revision),failed:()=>nav.failed(state.revision),
    cleanupFailed:()=>assert.fail('cleanup'),
  });
  const start=viewer.start();f.file();await start;viewer.loaded(displayed!);
  assert.equal((nav.snapshot() as typeof state).ready,true);
  assert.ok(await nav.back());assert.equal(displayed,undefined);assert.equal(f.files.size,0);
  const restored=nav.snapshot();if(restored.kind!=='gallery')assert.fail('gallery');
  assert.equal(restored.focus,1);assert.notEqual(restored.source,initial.source);
  assert.deepEqual(f.calls.filter(c=>c.startsWith('switch ')),['switch viewer','switch gallery']);
  assert.equal(f.calls.filter(c=>c.startsWith('release ')).length,13);
  assert.ok(nav.close());viewer.dispose();gallery.close();
});
test('native release failure closes navigation through actual source invalidation',async()=>{
  const {createScopedNavigation}=await import('../src/ui/scopedNavigation.ts');
  const f=fixture(),s=f.session(),nav=createScopedNavigation(s,page,5,()=>{});
  const state=nav.snapshot();if(state.kind!=='gallery')assert.fail('gallery');
  const pending=state.source.viewerImage(page[0],new AbortController().signal,'thumbnail');
  f.file();const lease=await pending;
  f.module.releaseImage=()=>false;
  assert.equal(lease.release!(),'failed');
  assert.equal(nav.snapshot().kind,'failed');
  assert.equal(await nav.open(1),false);assert.equal(f.timers.size,0);
});
test('six-round focus control keeps only two gallery files, exact requests and individual releases',async()=>{
  const f=fixture(),s=f.session(),paths:string[]=[],uris=new Set<string>();
  const check=(id:string,q:'thumbnail'|'preview')=>{
    assert.equal(f.starts.at(-1)?.path,'/assets/'+id+'/thumbnail?size='+q);
    paths.push(f.starts.at(-1)!.path);
  };
  const meta=async()=>{const v=s.client.version();f.complete(version);assert.equal(await v,2);};
  const gallery=async()=>{
    let tiles:readonly ThumbnailTile[]=[];
    const g=createGalleryThumbnailWindow(s.source(),{
      change:next=>{tiles=next;assert.ok(tiles.filter(t=>t.uri).length<=2);},
      cleanupFailed:()=>assert.fail('cleanup'),
    });
    for(const focus of [0,11]){
      g.show(page,focus);
      const targets=focus===0?[0,1]:[11,10];
      for(const i of targets){
        check(page[i],'thumbnail');f.file();await tickMicrotasks();
        assert.ok(f.files.size<=2);
        const uri=tiles.find(t=>t.id===page[i])?.uri;
        assert.ok(uri&&!uris.has(uri));uris.add(uri);
      }
      assert.equal(f.files.size,2);
      assert.equal(tiles.filter(t=>t.uri).length,2);
      assert.equal(tiles.length,12);
    }
    return ()=>{g.close();assert.equal(f.files.size,0);};
  };
  await meta();
  let endGallery=await gallery();
  await meta();
  for(let round=0;round<6;round++){
    endGallery();
    assert.ok(await s.switchScope('viewer'));
    const view=s.source();
    for(const i of [0,1]){
      const next=view.viewerImage(page[i],undefined,'preview');
      check(page[i],'preview');f.file(1000000);const lease=await next;
      assert.ok(!uris.has(lease.uri));uris.add(lease.uri);
      assert.equal(lease.release(),'released');
    }
    assert.ok(await s.switchScope('gallery'));
    endGallery=await gallery();
  }
  endGallery();assert.ok(s.close());
  assert.equal(uris.size,40);assert.equal(paths.length,40);
  assert.equal(f.starts.length,42);
  assert.equal(f.calls.filter(c=>c.startsWith('release ')).length,40);
  assert.equal(f.calls.filter(c=>c.startsWith('switch ')).length,12);
  assert.equal(f.calls.filter(c=>c==='close').length,1);
});
test('full gallery with explicit low-quality viewer keeps the same scope and request count',async()=>{
  const f=fixture(),s=f.session(),paths=new Set<string>();
  const check=(id:string,limit:number)=>{
    const start=f.starts.at(-1)!;
    assert.equal(start.path,'/assets/'+id+'/thumbnail?size=thumbnail');
    assert.equal(start.limit,limit);
  };
  const retain=(uri:string)=>{assert.ok(!paths.has(uri));paths.add(uri);};
  const meta=async()=>{const v=s.client.version();f.complete(version);assert.equal(await v,2);};
  const gallery=async()=>{
    let tiles:readonly ThumbnailTile[]=[];
    const g=createGalleryThumbnailPage(s.source(),{
      change:next=>{tiles=next;},cleanupFailed:()=>assert.fail('cleanup'),
    });
    g.show(page,0);
    for(const id of page){
      check(id,cap);f.file();await tickMicrotasks();
      const uri=tiles.find(t=>t.id===id)?.uri;assert.ok(uri);retain(uri);
    }
    assert.equal(f.files.size,12);assert.equal(tiles.filter(t=>t.uri).length,12);
    const before=f.starts.length;g.show(page,11);assert.equal(f.starts.length,before);
    return ()=>{g.close();assert.equal(f.files.size,0);};
  };
  await meta();let end=await gallery();await meta();
  for(let round=0;round<6;round++){
    end();assert.ok(await s.switchScope('viewer'));
    const view=s.source();
    for(const id of page.slice(0,2)){
      const p=view.viewerImage(id,undefined,'thumbnail');
      check(id,2*1024*1024);f.file();const lease=await p;
      assert.equal(lease.quality,'thumbnail');retain(lease.uri);
      assert.equal(lease.release(),'released');
    }
    assert.ok(await s.switchScope('gallery'));end=await gallery();
  }
  end();assert.ok(s.close());assert.equal(paths.size,96);
  assert.equal(f.starts.length,98);
  assert.equal(f.calls.filter(c=>c.startsWith('release ')).length,96);
  assert.equal(f.calls.filter(c=>c.startsWith('switch ')).length,12);
  assert.equal(f.calls.filter(c=>c==='close').length,1);
});

test('closed account image capabilities cannot affect a replacement session with reused request IDs',async()=>{
  const a=fixture('gallery','synthetic-account-a'),first=a.session(),old=first.source();
  const pendingLease=old.viewerImage(page[0],undefined,'thumbnail');a.file();const oldLease=await pendingLease;
  const pending=assert.rejects(old.viewerImage(page[1],undefined,'thumbnail'),{message:'network'});
  const queued=assert.rejects(old.viewerImage(page[2],undefined,'thumbnail'),{message:'network'});
  let invalidations=0;old.subscribeInvalidation(()=>invalidations++);
  assert.equal(first.close(),true);await Promise.all([pending,queued]);
  assert.equal(invalidations,1);assert.equal(a.files.size,0);assert.equal(a.timers.size,0);
  const b=fixture('gallery','synthetic-account-b'),second=b.session(),fresh=second.source();
  const next=fresh.viewerImage(page[0],undefined,'thumbnail');b.file();const newLease=await next;
  // Deliberately reuse synthetic token, request ID and path across independent mocks.
  // This checks JS capability ownership, not actual native path/token uniqueness.
  assert.equal(oldLease.uri,newLease.uri);assert.equal(a.starts[0].id,b.starts[0].id);
  const before=[...b.calls],oldBefore=[...a.calls];
  assert.equal(oldLease.release(),'inactive');assert.equal(first.close(),true);
  await assert.rejects(old.viewerImage(page[0],undefined,'thumbnail'),{message:'network'});
  await assert.rejects(first.client.version(),{message:'network'});
  assert.throws(()=>first.source(),{message:'network'});
  assert.equal(await first.switchScope('viewer'),false);
  old.subscribeInvalidation(()=>invalidations++)();assert.equal(invalidations,2);
  assert.deepEqual(b.calls,before);assert.deepEqual(a.calls,oldBefore);assert.equal(b.files.size,1);
  assert.equal(newLease.release(),'released');assert.equal(second.close(),true);assert.equal(b.files.size,0);
});

test('scoped navigation close invalidates a ready viewer, pending requests and stale slideshow callbacks',async()=>{
  const {createScopedNavigation}=await import('../src/ui/scopedNavigation.ts');
  const {createViewerLifecycle}=await import('../src/ui/viewerLifecycle.ts');
  const f=fixture(),s=f.session();
  const scheduled:(()=>void)[]=[];
  let timerCancels=0;
  const nav=createScopedNavigation(s,page,5,()=>{},{
    schedule:(callback,ms)=>{assert.equal(ms,5000);scheduled.push(callback);return ()=>{timerCancels++;};},
  });
  assert.equal(await nav.open(0,true),true);
  const state=nav.snapshot();if(state.kind!=='viewer')assert.fail('viewer');
  let displayed:import('../src/ui/viewerLifecycle.ts').ViewerSourceImage|undefined;
  let readyCalls=0,failedCalls=0,cleanupFailures=0;
  const owner=createViewerLifecycle(state.source,page[0],'preview',{
    change:next=>{displayed='image' in next?next.image:undefined;},
    ready:()=>{readyCalls++;nav.ready(state.revision);},
    failed:()=>{failedCalls++;nav.failed(state.revision);},
    cleanupFailed:()=>{cleanupFailures++;},
  });
  const start=owner.start();f.file(1000000);await start;
  const old=displayed!;assert.ok(old);owner.loaded(old);
  assert.equal(readyCalls,1);assert.equal(scheduled.length,1);
  assert.equal(f.files.size,1);
  const active=assert.rejects(state.source.viewerImage(page[1]),{message:'network'});
  const queued=assert.rejects(state.source.viewerImage(page[2]),{message:'network'});
  assert.equal(f.starts.length,2);
  assert.equal(nav.close(),true);
  await Promise.all([active,queued]);
  assert.equal(nav.snapshot().kind,'closed');
  assert.equal(displayed,undefined);assert.equal(f.files.size,0);
  assert.equal(f.timers.size,0);assert.equal(timerCancels,1);
  assert.equal(failedCalls,1);assert.equal(cleanupFailures,0);
  const calls=[...f.calls];
  scheduled[0]();owner.loaded(old);owner.loadFailed(old);owner.dispose();
  nav.ready(state.revision);nav.failed(state.revision);
  assert.equal(nav.move(1),false);assert.equal(nav.toggle(),false);
  assert.equal(await nav.back(),false);assert.equal(await nav.open(0),false);
  assert.equal(old.release!(),'inactive');
  await assert.rejects(state.source.viewerImage(page[0]),{message:'network'});
  assert.equal(nav.close(),true);
  assert.equal(nav.snapshot().kind,'closed');assert.equal(readyCalls,1);assert.equal(failedCalls,1);
  assert.deepEqual(f.calls,calls);
});
test('failed native close hides logical viewer and prevents reuse without claiming file cleanup',async()=>{
  const {createScopedNavigation}=await import('../src/ui/scopedNavigation.ts');
  const {createViewerLifecycle}=await import('../src/ui/viewerLifecycle.ts');
  const f=fixture(),s=f.session(),nav=createScopedNavigation(s,page,5,()=>{});
  assert.equal(await nav.open(0),true);
  const state=nav.snapshot();if(state.kind!=='viewer')assert.fail('viewer');
  let displayed:import('../src/ui/viewerLifecycle.ts').ViewerSourceImage|undefined;
  const owner=createViewerLifecycle(state.source,page[0],'preview',{
    change:next=>{displayed='image' in next?next.image:undefined;},
    ready:()=>nav.ready(state.revision),failed:()=>nav.failed(state.revision),
    cleanupFailed:()=>{},
  });
  const start=owner.start();f.file(1000000);await start;
  const old=displayed!;owner.loaded(old);
  // Retain a modeled active worker so the current lease release is deferred.
  const pending=assert.rejects(state.source.viewerImage(page[1]),{message:'network'});
  f.module.closeSession=()=>{f.calls.push('close failed');return false;};
  assert.equal(nav.close(),false);
  await pending;
  assert.equal(nav.snapshot().kind,'failed');assert.equal(displayed,undefined);
  assert.equal(f.files.size,1); // Intentionally retained: cleanup was not confirmed.
  assert.equal(f.timers.size,0);assert.equal(old.release!(),'inactive');
  assert.throws(()=>s.source(),{message:'network'});
  await assert.rejects(state.source.viewerImage(page[0]),{message:'network'});
  assert.equal(await s.switchScope('gallery'),false);
  assert.equal(nav.close(),false);
  owner.loaded(old);owner.dispose();
  assert.equal(nav.snapshot().kind,'failed');
  assert.equal(f.calls.filter(c=>c==='close failed').length,1);
});

test('same gallery scope renewal retires all prior page capabilities before admitting a fresh page',async()=>{
  const f=fixture(),s=f.session(),old=s.source();
  const first=old.viewerImage(page[0],undefined,'thumbnail');f.file();const lease=await first;
  const active=assert.rejects(old.viewerImage(page[1],undefined,'thumbnail'),{message:'network'});
  const queued=assert.rejects(old.viewerImage(page[2],undefined,'thumbnail'),{message:'network'});
  let notices=0;old.subscribeInvalidation(()=>{notices++;f.calls.push('invalidate');});
  const renewal=s.refreshScope();
  assert.throws(()=>s.source(),{message:'network'});
  assert.equal(await s.refreshScope(),false);
  await assert.rejects(s.client.version(),{message:'network'});
  assert.equal(f.calls.filter(c=>c.startsWith('switch ')).length,0);
  f.file();await Promise.all([active,queued]);assert.equal(await renewal,true);
  assert.equal(notices,1);assert.equal(f.files.size,0);
  assert.deepEqual(f.calls.filter(c=>c.startsWith('switch ')),['switch viewer','switch gallery']);
  assert.equal(lease.release(),'inactive');
  await assert.rejects(old.viewerImage(page[0],undefined,'thumbnail'),{message:'network'});
  const fresh=s.source();const pending=fresh.viewerImage(page[0],undefined,'thumbnail');f.file();
  const next=await pending;assert.notEqual(next.uri,lease.uri);
  assert.equal(next.release(),'released');assert.equal(s.close(),true);
});
test('failed intermediate or final renewal closes session with no source in either scope',async()=>{
  for(const failureAt of [1,2]){
    const f=fixture(),s=f.session(),old=s.source();
    const pending=old.viewerImage(page[0],undefined,'thumbnail');f.file();const lease=await pending;
    const change=f.module.switchScope;let changes=0,notices=0;
    f.module.switchScope=(...args)=>++changes===failureAt?false:change(...args);
    old.subscribeInvalidation(()=>notices++);
    assert.equal(await s.refreshScope(),false);
    assert.equal(notices,1);assert.equal(changes,failureAt);
    assert.throws(()=>s.source(),{message:'network'});
    assert.equal(lease.release(),'inactive');
    assert.equal(f.files.size,0);assert.equal(f.calls.filter(c=>c==='close').length,1);
  }
});
test('same-scope viewer renewal keeps metadata identity and invalidates only old image generation',async()=>{
  const f=fixture('viewer'),s=f.session(),old=s.source();
  const first=old.viewerImage(page[0]);f.file();const lease=await first;
  const versionPending=s.client.version();
  const renewal=s.refreshScope();f.complete(version);
  assert.equal(await versionPending,2);assert.equal(await renewal,true);
  assert.deepEqual(f.calls.filter(c=>c.startsWith('switch ')),['switch gallery','switch viewer']);
  assert.equal(lease.release(),'inactive');
  const next=s.source().viewerImage(page[0]);f.file();const fresh=await next;
  assert.notEqual(fresh.uri,lease.uri);assert.equal(fresh.quality,'preview');
  const again=s.client.version();f.complete(version);assert.equal(await again,2);assert.equal(s.close(),true);
});

test('screen owner retires cover and gallery generations, then viewer, without changing metadata client',async()=>{
  const {createScreenImageOwner}=await import('../src/immich/screenImageOwner.ts');
  const f=fixture(),s=f.session(),owner=createScreenImageOwner(s,()=>assert.fail('failure'));
  const cover=await owner.select('gallery');if(cover.kind!=='ready')assert.fail('cover');
  const req=cover.source.viewerImage(page[0],new AbortController().signal,'thumbnail');f.file();
  const old=await req;
  const gallery=await owner.select('gallery');if(gallery.kind!=='ready')assert.fail('gallery');
  assert.equal(f.files.size,0);assert.equal(old.release!(),'inactive');
  await assert.rejects(cover.source.viewerImage(page[0],new AbortController().signal,'thumbnail'),{message:'network'});
  const next=gallery.source.viewerImage(page[0],new AbortController().signal,'thumbnail');f.file();
  const newImage=await next;assert.notEqual(newImage.uri,old.uri);
  const viewer=await owner.select('viewer');if(viewer.kind!=='ready')assert.fail('viewer');
  assert.equal(newImage.release!(),'inactive');
  const view=viewer.source.viewerImage(page[0],new AbortController().signal,'preview');f.file();const image=await view;
  assert.equal((await owner.select(null)).kind,'empty');assert.equal(image.release!(),'inactive');
  const versionPending=s.client.version();f.complete(version);assert.equal(await versionPending,2);
  assert.equal(owner.close(),true);
});
test('screen owner coalesces rapid transitions, never publishes an intermediate stale source',async()=>{
  const {createScreenImageOwner}=await import('../src/immich/screenImageOwner.ts');
  const f=fixture(),s=f.session(),owner=createScreenImageOwner(s,()=>assert.fail('failure'));
  const first=await owner.select('gallery');if(first.kind!=='ready')assert.fail('gallery');
  const pending=assert.rejects(first.source.viewerImage(page[0],new AbortController().signal,'thumbnail'),{message:'network'});
  const toViewer=owner.select('viewer'),settings=owner.select(null),latest=owner.select('gallery');
  assert.equal((await settings).kind,'superseded');
  f.file();await pending;
  assert.equal((await toViewer).kind,'superseded');
  const current=await latest;assert.equal(current.kind,'ready');
  assert.equal(f.files.size,0);assert.equal(f.starts.length,1);assert.equal(owner.close(),true);
});
test('screen owner closes on unexpected source invalidation and never admits another region',async()=>{
  const {createScreenImageOwner}=await import('../src/immich/screenImageOwner.ts');
  const f=fixture(),s=f.session();let failures=0;
  const owner=createScreenImageOwner(s,()=>failures++);
  const first=await owner.select('gallery');if(first.kind!=='ready')assert.fail('gallery');
  const p=first.source.viewerImage(page[0],new AbortController().signal,'thumbnail');f.file();const image=await p;
  f.module.releaseImage=()=>false;
  assert.equal(image.release!(),'failed');assert.equal(failures,1);
  assert.equal((await owner.select('viewer')).kind,'closed');
  assert.equal(owner.close(),true);assert.equal(f.calls.filter(c=>c==='close').length,1);
});
test('screen owner shutdown during worker handoff never admits queued selection',async()=>{
  const {createScreenImageOwner}=await import('../src/immich/screenImageOwner.ts');
  const f=fixture(),s=f.session();let failures=0;
  const owner=createScreenImageOwner(s,()=>failures++);
  const first=await owner.select('gallery');if(first.kind!=='ready')assert.fail('gallery');
  const p=assert.rejects(first.source.viewerImage(page[0],new AbortController().signal,'thumbnail'),{message:'network'});
  const switching=owner.select('viewer'),waiting=owner.select('gallery');
  assert.equal(owner.close(),true);await p;
  assert.equal((await switching).kind,'closed');assert.equal((await waiting).kind,'closed');
  assert.equal(failures,0);assert.equal(f.timers.size,0);
});

test('production scoped factory accepts only the fixed production root across scope transitions',async()=>{
  const f=fixture('gallery',key,true),s=f.session();
  const p=s.source().viewerImage(page[0],undefined,'thumbnail');f.file();const image=await p;
  assert.ok(image.uri.startsWith('file:///tmp/immich-image-store-v1/gallery/'));
  assert.ok(await s.switchScope('viewer'));assert.equal(image.release(),'inactive');
  const v=s.source().viewerImage(page[0]);f.file();const view=await v;
  assert.ok(view.uri.startsWith('file:///tmp/immich-image-store-v1/viewer/'));
  assert.ok(await s.refreshScope());assert.equal(view.release(),'inactive');
  assert.ok(s.close());
});
test('production and diagnostic factories reject each other’s file roots',async()=>{
  for(const production of [true,false]){
    const f=fixture('gallery',key,production),s=f.session(),g=s.source();
    const wrong=production?'immich-scoped-probe-v1':'immich-image-store-v1';
    const p=assert.rejects(g.viewerImage(page[0],undefined,'thumbnail'),{message:'network'});
    f.file(3,{path:'/tmp/'+wrong+'/gallery/gallery-page-Ab1200/thumb-1.png'});
    await p;assert.throws(()=>s.source(),{message:'network'});
    assert.equal(f.calls.filter(c=>c==='close').length,1);
  }
});
