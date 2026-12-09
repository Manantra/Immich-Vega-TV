// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {RequestQueue} from '../src/immich/requestQueue.ts';

test('foreground navigation precedes queued thumbnails, FIFO within priority',async()=>{
  const queue=new RequestQueue();
  const order:string[]=[];
  let release:()=>void=()=>{};
  const first=queue.run(false,undefined,()=>new Promise<void>(resolve=>{order.push('active');release=resolve;}));
  const add=(name:string,foreground:boolean)=>queue.run(foreground,undefined,async()=>{order.push(name);});
  const pending=[add('thumbnail1',false),add('navigation1',true),add('thumbnail2',false),add('navigation2',true)];
  assert.deepEqual(order,['active']);
  release();
  await Promise.all([first,...pending]);
  assert.deepEqual(order,['active','navigation1','navigation2','thumbnail1','thumbnail2']);
});

test('queued abort does not invoke work or release the active slot',async()=>{
  const queue=new RequestQueue();
  let release:()=>void=()=>{};
  const first=queue.run(false,undefined,()=>new Promise<void>(resolve=>{release=resolve;}));
  const controller=new AbortController();
  const aborted=queue.run(true,controller.signal,async()=>assert.fail('cancelled work started'));
  const check=assert.rejects(aborted,{message:'network'});
  controller.abort();
  await check;
  let started=false;
  const next=queue.run(true,undefined,async()=>{started=true;});
  assert.equal(started,false);
  release();
  await Promise.all([first,next]);
  assert.equal(started,true);
});

test('queue is bounded and close rejects waiting and subsequent work',async()=>{
  const queue=new RequestQueue();
  let release:()=>void=()=>{};
  const first=queue.run(false,undefined,()=>new Promise<void>(resolve=>{release=resolve;}));
  const waiting=Array.from({length:8},()=>assert.rejects(queue.run(false,undefined,async()=>assert.fail('closed work started')),{message:'network'}));
  await assert.rejects(queue.run(true,undefined,async()=>assert.fail('overflow work started')),{message:'network'});
  queue.close();
  await Promise.all(waiting);
  await assert.rejects(queue.run(true,undefined,async()=>assert.fail('closed work started')),{message:'network'});
  release();await first;
});

test('failed work releases slot for next job',async()=>{
  const queue=new RequestQueue();
  const failed=queue.run(false,undefined,async()=>{throw Error('failure');});
  const next=queue.run(true,undefined,async()=>42);
  await assert.rejects(failed,{message:'failure'});
  assert.equal(await next,42);
});
