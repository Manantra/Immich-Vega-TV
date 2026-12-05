// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createManagedSession} from '../src/immich/managedSession.ts';
import type {ManagedSessionModule,PollClock} from '../src/immich/managedSession.ts';

const server='https://example.test:8443/photos';
const key='dummy';
const ok='done:'+JSON.stringify({error:'none',status:200,mime:'application/json',body:Buffer.from('{"major":3}').toString('base64')});
const albums='done:'+JSON.stringify({error:'none',status:200,mime:'application/json',body:'W10='});
const init={method:'GET',headers:{'x-api-key':key},redirect:'error',credentials:'omit'} as const;
function fixture(){
  let time=0, serial=0;
  const timers=new Map<number,()=>void>();
  const clock:PollClock={
    now:()=>time,
    schedule:(callback,ms)=>{
      assert.equal(ms,50);
      const id=++serial;
      timers.set(id,callback);
      return ()=>{timers.delete(id);};
    },
  };
  const tick=(ms=50)=>{
    time+=ms;
    const pending=[...timers.values()];
    timers.clear();
    for(const callback of pending)callback();
  };
  const starts:string[][]=[],cancels:string[][]=[],closes:string[]=[],takes:string[][]=[];
  let result='pending';
  const module:ManagedSessionModule={
    openSession:(...args)=>{assert.deepEqual(args,['https://example.test:8443','/photos/api',key]);return 'session-1';},
    startRequest:(token,id,path,method,body,maxBytes)=>{
      starts.push([token,id,path,method,body,String(maxBytes)]);
      return 'none';
    },
    takeRequest:(...args)=>{takes.push(args);return result;},
    cancel:(...args)=>{cancels.push(args);return true;},
    closeSession:token=>{closes.push(token);return true;},
  };
  return {clock,tick,timers,module,starts,cancels,closes,takes,set:(value:string)=>{result=value;}};
}
test('managed adapter binds origin and existing envelope; no key in native start',async()=>{
  const f=fixture(),s=createManagedSession(server,key,f.module,f.clock);
  const request=s.client.version();
  assert.equal(f.starts.length,1);
  assert.match(f.starts[0][1],/^immich-[1-9][0-9]*$/);
  assert.deepEqual(f.starts[0].slice(2),['/server/version','GET','','65536']);
  f.tick();assert.equal(f.timers.size,1);
  f.set(ok);f.tick();
  assert.equal(await request,3);
  assert.equal(f.timers.size,0);
  s.close();s.close();assert.deepEqual(f.closes,['session-1']);
});
test('abort holds the active queue slot until native terminal result',async()=>{
  const f=fixture(),s=createManagedSession(server,key,f.module,f.clock);
  const signal=new AbortController();
  const first=s.transport(server+'/api/albums',{...init,signal:signal.signal});
  const rejected=assert.rejects(first,{message:'network'});
  const next=s.client.version();
  signal.abort();
  assert.deepEqual(f.cancels,[['session-1',f.starts[0][1]]]);
  f.tick();assert.equal(f.starts.length,1);
  f.set(albums);f.tick();
  await rejected;
  assert.equal(f.starts.length,2);
  assert.notEqual(f.starts[1][1],f.starts[0][1]);
  f.set(ok);f.tick();assert.equal(await next,3);
  s.close();
});
test('close immediately rejects active and queued requests and removes pending timer',async()=>{
  const f=fixture(),s=createManagedSession(server,key,f.module,f.clock);
  const first=assert.rejects(s.client.version(),{message:'network'});
  const next=assert.rejects(s.client.albums(),{message:'network'});
  const stale=[...f.timers.values()][0];
  s.close();s.close();
  assert.equal(f.timers.size,0);
  stale();f.tick();
  await Promise.all([first,next]);
  await assert.rejects(s.client.version(),{message:'network'});
  assert.equal(f.starts.length,1);assert.equal(f.takes.length,0);
  assert.deepEqual(f.closes,['session-1']);
});
test('uncertain native start or poll state fails closed before queued work enters',async()=>{
  for(const mode of ['start throw','start busy','poll throw','poll invalid'] as const){
    const f=fixture();
    if(mode==='start throw')f.module.startRequest=()=>{throw Error('private');};
    if(mode==='start busy')f.module.startRequest=()=> 'busy';
    if(mode==='poll throw')f.module.takeRequest=()=>{throw Error('private');};
    if(mode==='poll invalid')f.set('invalid_request');
    const s=createManagedSession(server,key,f.module,f.clock);
    const first=assert.rejects(s.client.version(),{message:'network'});
    const next=assert.rejects(s.client.albums(),{message:'network'});
    f.tick();
    await Promise.all([first,next]);
    assert.deepEqual(f.closes,['session-1']);assert.equal(f.timers.size,0);
    await assert.rejects(s.client.version(),{message:'network'});
  }
});
test('cancel refusal or exception permanently closes the adapter',async()=>{
  for(const throws of [false,true]){
    const f=fixture();
    f.module.cancel=()=>{if(throws)throw Error('private');return false;};
    const s=createManagedSession(server,key,f.module,f.clock);
    const controller=new AbortController();
    const first=assert.rejects(s.transport(server+'/api/albums',{...init,signal:controller.signal}),{message:'network'});
    const next=assert.rejects(s.client.version(),{message:'network'});
    controller.abort();
    await Promise.all([first,next]);
    assert.equal(f.starts.length,1);assert.equal(f.timers.size,0);
    assert.deepEqual(f.closes,['session-1']);
  }
});
test('watchdog closes a permanently pending native slot without starting next request',async()=>{
  const f=fixture(),s=createManagedSession(server,key,f.module,f.clock);
  const first=assert.rejects(s.client.version(),{message:'network'});
  const next=assert.rejects(s.client.albums(),{message:'network'});
  f.tick(15000);
  await Promise.all([first,next]);
  assert.equal(f.starts.length,1);assert.equal(f.takes.length,0);
  assert.deepEqual(f.closes,['session-1']);assert.equal(f.timers.size,0);
});
test('native close failure cannot revive a local token or allow later polling',async()=>{
  const f=fixture();
  f.module.closeSession=()=>{throw Error('private');};
  const s=createManagedSession(server,key,f.module,f.clock);
  const first=assert.rejects(s.client.version(),{message:'network'});
  s.close();
  await first;f.tick();
  await assert.rejects(s.client.version(),{message:'network'});
  assert.equal(f.starts.length,1);assert.equal(f.takes.length,0);
});
test('a terminal native limit error releases queue and preserves existing error mapping',async()=>{
  const f=fixture(),s=createManagedSession(server,key,f.module,f.clock);
  const first=assert.rejects(s.client.version(),{message:'response'});
  const next=s.client.version();
  f.set('done:{"error":"limit"}');f.tick();
  await first;assert.equal(f.starts.length,2);
  f.set(ok);f.tick();assert.equal(await next,3);
  s.close();
});
test('refuses unavailable native session admission',()=>{
  const f=fixture();
  f.module.openSession=()=> '';
  assert.throws(()=>createManagedSession(server,key,f.module,f.clock),{message:'config'});
});

test('close after native terminal consumption but before JS delivery rejects result',async()=>{
  const f=fixture(),s=createManagedSession(server,key,f.module,f.clock);
  const first=assert.rejects(s.client.version(),{message:'network'});
  const next=assert.rejects(s.client.albums(),{message:'network'});
  f.set(ok);f.tick();
  s.close();
  await Promise.all([first,next]);
  assert.equal(f.starts.length,1);assert.equal(f.timers.size,0);
});
test('native admission exceptions are sanitized',()=>{
  const f=fixture();
  f.module.openSession=()=>{throw Error('private');};
  assert.throws(()=>createManagedSession(server,key,f.module,f.clock),{message:'config'});
});
test('foreground navigation retains priority over queued thumbnails',async()=>{
  const f=fixture(),s=createManagedSession(server,key,f.module,f.clock);
  const photo='12345678-1234-4234-8234-123456789002';
  const thumb=server+'/api/assets/'+photo+'/thumbnail?size=thumbnail';
  const image='done:'+JSON.stringify({error:'none',status:200,mime:'image/jpeg',body:'/9j/'});
  const first=s.transport(thumb,init);
  const queued=s.transport(thumb,init);
  const foreground=s.client.version();
  f.set(image);f.tick();await first;
  assert.equal(f.starts[1][2],'/server/version');
  f.set(ok);f.tick();assert.equal(await foreground,3);
  assert.equal(f.starts[2][2],'/assets/'+photo+'/thumbnail?size=thumbnail');
  f.set(image);f.tick();assert.equal((await queued).status,200);
  s.close();
});
test('a queued abort does not reach the native slot',async()=>{
  const f=fixture(),s=createManagedSession(server,key,f.module,f.clock);
  const first=s.client.version();
  const controller=new AbortController();
  const queued=assert.rejects(s.transport(server+'/api/albums',{...init,signal:controller.signal}),{message:'network'});
  controller.abort();
  await queued;
  assert.equal(f.cancels.length,0);assert.equal(f.starts.length,1);
  f.set(ok);f.tick();assert.equal(await first,3);
  s.close();
});

test('poll-count cap closes a stalled slot even if the clock does not advance',async()=>{
  const f=fixture(),s=createManagedSession(server,key,f.module,f.clock);
  const first=assert.rejects(s.client.version(),{message:'network'});
  const next=assert.rejects(s.client.albums(),{message:'network'});
  for(let i=0;i<301;i++)f.tick(0);
  await Promise.all([first,next]);
  assert.equal(f.takes.length,300);
  assert.equal(f.starts.length,1);assert.equal(f.timers.size,0);
  assert.deepEqual(f.closes,['session-1']);
});

test('encoded managed image rejects stale completion after session close',async()=>{
  const f=fixture(),s=createManagedSession(server,key,f.module,f.clock,{encodedImages:true});
  const photo='12345678-1234-4234-8234-123456789002';
  const first=assert.rejects(s.client.preview(photo),{message:'network'});
  const next=assert.rejects(s.client.version(),{message:'network'});
  f.set('done:'+JSON.stringify({error:'none',status:200,mime:'image/png',body:'AQ=='}));
  f.tick();s.close();
  await Promise.all([first,next]);
  assert.equal(f.starts.length,1);assert.equal(f.timers.size,0);
});
test('encoded managed image works with real queue and existing native session protocol',async()=>{
  const f=fixture(),s=createManagedSession(server,key,f.module,f.clock,{encodedImages:true});
  const photo='12345678-1234-4234-8234-123456789002';
  const pending=s.client.viewerImage(photo);
  assert.equal(f.starts[0][2],'/assets/'+photo+'/thumbnail?size=preview');
  assert.equal(f.starts[0][5],String(6*1024*1024));
  f.set('done:'+JSON.stringify({error:'none',status:200,mime:'image/webp',body:'AQ=='}));f.tick();
  assert.deepEqual(await pending,{quality:'preview',uri:'data:image/webp;base64,AQ=='});
  s.close();
});

const splitPhoto='12345678-1234-4234-8234-123456789002';
const splitTag='image:'+JSON.stringify({status:200,mime:'image/png',byteLength:3});
const splitOptions={encodedImages:true,splitImages:true};
test('split image capability requires explicit encoded option and body method',()=>{
  const f=fixture();
  assert.throws(()=>createManagedSession(server,key,f.module,f.clock,splitOptions),{message:'config'});
  f.module.takeImageBody=()=> 'QUJD';
  assert.throws(()=>createManagedSession(server,key,f.module,f.clock,{splitImages:true}),{message:'config'});
});
test('split image metadata and body are consumed under the same queue ownership',async()=>{
  const f=fixture(),bodyReads:string[][]=[];
  f.module.takeImageBody=(...args)=>{
    bodyReads.push(args);assert.equal(f.starts.length,1);return 'QUJD';
  };
  const s=createManagedSession(server,key,f.module,f.clock,splitOptions);
  const first=s.client.preview(splitPhoto),next=s.client.version();
  f.set(splitTag);f.tick();
  assert.equal(await first,'data:image/png;base64,QUJD');
  assert.deepEqual(bodyReads,[['session-1',f.starts[0][1]]]);
  assert.equal(f.starts.length,2);
  f.set(ok);f.tick();assert.equal(await next,3);
  assert.equal(bodyReads.length,1);s.close();
});
test('invalid split metadata fails closed without consuming body or admitting queued request',async()=>{
  for(const raw of ['image:malformed','image:'+JSON.stringify({status:302,mime:'image/png',byteLength:3}),
    'image:'+JSON.stringify({status:200,mime:'image/svg+xml',byteLength:3}),
    'image:'+JSON.stringify({status:200,mime:'image/png',byteLength:0}),
    'image:'+JSON.stringify({status:200,mime:'image/png',byteLength:2*1024*1024+1}),
    splitTag+' '.repeat(256)]){
    const f=fixture();let reads=0;
    f.module.takeImageBody=()=>{reads++;return 'QUJD';};
    const s=createManagedSession(server,key,f.module,f.clock,splitOptions);
    const first=assert.rejects(s.client.preview(splitPhoto),{message:'network'});
    const next=assert.rejects(s.client.version(),{message:'network'});
    f.set(raw);f.tick();await Promise.all([first,next]);
    assert.equal(reads,0);assert.equal(f.starts.length,1);
    assert.deepEqual(f.closes,['session-1']);assert.equal(f.timers.size,0);
  }
});
test('split response to metadata request or disabled option is rejected before body read',async()=>{
  for(const enabled of [false,true]){
    const f=fixture();let reads=0;
    f.module.takeImageBody=()=>{reads++;return 'QUJD';};
    const s=createManagedSession(server,key,f.module,f.clock,enabled?splitOptions:{encodedImages:true});
    const result=assert.rejects(enabled?s.client.version():s.client.preview(splitPhoto),{message:'network'});
    f.set(splitTag);f.tick();await result;
    assert.equal(reads,0);assert.deepEqual(f.closes,['session-1']);
  }
});
test('missing or throwing split body closes adapter and rejects queued work',async()=>{
  for(const body of ['', 'QUJDQUJD', null, 'throw']){
    const f=fixture();
    f.module.takeImageBody=()=>{if(body==='throw')throw Error('private');return body as string;};
    const s=createManagedSession(server,key,f.module,f.clock,splitOptions);
    const first=assert.rejects(s.client.preview(splitPhoto),{message:'network'});
    const next=assert.rejects(s.client.version(),{message:'network'});
    f.set(splitTag);f.tick();await Promise.all([first,next]);
    assert.equal(f.starts.length,1);assert.deepEqual(f.closes,['session-1']);
  }
});
test('split body is independently validated for canonical base64 and declared byte count',async()=>{
  for(const [bytes,body] of [[3,'AB=='],[3,'%%%%'],[2,'QUJD']] as const){
    const f=fixture();f.module.takeImageBody=()=>body;
    const s=createManagedSession(server,key,f.module,f.clock,splitOptions);
    const pending=assert.rejects(s.client.preview(splitPhoto),{message:'response'});
    f.set('image:'+JSON.stringify({status:200,mime:'image/png',byteLength:bytes}));
    f.tick();await pending;s.close();
  }
});
test('close or abort in split body retrieval cannot deliver stale result',async()=>{
  for(const close of [false,true]){
    const f=fixture(),controller=new AbortController();
    const s=createManagedSession(server,key,Object.assign(f.module,{takeImageBody:()=>{
      if(close)s.close();else controller.abort();
      return 'QUJD';
    }}),f.clock,splitOptions);
    const first=assert.rejects(s.client.preview(splitPhoto,controller.signal),{message:'network'});
    const next=assert.rejects(s.client.version(),{message:'network'});
    f.set(splitTag);f.tick();await Promise.all([first,next]);
    assert.equal(f.starts.length,1);assert.deepEqual(f.closes,['session-1']);
  }
});
test('cancelled split response is discarded and adapter closes without body retrieval',async()=>{
  const f=fixture();let reads=0;
  f.module.takeImageBody=()=>{reads++;return 'QUJD';};
  const s=createManagedSession(server,key,f.module,f.clock,splitOptions),controller=new AbortController();
  const first=assert.rejects(s.client.preview(splitPhoto,controller.signal),{message:'network'});
  const next=assert.rejects(s.client.version(),{message:'network'});
  controller.abort();f.set(splitTag);f.tick();await Promise.all([first,next]);
  assert.equal(reads,0);assert.deepEqual(f.closes,['session-1']);
});

test('split image mode does not silently accept the legacy large JSON envelope',async()=>{
  for(const body of ['QUJD','QUJD'.repeat(300)]){
    const f=fixture();f.module.takeImageBody=()=>{throw Error('unexpected');};
    const s=createManagedSession(server,key,f.module,f.clock,splitOptions);
    const pending=assert.rejects(s.client.preview(splitPhoto),{message:body.length>1024?'network':'response'});
    f.set('done:'+JSON.stringify({error:'none',status:200,mime:'image/png',body}));f.tick();
    await pending;s.close();
  }
});
