// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {FileImageLeases} from '../src/immich/fileImageLeases.ts';
const small=2*1024*1024,large=6*1024*1024;
const root='/tmp/immich-probe-store-v1/immich-probe-Ab12Cd/';
function metadata(id:string,overrides:object={}){
  return 'file:'+JSON.stringify({status:200,mime:'image/png',byteLength:3,path:root+id+'.png',sha256:'a'.repeat(64),...overrides});
}
function fixture(token='session-1'){
  const calls:string[][]=[];
  const native={releaseImage:(token:string,id:string)=>{calls.push(['release',token,id]);return true;},
    closeSession:(token:string)=>{calls.push(['close',token]);return true;}};
  return {calls,native,owner:new FileImageLeases(token,native)};
}
test('two file leases, replacement, idempotent release and monotonic ids',()=>{
  const {owner,calls}=fixture();
  assert.ok(owner.begin('immich-1',large));
  const first=owner.finishFile('immich-1',metadata('immich-1'))!;
  assert.ok(Object.isFrozen(first));
  assert.equal(first.uri,'file://'+root+'immich-1.png');
  assert.ok(owner.begin('immich-2',small));
  const second=owner.finishFile('immich-2',metadata('immich-2'))!;
  assert.equal(owner.begin('immich-3',large),false);
  assert.equal(first.release(),'released');assert.equal(first.release(),'inactive');
  assert.deepEqual(calls,[['release','session-1','immich-1']]);
  assert.ok(owner.begin('immich-3',large));owner.finishWithoutFile('immich-3');
  assert.throws(()=>owner.begin('immich-2',large),{message:'config'});
  second.release();assert.ok(owner.close());assert.ok(owner.close());
  second.release();
  assert.deepEqual(calls,[['release','session-1','immich-1'],['release','session-1','immich-2'],['close','session-1']]);
});
test('release waits for native image or metadata job to finish',()=>{
  for(const limit of [small,null]){
    const {owner,calls}=fixture();
    owner.begin('immich-1',small);
    const first=owner.finishFile('immich-1',metadata('immich-1'))!;
    owner.begin('immich-2',limit);
    assert.equal(first.release(),'deferred');assert.equal(first.release(),'inactive');assert.deepEqual(calls,[]);
    if(limit)owner.finishFile('immich-2',metadata('immich-2'));else owner.finishWithoutFile('immich-2');
    assert.deepEqual(calls,[['release','session-1','immich-1']]);
    owner.close();
  }
});
test('cancelled completion is released and never delivered',()=>{
  const {owner,calls}=fixture();
  owner.begin('immich-1',small);
  assert.equal(owner.finishFile('immich-1',metadata('immich-1'),true),null);
  assert.deepEqual(calls,[['release','session-1','immich-1']]);
  owner.begin('immich-2',small);owner.finishWithoutFile('immich-2');
  owner.close();
});
test('malformed native file terminals close the owner without exposing a URI',()=>{
  const invalid=[
    {path:'/tmp/other.png'},{path:root+'immich-2.png'},{path:root+'../immich-1.png'},
    {path:root+'immich-1.png?key=x'},{path:root+'immich-1.png\n'},
    {path:'file://'+root+'immich-1.png'},{mime:'image/svg+xml'},{mime:'image/jpeg'},
    {mime:['image/png']},{mime:'__proto__'},{byteLength:0},{byteLength:small+1},{byteLength:1.5},
    {sha256:'x'.repeat(64)},{sha256:'a'.repeat(64)+'\n'},{status:204},{status:302},
    {status:401},{extra:'unexpected'}
  ];
  for(const overrides of invalid){
    const {owner,calls}=fixture();
    owner.begin('immich-1',small);
    assert.throws(()=>owner.finishFile('immich-1',metadata('immich-1',overrides)),{message:'network'});
    assert.deepEqual(calls,[['close','session-1']]);
    assert.throws(()=>owner.begin('immich-2',small),{message:'network'});
  }
});
test('metadata, wrong request and changed session directory cannot deliver a file',()=>{
  for(const mode of ['metadata','wrong id','directory','oversized tag']){
    const {owner,calls}=fixture();
    owner.begin('immich-1',small);
    const first=owner.finishFile('immich-1',metadata('immich-1'))!;
    owner.begin('immich-2',mode==='metadata'?null:small);
    const raw=mode==='directory'?metadata('immich-2',{path:root.replace('Ab12Cd','Ab12Ce')+'immich-2.png'}):
      mode==='oversized tag'?'file:'+'x'.repeat(513):metadata('immich-2');
    assert.throws(()=>owner.finishFile(mode==='wrong id'?'immich-3':'immich-2',raw),{message:'network'});
    first.release();assert.deepEqual(calls,[['close','session-1']]);
  }
});
test('release failure invalidates all leases and prevents later requests',()=>{
  for(const mode of ['false','throw']){
    const {owner,native,calls}=fixture();
    native.releaseImage=()=>{if(mode==='throw')throw Error('private');return false;};
    owner.begin('immich-1',small);
    const first=owner.finishFile('immich-1',metadata('immich-1'))!;
    owner.begin('immich-2',small);first.release();
    assert.throws(()=>owner.finishFile('immich-2',metadata('immich-2')),{message:'network'});
    assert.deepEqual(calls,[['close','session-1']]);
    first.release();assert.throws(()=>owner.begin('immich-3',small),{message:'network'});
  }
});
test('close failure is observable and never allows reuse',()=>{
  for(const mode of ['false','throw']){
    const {owner,native}=fixture();
    native.closeSession=()=>{if(mode==='throw')throw Error('private');return false;};
    owner.begin('immich-1',small);
    assert.equal(owner.close(),false);assert.equal(owner.close(),false);
    assert.throws(()=>owner.finishWithoutFile('immich-1'),{message:'network'});
    assert.throws(()=>owner.begin('immich-2',small),{message:'network'});
  }
});
test('old release capability cannot affect a new owner with reused request ids',()=>{
  const old=fixture();old.owner.begin('immich-1',small);
  const oldLease=old.owner.finishFile('immich-1',metadata('immich-1'))!;
  old.owner.close();
  const next=fixture('session-2');next.owner.begin('immich-1',small);
  const newLease=next.owner.finishFile('immich-1',metadata('immich-1'))!;
  oldLease.release();assert.deepEqual(next.calls,[]);
  newLease.release();assert.deepEqual(next.calls,[['release','session-2','immich-1']]);
  next.owner.close();
});
test('invalid reservations never enter the native owner',()=>{
  const {owner,calls}=fixture();
  for(const id of ['immich-0','immich-01','immich-1\n','immich-9007199254740992','../immich-1'])
    assert.throws(()=>owner.begin(id,small),{message:'config'});
  for(const limit of [0,1,Infinity,large+1])assert.throws(()=>owner.begin('immich-1',limit),{message:'config'});
  assert.deepEqual(calls,[]);
  owner.begin('immich-1',small);
  assert.throws(()=>owner.begin('immich-2',small),{message:'network'});
  owner.close();
});

test('immediate native release failure is observable and session stays closed',()=>{
  const {owner,native,calls}=fixture();
  owner.begin('immich-1',small);
  const lease=owner.finishFile('immich-1',metadata('immich-1'))!;
  native.releaseImage=()=>false;
  assert.equal(lease.release(),'failed');
  assert.equal(lease.release(),'inactive');
  assert.deepEqual(calls,[['close','session-1']]);
  assert.throws(()=>owner.begin('immich-2',small),{message:'network'});
});
test('all supported MIME types have exact native filename extensions',()=>{
  const {owner}=fixture();
  for(const [index,mime,ext] of [[1,'image/png','.png'],[2,'image/jpeg','.jpg'],[3,'image/webp','.webp']] as const){
    const id='immich-'+index;
    owner.begin(id,large);
    const lease=owner.finishFile(id,metadata(id,{mime,path:root+id+ext}))!;
    assert.equal(lease.mime,mime);
    assert.equal(lease.uri,'file://'+root+id+ext);
    assert.equal(lease.release(),'released');
  }
  owner.close();
});
