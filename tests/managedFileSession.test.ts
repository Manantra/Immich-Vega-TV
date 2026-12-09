// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createManagedFileSession} from '../src/immich/managedFileSession.ts';
import type {ManagedFileModule} from '../src/immich/managedFileSession.ts';
import type {PollClock} from '../src/immich/managedSession.ts';

const server='https://example.test:8443/photos',key='dummy';
const id='12345678-1234-4234-8234-123456789002';
const root='/tmp/immich-probe-store-v1/immich-probe-Ab12Cd/';
const version='done:'+JSON.stringify({error:'none',status:200,mime:'application/json',body:'eyJtYWpvciI6Mn0='});
const err=(error:string)=>'done:'+JSON.stringify({error});
const status=(status:number)=>'done:'+JSON.stringify({error:'none',status,mime:'',body:''});
const image=(request:string,overrides:object={})=>'file:'+JSON.stringify({
  status:200,mime:'image/png',byteLength:3,path:root+request+'.png',sha256:'a'.repeat(64),...overrides});
const preview='/assets/'+id+'/thumbnail?size=preview',thumbnail='/assets/'+id+'/thumbnail?size=thumbnail';
async function settle(){for(let i=0;i<30;i++)await Promise.resolve();}
function fixture(){
  let time=0,serial=0,active='',raw='pending';
  const timers=new Map<number,()=>void>(),calls:string[][]=[],starts:string[][]=[];
  const files=new Set<string>();
  const clock:PollClock={now:()=>time,schedule:(callback,ms)=>{
    assert.equal(ms,50);const n=++serial;timers.set(n,callback);return ()=>{timers.delete(n);};
  }};
  const tick=(ms=50)=>{time+=ms;const pending=[...timers.values()];timers.clear();for(const f of pending)f();};
  let onStart=()=>{};
  const module:ManagedFileModule={
    openSession:(...args)=>{assert.deepEqual(args,['https://example.test:8443','/photos/api',key]);return 'session-1';},
    startRequest:(token,n,path,method,body,limit)=>{
      assert.equal(active,'');assert.equal(token,'session-1');
      assert.ok(!path.includes('thumbnail')||files.size<2);
      active=n;raw='pending';starts.push([n,path,method,body,String(limit)]);calls.push(['start',n]);onStart();return 'none';
    },
    takeRequest:(token,n)=>{
      assert.equal(token,'session-1');assert.equal(active,n);
      if(raw!=='pending'){
        if(raw.startsWith('file:'))files.add(n);
        active='';calls.push(['terminal',n]);
      }
      return raw;
    },
    releaseImage:(token,n)=>{
      assert.equal(token,'session-1');assert.equal(active,'');calls.push(['release',n]);return files.delete(n);
    },
    cancel:(token,n)=>{assert.equal(token,'session-1');assert.equal(active,n);calls.push(['cancel',n]);return true;},
    closeSession:token=>{assert.equal(token,'session-1');calls.push(['close']);active='';files.clear();return true;},
  };
  return {clock,tick,timers,calls,starts,files,module,
    startHook:(hook:()=>void)=>{onStart=hook;}, complete:(value:string)=>{raw=value;tick();},
    file:(overrides={})=>{assert.ok(active);raw=image(active,overrides);tick();}};
}
test('file and metadata use a single monotonic queue; deferred release flushes before next start',async()=>{
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
  const a=s.viewerImage(id);f.file();const first=await a;
  assert.equal(first.uri,'file://'+root+'immich-1.png');assert.equal(first.quality,'preview');
  const next=s.viewerImage(id,undefined,'thumbnail');
  const metadata=s.client.version();
  assert.equal(first.release(),'deferred');
  assert.equal(f.starts.length,2);
  f.file();const second=await next;await settle();
  assert.deepEqual(f.calls,[['start','immich-1'],['terminal','immich-1'],['start','immich-2'],
    ['terminal','immich-2'],['release','immich-1'],['start','immich-3']]);
  assert.deepEqual(f.starts,[['immich-1',preview,'GET','','6291456'],
    ['immich-2',thumbnail,'GET','','2097152'],['immich-3','/server/version','GET','','65536']]);
  assert.equal(second.release(),'deferred');
  f.complete(version);assert.equal(await metadata,2);
  assert.deepEqual(f.calls.slice(-2),[['terminal','immich-3'],['release','immich-2']]);
  assert.equal(f.files.size,0);assert.ok(s.close());
});
test('capacity exhaustion is local and metadata remains available',async()=>{
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
  const a=s.viewerImage(id);f.file();const first=await a;
  const b=s.viewerImage(id);f.file();const second=await b;
  await assert.rejects(s.viewerImage(id),{message:'network'});
  assert.equal(f.starts.length,2);
  const v=s.client.version();f.complete(version);assert.equal(await v,2);
  assert.equal(f.starts[2][0],'immich-4');
  first.release();const c=s.viewerImage(id);f.file();const third=await c;
  second.release();third.release();assert.equal(f.files.size,0);s.close();
});
test('preview fallback only for response/server errors, economy never upgrades',async()=>{
  for(const terminal of [err('limit'),err('response'),status(404),status(500)]){
    const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
    const v=s.viewerImage(id);f.complete(terminal);await settle();
    assert.deepEqual(f.starts.map(r=>r[1]),[preview,thumbnail]);
    f.file();const result=await v;assert.equal(result.quality,'thumbnail');result.release();
    const e=assert.rejects(s.viewerImage(id,undefined,'thumbnail'),{message:terminal.startsWith('done:{"error":"none"')?'server':'response'});
    f.complete(terminal);await e;assert.equal(f.starts.length,3);s.close();
  }
});
test('auth, permission, transport and cancellation errors do not fall back',async()=>{
  for(const [terminal,kind] of [[status(401),'auth'],[status(403),'permission'],[err('tls'),'network'],[err('cancelled'),'network']]){
    const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
    const v=assert.rejects(s.viewerImage(id),{message:kind});
    f.complete(terminal);await v;assert.equal(f.starts.length,1);s.close();
  }
});
test('active abort holds queue until terminal; unexpected cancelled file is released first',async()=>{
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock),abort=new AbortController();
  const a=assert.rejects(s.viewerImage(id,abort.signal),{message:'network'});
  const next=s.client.version();
  abort.abort();f.tick();assert.equal(f.starts.length,1);
  f.file();await a;await settle();
  assert.deepEqual(f.calls,[['start','immich-1'],['cancel','immich-1'],['terminal','immich-1'],['release','immich-1'],['start','immich-2']]);
  f.complete(version);assert.equal(await next,2);s.close();
});
test('abort after terminal consumption but before JS resumes releases delivered lease',async()=>{
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock),abort=new AbortController();
  const a=assert.rejects(s.viewerImage(id,abort.signal),{message:'network'});
  f.file();abort.abort();await a;
  assert.deepEqual(f.calls,[['start','immich-1'],['terminal','immich-1'],['release','immich-1']]);
  assert.equal(f.files.size,0);s.close();
});
test('abort during next queue start defers abandoned lease release without cancelling successor',async()=>{
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock),abort=new AbortController();
  const a=assert.rejects(s.viewerImage(id,abort.signal),{message:'network'});
  const next=s.client.version();
  f.startHook(()=>abort.abort());
  f.file();await a;
  assert.deepEqual(f.calls,[['start','immich-1'],['terminal','immich-1'],['start','immich-2']]);
  f.complete(version);assert.equal(await next,2);
  assert.deepEqual(f.calls.slice(-2),[['terminal','immich-2'],['release','immich-1']]);s.close();
});
test('queued abort never starts, pre-aborted and invalid requests never enter native',async()=>{
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock),abort=new AbortController();
  const a=s.client.version();
  const b=assert.rejects(s.viewerImage(id,abort.signal),{message:'network'});
  abort.abort();await b;
  await assert.rejects(s.viewerImage(id,abort.signal),{message:'network'});
  await assert.rejects(s.viewerImage('../other'),{message:'response'});
  await assert.rejects(s.viewerImage(id,undefined,'original' as never),{message:'config'});
  f.complete(version);assert.equal(await a,2);assert.equal(f.starts.length,1);s.close();
});
test('malformed file or legacy image terminal closes queue before successor starts',async()=>{
  for(const raw of [image('immich-1',{path:'/tmp/other.png'}),image('immich-2'),version,
    'done:{"error":"limit","extra":true}','done:{"error":"unknown"}','invalid_request']){
    const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
    const a=assert.rejects(s.viewerImage(id),{message:'network'});
    const b=assert.rejects(s.client.version(),{message:'network'});
    f.complete(raw);await Promise.all([a,b]);
    assert.equal(f.starts.length,1);assert.deepEqual(f.calls.at(-1),['close']);assert.equal(f.timers.size,0);
  }
});
test('metadata cannot consume a file terminal or request images through ordinary client',async()=>{
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
  await assert.rejects(s.client.preview(id),{message:'config'});assert.equal(f.starts.length,0);
  const a=assert.rejects(s.client.version(),{message:'network'});
  f.file();await a;assert.deepEqual(f.calls.at(-1),['close']);
});
test('release failure after terminal closes queue; native close outcome stays observable',async()=>{
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
  const a=s.viewerImage(id);f.file();const first=await a;
  const b=assert.rejects(s.client.version(),{message:'network'});
  const c=assert.rejects(s.viewerImage(id),{message:'network'});
  first.release();f.module.releaseImage=()=>false;
  f.complete(version);await Promise.all([b,c]);assert.equal(f.starts.length,2);assert.equal(s.close(),true);
});
test('immediate release failure closes session and old release cannot act again',async()=>{
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
  const a=s.viewerImage(id);f.file();const first=await a;
  f.module.releaseImage=()=>false;
  assert.equal(first.release(),'failed');assert.equal(first.release(),'inactive');
  await assert.rejects(s.viewerImage(id),{message:'network'});
  assert.equal(f.starts.length,1);assert.deepEqual(f.calls.at(-1),['close']);
});
test('watchdog and uncertain start/cancel permanently close the adapter',async()=>{
  for(const mode of ['watchdog','start','cancel']){
    const f=fixture(),abort=new AbortController();
    if(mode==='start')f.module.startRequest=()=> 'busy';
    if(mode==='cancel')f.module.cancel=()=>false;
    const s=createManagedFileSession(server,key,f.module,f.clock);
    const a=assert.rejects(s.viewerImage(id,abort.signal),{message:'network'});
    const b=assert.rejects(s.client.version(),{message:'network'});
    if(mode==='watchdog')f.tick(15000);
    if(mode==='cancel')abort.abort();
    await Promise.all([a,b]);assert.equal(f.timers.size,0);assert.deepEqual(f.calls.at(-1),['close']);
  }
});
test('close between native terminal and delivery prevents stale file result',async()=>{
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
  const a=assert.rejects(s.viewerImage(id),{message:'network'});
  f.file();assert.equal(s.close(),true);await a;assert.equal(f.files.size,0);
});
test('native close failure cannot reopen the queue',async()=>{
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
  f.module.closeSession=()=>false;
  const a=assert.rejects(s.viewerImage(id),{message:'network'});
  assert.equal(s.close(),false);assert.equal(s.close(),false);await a;
  await assert.rejects(s.client.version(),{message:'network'});assert.equal(f.timers.size,0);
});

test('session invalidation notifies once and immediately notifies late subscribers',async()=>{
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
  const notices:string[]=[];
  const remove=s.subscribeInvalidation(()=>notices.push('removed'));
  remove();
  s.subscribeInvalidation(()=>{notices.push('first');throw Error('observer');});
  s.subscribeInvalidation(()=>notices.push('second'));
  const a=assert.rejects(s.viewerImage(id),{message:'network'});
  assert.equal(s.close(),true);await a;
  s.close();s.subscribeInvalidation(()=>notices.push('late'))();
  assert.deepEqual(notices,['first','second','late']);
});
test('native release failure notifies viewer invalidation',async()=>{
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
  let count=0;s.subscribeInvalidation(()=>count++);
  const a=s.viewerImage(id);f.file();const image=await a;
  f.module.releaseImage=()=>false;
  assert.equal(image.release(),'failed');
  assert.equal(count,1);s.close();assert.equal(count,1);
});

test('viewer lifecycle invalidates its displayed source when the actual adapter closes',async()=>{
  const {createViewerLifecycle}=await import('../src/ui/viewerLifecycle.ts');
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
  const events:string[]=[];
  let image:import('../src/ui/viewerLifecycle.ts').ViewerSourceImage|undefined;
  const viewer=createViewerLifecycle(s,id,'preview',{
    change:state=>{events.push(state.kind);image='image' in state?state.image:undefined;},
    ready:()=>events.push('ready callback'),failed:()=>events.push('failed callback'),
    cleanupFailed:()=>events.push('cleanup failed'),
  });
  const start=viewer.start();f.file();await start;
  const displayed=image!;
  assert.ok(displayed);viewer.loaded(displayed);
  assert.equal(f.files.size,1);assert.equal(s.close(),true);
  assert.equal(image,undefined);assert.equal(f.files.size,0);
  viewer.loaded(displayed);viewer.loadFailed(displayed);viewer.dispose();
  assert.deepEqual(events,['loading','rendering','ready','ready callback','failed','failed callback']);
  assert.deepEqual(f.calls,[['start','immich-1'],['terminal','immich-1'],['close']]);
});
test('rapid viewer replacement cancels old adapter job, releases its terminal and presents only new image',async()=>{
  const {createViewerLifecycle}=await import('../src/ui/viewerLifecycle.ts');
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
  const oldEvents:string[]=[],newEvents:string[]=[];
  const old=createViewerLifecycle(s,id,'preview',{
    change:state=>oldEvents.push(state.kind),ready:()=>oldEvents.push('ready callback'),
    failed:()=>oldEvents.push('failed callback'),cleanupFailed:()=>oldEvents.push('cleanup failed')
  });
  const first=old.start();old.dispose();
  let image:import('../src/ui/viewerLifecycle.ts').ViewerSourceImage|undefined;
  const next=createViewerLifecycle(s,id,'thumbnail',{
    change:state=>{newEvents.push(state.kind);image='image' in state?state.image:undefined;},
    ready:()=>newEvents.push('ready callback'),failed:()=>newEvents.push('failed callback'),
    cleanupFailed:()=>newEvents.push('cleanup failed')
  });
  const second=next.start();
  f.file();await first;await settle();
  assert.deepEqual(f.calls,[['start','immich-1'],['cancel','immich-1'],['terminal','immich-1'],['release','immich-1'],['start','immich-2']]);
  f.file();await second;assert.equal(image?.quality,'thumbnail');
  next.loaded(image!);next.dispose();assert.equal(f.files.size,0);
  assert.deepEqual(oldEvents,['loading']);
  assert.deepEqual(newEvents,['loading','rendering','ready','ready callback']);
  s.close();
});

test('gallery hands off two occupied slots to the actual adapter viewer without overlap',async()=>{
  const {createGalleryThumbnailWindow}=await import('../src/ui/galleryThumbnailWindow.ts');
  const {createViewerLifecycle}=await import('../src/ui/viewerLifecycle.ts');
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
  const page=[id,'12345678-1234-4234-8234-123456789003','12345678-1234-4234-8234-123456789004'];
  let tiles:readonly import('../src/ui/galleryThumbnailWindow.ts').ThumbnailTile[]=[];
  const gallery=createGalleryThumbnailWindow(s,{change:next=>{tiles=next;},cleanupFailed:()=>assert.fail('cleanup')});
  gallery.show(page,0);f.file();await settle();f.file();await settle();
  assert.equal(f.files.size,2);assert.equal(tiles.filter(t=>t.uri).length,2);
  gallery.close();assert.equal(f.files.size,0);assert.ok(tiles.every(t=>!t.uri));
  let displayed:import('../src/ui/viewerLifecycle.ts').ViewerSourceImage|undefined;
  const viewer=createViewerLifecycle(s,id,'preview',{
    change:state=>{displayed='image' in state?state.image:undefined;},ready:()=>{},failed:()=>assert.fail('load'),
    cleanupFailed:()=>assert.fail('cleanup'),
  });
  const result=viewer.start();f.file();await result;
  assert.equal(displayed?.quality,'preview');viewer.loaded(displayed!);viewer.dispose();
  assert.equal(f.files.size,0);
  assert.deepEqual(f.starts.map(r=>r.slice(1)),[
    ['/assets/'+page[0]+'/thumbnail?size=thumbnail','GET','','2097152'],
    ['/assets/'+page[1]+'/thumbnail?size=thumbnail','GET','','2097152'],
    [preview,'GET','','6291456'],
  ]);
  assert.deepEqual(f.calls,[['start','immich-1'],['terminal','immich-1'],['start','immich-2'],
    ['terminal','immich-2'],['release','immich-1'],['release','immich-2'],['start','immich-3'],
    ['terminal','immich-3'],['release','immich-3']]);
  s.close();
});
test('gallery-to-viewer handoff during in-flight thumbnail cancellation flushes releases before preview',async()=>{
  const {createGalleryThumbnailWindow}=await import('../src/ui/galleryThumbnailWindow.ts');
  const f=fixture(),s=createManagedFileSession(server,key,f.module,f.clock);
  const gallery=createGalleryThumbnailWindow(s,{change:()=>{},cleanupFailed:()=>assert.fail('cleanup')});
  gallery.show([id,'12345678-1234-4234-8234-123456789003'],0);
  f.file();await settle();
  gallery.close();const next=s.viewerImage(id);assert.equal(f.starts.length,2);
  f.file();await settle();
  assert.deepEqual(f.calls,[['start','immich-1'],['terminal','immich-1'],['start','immich-2'],['cancel','immich-2'],
    ['terminal','immich-2'],['release','immich-1'],['release','immich-2'],['start','immich-3']]);
  f.file();const lease=await next;assert.equal(lease.quality,'preview');assert.equal(f.files.size,1);
  lease.release();s.close();
});
