// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only. One native slot shared by metadata and explicit viewer leases.
import {ImmichClient,ImmichError,normalizeServer,readUrl} from './client.ts';
import type {ImmichTransport,ViewerQuality} from './client.ts';
import {createNativeTransport} from './nativeTransport.ts';
import type {ManagedSessionModule,PollClock} from './managedSession.ts';
import {FileImageLeases} from './fileImageLeases.ts';
import type {FileImageLease} from './fileImageLeases.ts';
import {RequestQueue} from './requestQueue.ts';

export type ManagedFileModule=ManagedSessionModule & {
  releaseImage:(token:string,id:string)=>boolean;
};
export type FileViewerImage=FileImageLease & {quality:ViewerQuality};
const realClock:PollClock={now:()=>Date.now(),schedule:(callback,ms)=>{
  const timer=setTimeout(callback,ms);return ()=>clearTimeout(timer);
}};
const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?![\s\S])/i;
type Result=string|FileImageLease;
type Job={id:string;bridgeId?:string;limit:number|null;cancelled:boolean;deadline:number;polls:number;
  unschedule:(()=>void)|null;resolve:(value:Result)=>void;reject:(error:ImmichError)=>void};
export function createManagedFileSession(server:string,key:string,module:ManagedFileModule,clock=realClock){
  if(typeof module.releaseImage!=='function')throw new ImmichError('config');
  const api=normalizeServer(server),base=readUrl(api);
  const secret=key.trim();
  if(!secret||secret.length>512||/[^\x21-\x7e]/.test(secret))throw new ImmichError('config');
  let token:string;
  try{token=module.openSession(base.origin,base.pathname,secret);}catch{throw new ImmichError('config');}
  if(typeof token!=='string'||!token)throw new ImmichError('config');
  const owner=new FileImageLeases(token,module),queue=new RequestQueue();
  let active:Job|null=null,sequence=0,closed=false;
  const listeners=new Set<()=>void>();
  function subscribeInvalidation(listener:()=>void):()=>void{
    if(closed){listener();return ()=>{};}
    listeners.add(listener);
    return ()=>{listeners.delete(listener);};
  }
  function close():boolean{
    if(!closed){
      closed=true;queue.close();metadata.closeQueue();
      const job=active;active=null;
      if(job){job.unschedule?.();job.unschedule=null;job.reject(new ImmichError('network'));}
    }
    const clean=owner.close();
    const pending=[...listeners];listeners.clear();
    for(const listener of pending){try{listener();}catch{}}
    return clean;
  }
  function cancel(job:Job):boolean{
    if(closed||active!==job)return false;
    if(job.cancelled)return true;
    job.cancelled=true;
    try{if(module.cancel(token,job.id))return true;}catch{}
    close();return false;
  }
  function wrap(lease:FileImageLease):FileImageLease{
    return Object.freeze({...lease,release:()=>{
      const result=lease.release();if(result==='failed')close();return result;
    }});
  }
  function poll(job:Job){
    if(closed||active!==job)return;
    job.unschedule=null;
    try{
      if(++job.polls>300||clock.now()>=job.deadline){close();return;}
      const raw=module.takeRequest(token,job.id);
      if(closed||active!==job)return;
      if(raw==='pending'){job.unschedule=clock.schedule(()=>poll(job),50);return;}
      if(typeof raw!=='string'){close();return;}
      if(raw.startsWith('file:')){
        const lease=owner.finishFile(job.id,raw,job.cancelled);
        active=null;
        if(!lease)job.reject(new ImmichError('network'));
        else job.resolve(wrap(lease));
        return;
      }
      if(!raw.startsWith('done:')){close();return;}
      if(job.limit!==null){
        // No successful legacy image body is allowed in file mode.
        if(raw.length>1024){close();return;}
        const v=JSON.parse(raw.slice(5));
        if(!v||typeof v!=='object'||Array.isArray(v)||typeof v.error!=='string'){close();return;}
        const fields=Object.keys(v).sort().join(',');
        if(v.error==='none'){
          if(fields!=='body,error,mime,status'||!Number.isInteger(v.status)||v.status<400||v.status>599||
             v.mime!==''||v.body!==''){close();return;}
        }else if(fields!=='error'||!['limit','response','cancelled','invalid_input','setup','redirect','timeout','tls','network'].includes(v.error)){
          close();return;
        }
      }
      owner.finishWithoutFile(job.id);
      active=null;
      if(job.cancelled)job.reject(new ImmichError('network'));
      else job.resolve(raw.slice(5));
    }catch{close();}
  }
  function start(relative:string,method:string,body:string,maxBytes:number,image:boolean,bridgeId?:string):Promise<Result>{
    return new Promise((resolve,reject)=>{
      if(closed){reject(new ImmichError('network'));return;}
      if(active){close();reject(new ImmichError('network'));return;}
      const id='immich-'+(++sequence);
      try{
        if(!owner.begin(id,image?maxBytes:null)){reject(new ImmichError('network'));return;}
        const job:Job={id,bridgeId,limit:image?maxBytes:null,cancelled:false,deadline:clock.now()+15000,polls:0,unschedule:null,resolve,reject};
        active=job;
        if(module.startRequest(token,id,relative,method,body,maxBytes)!=='none'){close();return;}
        if(!closed&&active===job)job.unschedule=clock.schedule(()=>poll(job),50);
      }catch{close();reject(new ImmichError('network'));}
    });
  }
  // Existing validated metadata transport, used only inside the shared queue.
  // Its bridge never receives an image request and remaps IDs to this owner.
  const metadata=createNativeTransport(server,{
    request:async r=>{
      if(r.origin!==base.origin||!r.path.startsWith(base.pathname+'/')||
        /\/thumbnail(?:\?|$)/.test(r.path))throw new ImmichError('config');
      const value=await start(r.path.slice(base.pathname.length),r.method,r.body,r.maxBytes,false,r.id);
      if(typeof value!=='string'){close();throw new ImmichError('network');}
      return value;
    },
    cancel:id=>active?.bridgeId===id?cancel(active):false,
  });
  const transport:ImmichTransport=async(input,init)=>{
    if(closed)throw new ImmichError('network');
    if(/\/thumbnail(?:\?|$)/.test(input))throw new ImmichError('config');
    const response=await queue.run(true,init.signal,()=>metadata(input,init));
    if(closed||init.signal?.aborted)throw new ImmichError('network');
    return response;
  };
  const client=new ImmichClient(server,'native-session',transport);
  async function image(id:string,quality:ViewerQuality,outerSignal?:AbortSignal):Promise<FileViewerImage>{
    const controller=new AbortController(),signal=controller.signal;
    const abortOuter=()=>controller.abort();
    outerSignal?.addEventListener('abort',abortOuter);
    if(outerSignal?.aborted)abortOuter();
    const timer=setTimeout(abortOuter,15000);
    try{
      const value=await queue.run(true,signal,async()=>{
        if(closed||signal?.aborted)throw new ImmichError('network');
        const abort=()=>{if(active&&active.bridgeId===undefined)cancel(active);};
        signal?.addEventListener('abort',abort);
        let result:Result;
        try{
          if(signal?.aborted)throw new ImmichError('network');
          result=await start('/assets/'+id+'/thumbnail?size='+quality,'GET','',
            (quality==='preview'?6:2)*1024*1024,true);
        }finally{signal?.removeEventListener('abort',abort);}
        if(closed||signal?.aborted){
          if(typeof result!=='string')result.release();
          throw new ImmichError('network');
        }
        if(typeof result!=='string')return result;
        const v=JSON.parse(result);
        if(v.error==='limit'||v.error==='response')throw new ImmichError('response');
        if(v.error!=='none')throw new ImmichError('network');
        if(v.status===401)throw new ImmichError('auth');
        if(v.status===403)throw new ImmichError('permission');
        throw new ImmichError('server');
      });
      // Queue completion pumps another job before this await resumes.
      if(closed||signal?.aborted){value.release();throw new ImmichError('network');}
      return Object.freeze({...value,quality});
    }finally{clearTimeout(timer);outerSignal?.removeEventListener('abort',abortOuter);}
  }
  async function viewerImage(id:string,signal?:AbortSignal,quality:ViewerQuality='preview'):Promise<FileViewerImage>{
    if(typeof id!=='string'||!uuid.test(id))throw new ImmichError('response');
    if(quality!=='preview'&&quality!=='thumbnail')throw new ImmichError('config');
    let value:FileViewerImage;
    try{value=await image(id,quality,signal);}
    catch(e){
      if(quality!=='preview'||closed||signal?.aborted||!(e instanceof ImmichError)||
        (e.kind!=='server'&&e.kind!=='response'))throw e;
      value=await image(id,'thumbnail',signal);
    }
    if(closed||signal?.aborted){value.release();throw new ImmichError('network');}
    return value;
  }
  return {client,viewerImage,close,subscribeInvalidation};
}
