// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createNativeSession} from '../src/immich/nativeSession.ts';
import {ImmichClient} from '../src/immich/client.ts';
import type {SessionModule} from '../src/immich/nativeSession.ts';

const server='https://example.test:8443/photos';
const key='dummy';
const ok=JSON.stringify({error:'none',status:200,mime:'application/json',body:Buffer.from('{"major":3}').toString('base64')});
function mock(overrides:Partial<SessionModule>={}):SessionModule{
  return {openSession:()=> 'session-1',request:async()=>ok,cancel:()=>true,closeSession:()=>true,...overrides};
}
test('session adapter binds normalized origin and API prefix and sends no key in requests',async()=>{
  const module=mock({
    openSession:(...args)=>{assert.deepEqual(args,['https://example.test:8443','/photos/api',key]);return 'session-1';},
    request:async(...args)=>{assert.equal(args.length,6);assert.deepEqual(args.slice(2),['/server/version','GET','',65536]);assert.equal(args[0],'session-1');return ok;},
  });
  const session=createNativeSession(server,key,module);
  assert.equal(await session.client.version(),3);
  session.close();
});
test('session refuses unavailable native admission',()=>{
  assert.throws(()=>createNativeSession(server,key,mock({openSession:()=>''})),{message:'config'});
});
test('session close invalidates pending result, and closes native token only once',async()=>{
  let finish:(value:string)=>void=()=>{};
  const closed:string[]=[];
  let calls=0;
  const session=createNativeSession(server,key,mock({
    request:()=>{calls++;return new Promise(resolve=>{finish=resolve;});},
    closeSession:token=>{closed.push(token);return true;},
  }));
  const client=new ImmichClient(server,key,session.transport);
  const pending=client.version();
  session.close();session.close();
  finish(ok);
  await assert.rejects(pending,{message:'network'});
  await assert.rejects(client.version(),{message:'network'});
  assert.deepEqual(closed,['session-1']);
  assert.equal(calls,1);
});
test('session forwards cancellation using session and request IDs',async()=>{
  let finish:(value:string)=>void=()=>{};
  let id='';
  const cancelled:string[][]=[];
  const session=createNativeSession(server,key,mock({
    request:(_token,requestId)=>{id=requestId;return new Promise(resolve=>{finish=resolve;});},
    cancel:(...args)=>{cancelled.push(args);return true;},
  }));
  const controller=new AbortController();
  const pending=session.transport(server+'/api/server/version',{
    method:'GET',headers:{'x-api-key':key},redirect:'error',credentials:'omit',signal:controller.signal,
  });
  controller.abort();
  finish(ok);
  await assert.rejects(pending,{message:'network'});
  assert.deepEqual(cancelled,[['session-1',id]]);
  session.close();
});
test('session close discards queued requests before reaching native module',async()=>{
  let finish:(value:string)=>void=()=>{};
  let calls=0;
  const session=createNativeSession(server,key,mock({
    request:()=>{calls++;return new Promise(resolve=>{finish=resolve;});},
  }));
  const active=session.client.version();
  const queued=session.client.albums();
  const rejected=assert.rejects(queued,{message:'network'});
  session.close();
  await rejected;
  assert.equal(calls,1);
  finish(ok);
  await assert.rejects(active,{message:'network'});
});
