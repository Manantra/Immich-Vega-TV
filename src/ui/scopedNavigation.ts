// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only: application navigation on a single scoped session.
import {galleryPage,pageRange,stepPhoto,SLIDE_SECONDS} from './gallery.ts';
import type {SlideSeconds} from './gallery.ts';
import type {ViewerSource} from './viewerLifecycle.ts';
import type {ImageScope} from '../immich/managedFileSession.ts';

type Session={source:()=>ViewerSource;switchScope:(scope:ImageScope)=>Promise<boolean>;close:()=>boolean};
export type NavigationState=
  | Readonly<{kind:'gallery';source:ViewerSource;page:number;focus:number}>
  | Readonly<{kind:'viewer';source:ViewerSource;index:number;revision:number;ready:boolean;playing:boolean}>
  | Readonly<{kind:'switching'|'closed'|'failed'}>;
type Clock={schedule:(callback:()=>void,ms:number)=>()=>void};
const realClock:Clock={schedule:(callback,ms)=>{const t=setTimeout(callback,ms);return ()=>clearTimeout(t);}};
const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?![\s\S])/i;

export function createScopedNavigation(session:Session,ids:readonly string[],seconds:SlideSeconds,
    change:(state:NavigationState)=>void,clock:Clock=realClock){
  if(!ids.length||new Set(ids).size!==ids.length||ids.some(id=>typeof id!=='string'||!uuid.test(id))||!SLIDE_SECONDS.includes(seconds))
    throw Error('Invalid navigation input');
  const count=ids.length;
  let state:NavigationState=Object.freeze({kind:'gallery',source:session.source(),page:0,focus:0});
  let closed=false,clean=false,revision=0,failedRevision=-1,timerEpoch=0,unsubscribe:(()=>void)|undefined,unschedule:(()=>void)|undefined;
  const cancelTimer=()=>{
    timerEpoch++;const cancel=unschedule;unschedule=undefined;cancel?.();
  };
  function publish(next:NavigationState){state=Object.freeze(next);change(state);}
  function close(failed=false):boolean{
    if(closed)return clean;
    closed=true;cancelTimer();unsubscribe?.();unsubscribe=undefined;
    // Invalidate the application screen before attempting native cleanup.
    try{publish({kind:failed?'failed':'closed'});}
    finally{try{clean=session.close()===true;}catch{clean=false;}}
    if(!clean&&state.kind!=='failed')publish({kind:'failed'});
    return clean;
  }
  function watch(source:ViewerSource){
    const off=source.subscribeInvalidation?.(()=>{
      if(!closed&&(state.kind==='gallery'||state.kind==='viewer')&&state.source===source)close(true);
    });
    if(closed)off?.();else unsubscribe=off;
  }
  async function transition(scope:ImageScope,index:number,playing=false):Promise<boolean>{
    cancelTimer();unsubscribe?.();unsubscribe=undefined;publish({kind:'switching'});
    try{
      if(closed)return false;
      const ok=await session.switchScope(scope);
      if(closed)return false;
      if(!ok){close(true);return false;}
      const source=session.source();
      if(scope==='gallery')publish({kind:'gallery',source,page:galleryPage(index,count),focus:index});
      else publish({kind:'viewer',source,index,revision:++revision,ready:false,playing:playing&&count>1});
      if(!closed)watch(source);
      return !closed;
    }catch{close(true);return false;}
  }
  function focus(index:number){
    if(state.kind!=='gallery'||closed||!Number.isSafeInteger(index))return false;
    const range=pageRange(state.page,count);
    if(index<range.start||index>=range.end)return false;
    if(index!==state.focus)publish({...state,focus:index});
    return true;
  }
  function page(delta:number){
    if(state.kind!=='gallery'||closed||(delta!==-1&&delta!==1))return false;
    const next=state.page+delta;
    if(next<0||next>galleryPage(count-1,count))return false;
    publish({...state,page:next,focus:pageRange(next,count).start});return true;
  }
  async function open(index:number,auto=false):Promise<boolean>{
    if(state.kind!=='gallery'||closed||!focus(index))return false;
    // A snapshot callback may have closed this owner.
    if(closed||state.kind!=='gallery')return false;
    return transition('viewer',index,auto);
  }
  function move(delta:number):boolean{
    if(state.kind!=='viewer'||closed||(delta!==-1&&delta!==1))return false;
    const index=stepPhoto(state.index,count,delta);
    if(index<0||index===state.index)return false;
    cancelTimer();publish({...state,index,revision:++revision,ready:false});return true;
  }
  function arm(){
    cancelTimer();
    if(state.kind!=='viewer'||!state.ready||!state.playing||closed||count<2)return;
    const epoch=timerEpoch,rev=state.revision;
    unschedule=clock.schedule(()=>{
      if(closed||epoch!==timerEpoch||state.kind!=='viewer'||state.revision!==rev||!state.ready||!state.playing)return;
      unschedule=undefined;move(1);
    },seconds*1000);
  }
  function ready(rev:number){
    if(closed||state.kind!=='viewer'||state.revision!==rev||state.ready||failedRevision===rev)return;
    publish({...state,ready:true});arm();
  }
  function failed(rev:number){
    if(closed||state.kind!=='viewer'||state.revision!==rev)return;
    failedRevision=rev;cancelTimer();publish({...state,ready:false,playing:false});
  }
  function toggle(){
    if(closed||state.kind!=='viewer'||count<2||(!state.ready&&!state.playing))return false;
    publish({...state,playing:!state.playing});arm();return true;
  }
  async function back():Promise<boolean>{
    if(closed)return false;
    if(state.kind==='switching'){close();return true;}
    if(state.kind==='gallery'){close();return true;}
    if(state.kind==='viewer')return transition('gallery',state.index);
    return false;
  }
  if(state.kind==='gallery')watch(state.source);
  return {snapshot:()=>state,focus,page,open,move,ready,failed,toggle,back,close};
}
