// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {ConnectionSlot} from '../src/immich/connectionSlot.ts';
test('pending connection is disposed when replaced; stale completion cannot close the next connection',()=>{
  const slot=new ConnectionSlot();
  const closed:string[]=[];
  const first={demo:false,close:()=>closed.push('first')};
  const second={demo:true,close:()=>closed.push('second')};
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
  const handle={demo:false,close:()=>{called++;assert.equal(slot.owns(handle),false);}};
  slot.replace(handle);
  slot.clear();
  assert.equal(slot.hasLiveConnection,false);
  slot.clearIfOwned(handle);
  assert.equal(called,1);
});
