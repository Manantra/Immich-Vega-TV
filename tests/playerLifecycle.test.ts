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

test('synchronous background release prevents duplicate asynchronous release', async()=>{
  const {createPlayerRelease}=await import('../src/ui/playerLifecycle.ts');
  let sync=0, async=0;
  const release=createPlayerRelease(async()=>{async++;},()=>{sync++;return true;});
  assert.equal(release.releaseNow(),true);
  assert.equal(release.releaseNow(),true);
  await release.release();
  assert.deepEqual([sync,async],[1,0]);
});
test('failed synchronous release blocks later queue ownership',async()=>{
  const {createPlayerRelease}=await import('../src/ui/playerLifecycle.ts');
  const queue=createPlayerLifecycleQueue();
  let stops=0, starts=0;
  const release=createPlayerRelease(async()=>{stops++;},()=>false);
  const first=queue.acquire(async()=>{},release.release);
  await first.ready;
  assert.equal(release.releaseNow(),false);
  assert.equal(await first.close(),false);
  const next=queue.acquire(async()=>{starts++;},async()=>{});
  await assert.rejects(next.ready);
  assert.equal(await next.close(),false);
  assert.deepEqual([stops,starts],[0,0]);
});
test('synchronous release never races an already pending asynchronous release',async()=>{
  const {createPlayerRelease}=await import('../src/ui/playerLifecycle.ts');
  const done=deferred();
  let sync=0, async=0;
  const release=createPlayerRelease(async()=>{async++;await done.promise;},()=>{sync++;return true;});
  const first=release.release(), second=release.release();
  assert.equal(release.releaseNow(),false);
  done.resolve();await Promise.all([first,second]);
  assert.equal(release.releaseNow(),true);
  assert.deepEqual([sync,async],[0,1]);
});

test('background close during pending initialization prevents late source setup',async()=>{
  const queue=createPlayerLifecycleQueue();
  const init=deferred(), cleanup=deferred(), events:string[]=[];
  const first=queue.acquire(async isOpen=>{
    events.push('init');
    await init.promise;
    events.push('initialized');
    if(isOpen())events.push('attach source');
  },async()=>{events.push('deinit');await cleanup.promise;events.push('released');});
  await Promise.resolve();
  assert.deepEqual(events,['init']);
  const closing=first.close();
  const next=queue.acquire(async()=>{events.push('next init');},async()=>{});
  init.resolve();
  await first.ready;
  await Promise.resolve();
  assert.ok(!events.includes('attach source'));
  assert.ok(!events.includes('next init'));
  cleanup.resolve();
  assert.equal(await closing,true);
  await next.ready;
  assert.deepEqual(events,['init','initialized','deinit','released','next init']);
  assert.equal(await next.close(),true);
});
test('open initialization lease allows source setup before close',async()=>{
  const queue=createPlayerLifecycleQueue();
  const init=deferred();
  let configured=false, stopped=false;
  const lease=queue.acquire(async isOpen=>{
    await init.promise;
    if(isOpen())configured=true;
  },async()=>{stopped=true;});
  init.resolve();
  await lease.ready;
  assert.equal(configured,true);
  assert.equal(stopped,false);
  assert.equal(await lease.close(),true);
  assert.equal(stopped,true);
});
