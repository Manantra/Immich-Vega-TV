// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {ConnectionSlot} from '../src/immich/connectionSlot.ts';
test('pending connection is disposed when replaced; stale completion cannot close the next connection',()=>{
  const slot=new ConnectionSlot();
  const closed:string[]=[];
  const first={demo:false,close:()=>{closed.push('first');return true;}};
  const second={demo:true,close:()=>{closed.push('second');}};
  slot.replace(first);
  assert.equal(slot.hasLiveConnection,true);
  slot.replace(second);
  assert.equal(slot.hasLiveConnection,false);
  slot.clearIfOwned(first);
  assert.equal(slot.owns(second),true);
  slot.clear();slot.clear();
  assert.deepEqual(closed,['first','second']);
});
test('disconnect invalidates a pending live handle before cleanup',()=>{
  const slot=new ConnectionSlot();
  let called=0;
  const handle={demo:false,close:()=>{called++;assert.equal(slot.owns(handle),false);return true;}};
  slot.replace(handle);
  slot.clear();
  assert.equal(slot.hasLiveConnection,false);
  slot.clearIfOwned(handle);
  assert.equal(called,1);
});

test('failed cleanup latches and refuses subsequent ownership',()=>{
  const slot=new ConnectionSlot();
  let old=0,newer=0;
  const first={demo:false,close:()=>{old++;return false;}};
  const second={demo:false,close:()=>{newer++;return true;}};
  assert.equal(slot.replace(first),true);
  assert.equal(slot.clear(),false);
  assert.equal(slot.cleanupFailed,true);
  assert.equal(slot.owns(first),false);
  assert.equal(slot.replace(second),false);
  assert.equal(slot.owns(second),false);
  assert.equal(slot.clear(),false);
  assert.equal(old,1);assert.equal(newer,1);
});
test('replacement disposes an unadmitted candidate if prior cleanup throws',()=>{
  const slot=new ConnectionSlot();let disposed=0;
  const first={demo:false,close:()=>{throw Error('cleanup');}};
  const next={demo:false,close:()=>{disposed++;return true;}};
  assert.equal(slot.replace(first),true);
  assert.equal(slot.replace(next),false);
  assert.equal(slot.owns(next),false);
  assert.equal(slot.cleanupFailed,true);
  assert.equal(disposed,1);
});
test('live cleanup requires explicit confirmation; demo void remains supported',()=>{
  const demo=new ConnectionSlot();
  assert.equal(demo.replace({demo:true,close:()=>{}}),true);
  assert.equal(demo.clear(),true);
  const live=new ConnectionSlot();
  assert.equal(live.replace({demo:false,close:()=>{}}),true);
  assert.equal(live.clear(),false);
});
test('reentrant admission is rejected during cleanup',()=>{
  const slot=new ConnectionSlot();let rejected=0;
  const candidate={demo:false,close:()=>{rejected++;return true;}};
  slot.replace({demo:false,close:()=>{assert.equal(slot.replace(candidate),false);return true;}});
  assert.equal(slot.clear(),false);
  assert.equal(slot.owns(candidate),false);
  assert.equal(rejected,1);
});

test('a retired handle cannot reenter ownership or be disposed twice',()=>{
  const slot=new ConnectionSlot();let calls=0;
  const first={demo:false,close:()=>{calls++;assert.equal(slot.replace(first),false);return true;}};
  assert.equal(slot.replace(first),true);
  assert.equal(slot.clear(),true);
  assert.equal(slot.replace(first),false);
  assert.equal(slot.owns(first),false);
  assert.equal(calls,1);
});
