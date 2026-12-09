// SPDX-License-Identifier: GPL-3.0-only
// One screen region at a time owns a generation-bound managed image source.
import type {ImageScope} from './managedFileSession.ts';
import type {ViewerSource} from '../ui/viewerLifecycle.ts';

export type ScopedScreenSession = {
  source:()=>ViewerSource;
  switchScope:(scope:ImageScope)=>Promise<boolean>;
  refreshScope:()=>Promise<boolean>;
  close:()=>boolean;
};
export type ScreenImageSelection =
  | {kind:'ready';source:ViewerSource}
  | {kind:'empty'|'superseded'|'closed'|'failed'};
type Pending={scope:ImageScope|null;revision:number;resolve:(result:ScreenImageSelection)=>void};

export function createScreenImageOwner(session:ScopedScreenSession,onFailure:()=>void,initial:ImageScope='gallery'){
  let scope=initial,revision=0,closed=false,clean=false,busy=false;
  let pending:Pending|null=null,off:(()=>void)|undefined;
  function unwatch(){const stop=off;off=undefined;stop?.();}
  function close():boolean{
    if(closed)return clean;
    closed=true;revision++;
    const waiting=pending;pending=null;waiting?.resolve({kind:'closed'});
    try{unwatch();}catch{}
    try{clean=session.close()===true;}catch{clean=false;}
    return clean;
  }
  function fail(){
    if(closed)return;
    close();
    try{onFailure();}catch{}
  }
  async function pump(){
    if(busy||closed||!pending)return;
    const job=pending;pending=null;busy=true;
    try{
      unwatch();
      const target=job.scope??'gallery';
      const ok=target===scope?await session.refreshScope():await session.switchScope(target);
      if(closed){job.resolve({kind:'closed'});return;}
      if(!ok){job.resolve({kind:'failed'});fail();return;}
      scope=target;
      if(job.revision!==revision){job.resolve({kind:'superseded'});return;}
      if(job.scope===null){job.resolve({kind:'empty'});return;}
      const source=session.source();
      if(typeof source.subscribeInvalidation!=='function')throw Error('Missing source invalidation');
      const stop=source.subscribeInvalidation(fail);
      if(closed){stop();job.resolve({kind:'failed'});return;}
      off=stop;
      job.resolve({kind:'ready',source});
    }catch{
      job.resolve({kind:'failed'});fail();
    }finally{
      busy=false;void pump();
    }
  }
  function select(next:ImageScope|null):Promise<ScreenImageSelection>{
    if(closed)return Promise.resolve({kind:'closed'});
    if(next!==null&&next!=='gallery'&&next!=='viewer'){fail();return Promise.resolve({kind:'failed'});}
    return new Promise(resolve=>{
      pending?.resolve({kind:'superseded'});
      pending={scope:next,revision:++revision,resolve};
      void pump();
    });
  }
  return {select,close};
}
export type ScreenImageOwner=ReturnType<typeof createScreenImageOwner>;
