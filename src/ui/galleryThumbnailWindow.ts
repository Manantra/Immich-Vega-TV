// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only: shared serial thumbnail owner for focus-window or full-page sources.
// No reliance on renderer cache retention, no production gallery wiring.
import {PAGE_SIZE} from './gallery.ts';
import type {ViewerSource,ViewerSourceImage} from './viewerLifecycle.ts';

export type ThumbnailTile=Readonly<{id:string;state:'placeholder'|'loading'|'ready'|'failed';uri?:string}>;
const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?![\s\S])/i;
export function thumbnailWindow(ids:readonly string[],focus:number):string[]{
  if(ids.length>PAGE_SIZE||new Set(ids).size!==ids.length||ids.some(id=>typeof id!=='string'||!uuid.test(id)))
    throw Error('Invalid thumbnail page');
  if(!ids.length)return [];
  if(!Number.isSafeInteger(focus)||focus<0||focus>=ids.length)throw Error('Invalid focus');
  const next=focus+1<ids.length?focus+1:focus-1;
  return next<0?[ids[focus]]:[ids[focus],ids[next]];
}
type Callbacks={change:(tiles:readonly ThumbnailTile[])=>void;cleanupFailed:()=>void};
type Pending={id:string;controller:AbortController};
export function createGalleryThumbnailWindow(source:ViewerSource,callbacks:Callbacks){
  return createThumbnailOwner(source,callbacks,thumbnailWindow);
}
// The full-page variant must receive the scoped gallery source; the native
// and JS budgets, not the UI, determine whether each image can be admitted.
export function createGalleryThumbnailPage(source:ViewerSource,callbacks:Callbacks){
  return createThumbnailOwner(source,callbacks,(ids,focus)=>{
    const targets=thumbnailWindow(ids,focus); // shared page and focus validation
    return targets.length?[targets[0],...ids.filter(id=>id!==targets[0])]:[];
  });
}
function createThumbnailOwner(source:ViewerSource,callbacks:Callbacks,select:(ids:readonly string[],focus:number)=>string[]){
  let ids:readonly string[]=[],desired:string[]=[],stopped=false,pumping=false,mutationDepth=0,cleanupReported=false;
  let pending:Pending|null=null,unsubscribe:(()=>void)|undefined;
  const held=new Map<string,ViewerSourceImage>(),failed=new Set<string>();
  function publish(){
    const tiles=ids.map((id):ThumbnailTile=>{
      const image=held.get(id);
      if(image)return Object.freeze({id,state:'ready',uri:image.uri});
      if(failed.has(id))return Object.freeze({id,state:'failed'});
      if(!stopped&&desired.includes(id))return Object.freeze({id,state:'loading'});
      return Object.freeze({id,state:'placeholder'});
    });
    callbacks.change(Object.freeze(tiles));
  }
  function reportCleanupFailure(){
    if(cleanupReported)return;
    cleanupReported=true;callbacks.cleanupFailed();
  }
  function release(image:ViewerSourceImage):boolean{
    // This candidate requires explicit native file ownership, not data URIs.
    try{
      if(!image.release)return false;
      const result=image.release();
      return result==='released'||result==='deferred'||result==='inactive';
    }catch{return false;}
  }
  function stop(){
    if(stopped)return;
    stopped=true;desired=[];failed.clear();
    const images=[...held.values()];held.clear();
    const off=unsubscribe;unsubscribe=undefined;
    off?.();
    pending?.controller.abort();
    // Clear logical renderer sources before release; native renderer eviction
    // is not implied by this notification.
    try{publish();}finally{
      let clean=true;
      for(const image of images)if(!release(image))clean=false;
      if(!clean)reportCleanupFailure();
    }
  }
  function removeOutside(){
    const abandoned:ViewerSourceImage[]=[];
    for(const [id,image] of held){
      if(!desired.includes(id)){held.delete(id);abandoned.push(image);}
    }
    for(const id of failed)if(!desired.includes(id))failed.delete(id);
    if(pending&&!desired.includes(pending.id))pending.controller.abort();
    let clean=true;
    try{publish();}finally{
      for(const image of abandoned)if(!release(image))clean=false;
      if(!clean){stop();reportCleanupFailure();}
    }
  }
  async function pump(){
    if(stopped||pumping||mutationDepth)return;
    pumping=true;
    try{
      while(!stopped){
        const id=desired.find(id=>!held.has(id)&&!failed.has(id));
        if(!id)return;
        const job={id,controller:new AbortController()};pending=job;
        let image:ViewerSourceImage;
        try{image=await source.viewerImage(id,job.controller.signal,'thumbnail');}
        catch{
          if(!stopped&&!job.controller.signal.aborted&&desired.includes(id)){failed.add(id);publish();}
          continue;
        }finally{if(pending===job)pending=null;}
        if(stopped||job.controller.signal.aborted||!desired.includes(id)){
          if(!release(image)){stop();reportCleanupFailure();}
          continue;
        }
        if(image.quality!=='thumbnail'||typeof image.release!=='function'||!image.uri.startsWith('file://')){
          const clean=release(image);
          stop();if(!clean)reportCleanupFailure();
          return;
        }
        held.set(id,image);publish();
      }
    }finally{pumping=false;}
  }
  const off=source.subscribeInvalidation?.(stop);
  if(stopped)off?.();else unsubscribe=off;
  return {
    show(page:readonly string[],focus:number){
      if(stopped)return;
      const next=select(page,focus);
      mutationDepth++;
      try{ids=[...page];desired=next;removeOutside();}
      finally{mutationDepth--;}
      void pump();
    },
    // Renderer errors discard the matching lease, without retrying while
    // the same tile remains in the current window.
    loadFailed(id:string,uri:string){
      if(stopped)return;
      const image=held.get(id);
      if(!image||image.uri!==uri)return;
      mutationDepth++;
      try{
        held.delete(id);failed.add(id);
        try{publish();}finally{
          if(!release(image)){stop();reportCleanupFailure();}
        }
      }finally{mutationDepth--;}
      void pump();
    },
    close:stop,
  };
}
