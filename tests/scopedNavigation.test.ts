// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createScopedNavigation} from '../src/ui/scopedNavigation.ts';
import type {NavigationState} from '../src/ui/scopedNavigation.ts';
import type {ImageScope} from '../src/immich/managedFileSession.ts';
import type {ViewerSource} from '../src/ui/viewerLifecycle.ts';
const ids=Array.from({length:25},(_,i)=>'12345678-1234-4234-8234-'+String(i+1).padStart(12,'0'));
function fixture(count=25){
  const events:string[]=[],states:NavigationState[]=[],timers=new Map<number,()=>void>();
  let seq=0,closed=false,result=true;
  let scope:ImageScope='gallery',pending:((ok:boolean)=>void)|undefined;
  const source=():ViewerSource=>({viewerImage:async()=>{throw Error('not used');}});
  let current=source();
  const session={
    source:()=>{assert.ok(!closed&&!pending);return current;},
    switchScope:(next:ImageScope)=>{
      assert.ok(!closed&&!pending&&next!==scope);events.push('switch '+next);
      return new Promise<boolean>(resolve=>{pending=ok=>{pending=undefined;if(ok&&!closed){scope=next;current=source();}resolve(ok);};});
    },
    close:()=>{events.push('close');closed=true;return result;},
  };
  const nav=createScopedNavigation(session,ids.slice(0,count),5,state=>states.push(state),{
    schedule:(cb,ms)=>{assert.equal(ms,5000);const n=++seq;timers.set(n,cb);return ()=>{timers.delete(n);};}
  });
  const settle=(ok=true)=>{assert.ok(pending);pending(ok);};
  const viewer=()=>{const s=nav.snapshot();assert.equal(s.kind,'viewer');return s as Extract<NavigationState,{kind:'viewer'}>;};
  const gallery=()=>{const s=nav.snapshot();assert.equal(s.kind,'gallery');return s as Extract<NavigationState,{kind:'gallery'}>;};
  const open=async(index:number,auto=false)=>{const p=nav.open(index,auto);settle();assert.equal(await p,true);};
  const fire=()=>{assert.equal(timers.size,1);const [id,cb]=[...timers.entries()][0];timers.delete(id);cb();};
  return {nav,events,states,timers,settle,viewer,gallery,open,fire,failClose:()=>{result=false;}};
}
test('page boundaries and focus preserve source; return selects last viewed photo',async()=>{
  const f=fixture(),source=f.gallery().source;
  assert.equal(f.nav.page(-1),false);assert.equal(f.nav.focus(12),false);
  assert.equal(f.nav.page(1),true);assert.equal(f.gallery().focus,12);assert.equal(f.gallery().source,source);
  await f.open(23);assert.equal(f.viewer().index,23);assert.notEqual(f.viewer().source,source);
  assert.ok(f.nav.move(1));assert.equal(f.viewer().index,24);
  const p=f.nav.back();assert.equal(f.nav.snapshot().kind,'switching');f.settle();assert.ok(await p);
  assert.equal(f.gallery().page,2);assert.equal(f.gallery().focus,24);
  assert.equal(f.nav.page(1),false);assert.equal(f.nav.page(-1),true);assert.equal(f.gallery().focus,12);
  assert.deepEqual(f.events,['switch viewer','switch gallery']);f.nav.close();
});
test('transition serializes repeated remote actions and blocks stale readiness',async()=>{
  const f=fixture(),p=f.nav.open(0);
  assert.equal(f.nav.snapshot().kind,'switching');
  assert.equal(await f.nav.open(1),false);assert.equal(f.nav.move(1),false);assert.equal(f.nav.toggle(),false);
  f.nav.ready(1);f.settle();assert.ok(await p);assert.equal(f.viewer().ready,false);
  f.nav.ready(f.viewer().revision);assert.equal(f.viewer().ready,true);
  f.nav.close();
});
test('slideshow waits for current image readiness, manual advance and wrap',async()=>{
  const f=fixture(2);await f.open(1,true);
  assert.equal(f.timers.size,0);
  const rev=f.viewer().revision;f.nav.ready(rev);assert.equal(f.timers.size,1);
  const old=[...f.timers.values()][0];f.fire();
  assert.equal(f.viewer().index,0);assert.equal(f.timers.size,0);
  f.nav.ready(rev);old();assert.equal(f.viewer().ready,false);
  f.nav.ready(f.viewer().revision);assert.equal(f.timers.size,1);
  f.nav.move(-1);assert.equal(f.viewer().index,1);assert.equal(f.timers.size,0);f.nav.close();
});
test('pause invalidates queued timer; resume creates a fresh timer',async()=>{
  const f=fixture(2);await f.open(0,true);
  f.nav.ready(f.viewer().revision);
  const stale=[...f.timers.values()][0];
  assert.ok(f.nav.toggle());assert.equal(f.timers.size,0);stale();assert.equal(f.viewer().index,0);
  assert.ok(f.nav.toggle());stale();assert.equal(f.viewer().index,0);
  f.fire();assert.equal(f.viewer().index,1);f.nav.close();
});
test('matching renderer failure stops slideshow and stale failure does not alter current viewer',async()=>{
  const f=fixture(2);await f.open(0,true);
  const old=f.viewer().revision;f.nav.ready(old);f.nav.move(1);
  f.nav.failed(old);assert.equal(f.viewer().playing,true);
  f.nav.failed(f.viewer().revision);assert.equal(f.viewer().playing,false);
  assert.equal(f.viewer().ready,false);assert.equal(f.nav.toggle(),false);assert.equal(f.timers.size,0);
  f.nav.close();
});
test('back or background during transition closes owner; late switch cannot publish a screen',async()=>{
  for(const action of ['back','close']){
    const f=fixture(),p=f.nav.open(0);
    if(action==='back')assert.ok(await f.nav.back());else assert.ok(f.nav.close());
    f.settle();assert.equal(await p,false);assert.equal(f.nav.snapshot().kind,'closed');
    assert.deepEqual(f.events,['switch viewer','close']);assert.equal(f.nav.close(),true);
  }
});
test('failed scope transition and failed close are observable and terminal',async()=>{
  const f=fixture(),p=f.nav.open(0);f.settle(false);assert.equal(await p,false);
  assert.equal(f.nav.snapshot().kind,'failed');assert.equal(await f.nav.open(0),false);
  assert.deepEqual(f.events,['switch viewer','close']);
  const other=fixture();other.failClose();assert.equal(other.nav.close(),false);
  assert.equal(other.nav.snapshot().kind,'failed');assert.equal(other.nav.close(),false);
});
test('single photo never starts slideshow; back closes only from gallery',async()=>{
  const f=fixture(1);await f.open(0,true);
  f.nav.ready(f.viewer().revision);assert.equal(f.viewer().playing,false);assert.equal(f.nav.toggle(),false);
  assert.equal(f.nav.move(1),false);
  const p=f.nav.back();f.settle();assert.ok(await p);assert.ok(await f.nav.back());assert.equal(f.nav.snapshot().kind,'closed');
});

test('late ready after matching failure cannot restart failed image',async()=>{
  const f=fixture(2);await f.open(0,true);
  const rev=f.viewer().revision;f.nav.failed(rev);f.nav.ready(rev);
  assert.equal(f.viewer().ready,false);assert.equal(f.nav.toggle(),false);assert.equal(f.timers.size,0);
  f.nav.move(1);f.nav.ready(f.viewer().revision);assert.equal(f.viewer().ready,true);
  f.nav.close();
});
test('unexpected source invalidation closes navigation; expected transition ignores old generation',async()=>{
  let notify:(()=>void)|undefined,closed=0;
  let current:ViewerSource={viewerImage:async()=>{throw Error('unused');},
    subscribeInvalidation:listener=>{notify=listener;return ()=>{notify=undefined;};}};
  const nav=createScopedNavigation({
    source:()=>current,
    switchScope:async()=>{
      notify?.();
      current={viewerImage:async()=>{throw Error('unused');},
        subscribeInvalidation:listener=>{notify=listener;return ()=>{notify=undefined;};}};
      return true;
    },
    close:()=>{closed++;return true;},
  },ids,5,()=>{});
  assert.equal(await nav.open(0),true);assert.equal(closed,0);
  notify?.();assert.equal(nav.snapshot().kind,'failed');assert.equal(closed,1);
  nav.close();assert.equal(closed,1);
});
