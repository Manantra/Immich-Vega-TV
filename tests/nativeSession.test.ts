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

test('modern cursor search stays inside the original native session and its read limits',async()=>{
  const requests:{path:string;body:string}[]=[];
  const id='12345678-1234-4234-8234-123456789012';
  const cursor='opaque-next+/_=';
  const envelope=(value:unknown)=>JSON.stringify({error:'none',status:200,mime:'application/json',body:Buffer.from(JSON.stringify(value)).toString('base64')});
  const session=createNativeSession(server,key,mock({
    request:async(token,_requestId,path,method,body,maxBytes)=>{
      assert.equal(token,'session-1');
      if(path==='/server/version'){
        assert.equal(method,'GET');assert.equal(maxBytes,65536);
        return envelope({major:3,minor:2,patch:0});
      }
      assert.equal(path,'/search/metadata');assert.equal(method,'POST');
      assert.equal(maxBytes,2*1024*1024);
      assert.ok(body.length<=16384);
      requests.push({path,body});
      const filter=JSON.parse(body);
      assert.deepEqual(filter.filter,{type:{eq:'IMAGE'},visibility:{eq:'timeline'},isFavorite:{eq:true}});
      assert.equal('page' in filter,false);
      assert.equal(filter.cursor,requests.length===1?undefined:cursor);
      return envelope({assets:{items:[{id,type:'IMAGE',originalFileName:'test.png',visibility:'timeline',isTrashed:false,isFavorite:true}],nextCursor:requests.length===1?cursor:null}});
    },
  }));
  assert.equal(await session.client.version(),3);
  const first=await session.client.libraryPhotos(true);
  assert.notEqual(first.nextPage,null);
  await assert.rejects(session.client.libraryPhotos(false,first.nextPage!),{message:'config'});
  assert.equal((await session.client.libraryPhotos(true,first.nextPage!)).nextPage,null);
  session.close();
  await assert.rejects(session.client.libraryPhotos(true,first.nextPage!),{message:'network'});
  assert.equal(requests.length,2);
});
test('modern permission or authorization errors never retry with less restrictive legacy filters',async()=>{
  for(const [status,kind] of [[401,'auth'],[403,'permission'],[500,'server']] as const){
    let requests=0;
    const session=createNativeSession(server,key,mock({
      request:async(_token,_id,path)=>{
        if(path==='/server/version')return JSON.stringify({error:'none',status:200,mime:'application/json',body:Buffer.from('{"major":3,"minor":4,"patch":2}').toString('base64')});
        requests++;
        assert.equal(path,'/search/metadata');
        return JSON.stringify({error:'none',status,mime:'',body:''});
      },
    }));
    await session.client.version();
    await assert.rejects(session.client.libraryPhotos(true),{message:kind});
    assert.equal(requests,1);
    session.close();
  }
});

test('native close returns a latched failure and cannot revive its token',async()=>{
  for(const closeSession of [()=>false,()=>{throw Error('native cleanup');}]){
    let calls=0;
    const session=createNativeSession(server,key,mock({closeSession:()=>{calls++;return closeSession();}}));
    assert.equal(session.close(),false);
    assert.equal(session.close(),false);
    await assert.rejects(session.client.version(),{message:'network'});
    assert.equal(calls,1);
  }
});
test('native successful close is idempotently affirmed',()=>{
  let calls=0;
  const session=createNativeSession(server,key,mock({closeSession:()=>{calls++;return true;}}));
  assert.equal(session.close(),true);
  assert.equal(session.close(),true);
  assert.equal(calls,1);
});
