// SPDX-License-Identifier: GPL-3.0-only
// One viewer generation owns one source, including a result arriving after disposal.
import type {ViewerImage,ViewerQuality} from '../immich/client.ts';
import type {ReleaseResult} from '../immich/fileImageLeases.ts';

export type ViewerSourceImage=ViewerImage & {release?:()=>ReleaseResult};
export type ViewerSource={
  viewerImage:(id:string,signal:AbortSignal,quality:ViewerQuality)=>Promise<ViewerSourceImage>;
  // Optional session invalidation notification, delivered synchronously by the owner.
  subscribeInvalidation?:(listener:()=>void)=>()=>void;
};
export type ViewerState=
  {kind:'loading'|'failed'}|{kind:'rendering'|'ready';image:ViewerSourceImage};
type Callbacks={
  change:(state:ViewerState)=>void;
  ready:()=>void;
  failed:()=>void;
  // A failed cleanup is distinct from a normal load failure.
  cleanupFailed:()=>void;
};

export function createViewerLifecycle(source:ViewerSource,id:string,quality:ViewerQuality,callbacks:Callbacks){
  const controller=new AbortController();
  let stopped=false,started=false,failed=false,ready=false;
  let current:ViewerSourceImage|null=null;
  let unsubscribe:(()=>void)|undefined;
  function release(image:ViewerSourceImage|null){
    if(!image?.release)return;
    let failure=false;
    try{failure=image.release()==='failed';}catch{failure=true;}
    if(failure)callbacks.cleanupFailed();
  }
  function stop(notify:boolean){
    if(stopped)return;
    stopped=true;
    const image=current;current=null;
    const off=unsubscribe;unsubscribe=undefined;
    // Invalidate the logical source before releasing ownership. React/native
    // renderer disposal is not synchronous, and this is not cache eviction.
    try{
      try{off?.();}finally{controller.abort();}
      if(notify){callbacks.change({kind:'failed'});callbacks.failed();}
    }finally{release(image);}
  }
  async function start(){
    if(started||stopped)return;
    started=true;
    callbacks.change({kind:'loading'});
    try{
      const off=source.subscribeInvalidation?.(()=>stop(true));
      // A closed source may notify synchronously during registration.
      if(stopped){off?.();return;}
      unsubscribe=off;
      const image=await source.viewerImage(id,controller.signal,quality);
      if(stopped){release(image);return;}
      current=image;
      callbacks.change({kind:'rendering',image});
    }catch{
      if(!stopped)stop(true);
    }
  }
  function loaded(image:ViewerSourceImage){
    if(stopped||failed||ready||current!==image)return;
    ready=true;callbacks.change({kind:'ready',image});callbacks.ready();
  }
  function loadFailed(image:ViewerSourceImage){
    if(stopped||failed||current!==image)return;
    failed=true;stop(true);
  }
  return {start,loaded,loadFailed,dispose:()=>stop(false)};
}
