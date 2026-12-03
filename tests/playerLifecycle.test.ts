// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createPlayerLifecycleQueue} from '../src/ui/playerLifecycle.ts';

function deferred() {
  let resolve!: () => void;
  const promise = new Promise<void>(r => {resolve = r;});
  return {promise,resolve};
}

test('new player waits for previous asynchronous cleanup', async()=>{
  const queue=createPlayerLifecycleQueue(), release=deferred(), events:string[]=[];
  const first=queue.acquire(async()=>{events.push('init A');},async()=>{
    events.push('stop A');await release.promise;events.push('released A');
  });
  await first.ready;
  const second=queue.acquire(async()=>{events.push('init B');},async()=>{events.push('stop B');});
  const closing=first.close();
  await Promise.resolve();await Promise.resolve();await Promise.resolve();
  assert.ok(!events.includes('init B'));
  release.resolve();
  assert.equal(await closing,true);
  await second.ready;
  assert.deepEqual(events,['init A','stop A','released A','init B']);
  assert.equal(await second.close(),true);
});
test('close during initialize waits and releases exactly once', async()=>{
  const queue=createPlayerLifecycleQueue(), init=deferred();
  let stops=0;
  const first=queue.acquire(()=>init.promise,async()=>{stops++;});
  await Promise.resolve();
  const a=first.close(), b=first.close();
  assert.equal(a,b);assert.equal(stops,0);
  init.resolve();await first.ready;
  assert.equal(await a,true);assert.equal(stops,1);
});
test('closed queued player never initializes or releases a resource', async()=>{
  const queue=createPlayerLifecycleQueue();
  const first=queue.acquire(async()=>{},async()=>{});
  await first.ready;
  let calls=0;
  const second=queue.acquire(async()=>{calls++;},async()=>{calls++;});
  const skipped=second.close();await first.close();await second.ready;
  assert.equal(await skipped,true);assert.equal(calls,0);
});
test('cleanup rejection blocks subsequent native initialization', async()=>{
  const queue=createPlayerLifecycleQueue();
  const first=queue.acquire(async()=>{},async()=>{throw Error('release');});
  await first.ready;assert.equal(await first.close(),false);
  let calls=0;
  const next=queue.acquire(async()=>{calls++;},async()=>{calls++;});
  await assert.rejects(next.ready,/cleanup failed/);
  assert.equal(await next.close(),false);assert.equal(calls,0);
});
test('partial initialization failure is cleaned before another player',async()=>{
  const queue=createPlayerLifecycleQueue();
  let stopped=false;
  const first=queue.acquire(async()=>{throw Error('init');},async()=>{stopped=true;});
  await assert.rejects(first.ready,/init/);assert.equal(await first.close(),true);
  const next=queue.acquire(async()=>{assert.equal(stopped,true);},async()=>{});
  await next.ready;assert.equal(await next.close(),true);
});
