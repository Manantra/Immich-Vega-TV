// SPDX-License-Identifier: GPL-3.0-only
// Evaluation adapter: Promise-free native control, existing JS request queue.
import {ImmichClient, ImmichError, normalizeServer, readUrl} from './client.ts';
import {createNativeTransport} from './nativeTransport.ts';
import type {SplitImageEnvelope} from './nativeTransport.ts';
import type {ImmichTransport, ImmichEncodedImageTransport, SecureRequestInit} from './client.ts';

export type ManagedSessionModule = {
  openSession(origin:string,apiPrefix:string,key:string):string;
  startRequest(session:string,id:string,relative:string,method:string,body:string,maxBytes:number):string;
  // "pending" or "done:" followed by the existing JSON response envelope.
  // Any other value means the native slot state is uncertain.
  takeRequest(session:string,id:string):string;
  // Optional evaluation contract: image: + small JSON metadata, then
  // a single body read with the same token and request ID.
  takeImageBody?(session:string,id:string):string;
  cancel(session:string,id:string):boolean;
  closeSession(session:string):boolean;
};
export type PollClock = {
  now:()=>number;
  schedule:(callback:()=>void,delayMs:number)=>()=>void;
};
const realClock:PollClock={
  // Vega SDK types expose Date, not the browser performance global.
  // The independent poll-count cap also bounds a backward clock jump.
  now:()=>Date.now(),
  schedule:(callback,ms)=>{
    const timer=setTimeout(callback,ms);
    return ()=>clearTimeout(timer);
  },
};
const pollMs=50, deadlineMs=15000, maxPolls=300;
type Active={
  token:string; id:string; cancelled:boolean; deadline:number; polls:number;
  image:boolean; maxBytes:number;
  unschedule:(()=>void)|null; resolve:(value:string|SplitImageEnvelope)=>void; reject:(reason:ImmichError)=>void;
};

export function createManagedSession(server:string,key:string,module:ManagedSessionModule,clock:PollClock=realClock,
    options:{encodedImages?:boolean;splitImages?:boolean}={}):{
  transport:ImmichTransport;client:ImmichClient;close:()=>void;
}{
  if(options.splitImages&&(!options.encodedImages||typeof module.takeImageBody!=='function'))throw new ImmichError('config');
  const api=normalizeServer(server);
  const base=readUrl(api);
  let token:string;
  try{token=module.openSession(base.origin,base.pathname,key.trim());}
  catch{throw new ImmichError('config');}
  if(typeof token!=='string'||!token)throw new ImmichError('config');
  let active:Active|null=null;

  // Clear JS ownership before calling native. A failed native close never
  // reopens this adapter, and queued work must not enter an uncertain slot.
  function close(){
    const current=token;
    token='';
    nativeTransport.closeQueue();
    const job=active;
    active=null;
    if(job){
      job.unschedule?.();
      job.unschedule=null;
      job.reject(new ImmichError('network'));
    }
    if(current){try{module.closeSession(current);}catch{}}
  }
  function owns(job:Active){return active===job&&token===job.token;}
  function poll(job:Active){
    if(!owns(job))return;
    job.unschedule=null;
    try{
      if(++job.polls>maxPolls||clock.now()>=job.deadline){close();return;}
      const raw=module.takeRequest(job.token,job.id);
      if(!owns(job))return;
      if(raw==='pending'){
        job.unschedule=clock.schedule(()=>poll(job),pollMs);
        return;
      }
      if(options.splitImages&&typeof raw==='string'&&raw.startsWith('image:')){
        if(job.cancelled||!job.image||raw.length>256){close();return;}
        const metadata=JSON.parse(raw.slice(6));
        if(!metadata||!Number.isInteger(metadata.status)||metadata.status<200||metadata.status>=300||
          metadata.status===204||metadata.status===205||
          !['image/png','image/jpeg','image/webp'].includes(metadata.mime)||
          !Number.isSafeInteger(metadata.byteLength)||metadata.byteLength<1||metadata.byteLength>job.maxBytes){
          close();return;
        }
        // No await or queue release between metadata and one-shot body.
        const body=module.takeImageBody!(job.token,job.id);
        if(!owns(job))return;
        if(job.cancelled||typeof body!=='string'||body.length!==Math.ceil(metadata.byteLength/3)*4){
          close();return;
        }
        active=null;
        job.resolve({error:'none',status:metadata.status,mime:metadata.mime,byteLength:metadata.byteLength,body});
        return;
      }
      if(typeof raw!=='string'||!raw.startsWith('done:')){close();return;}
      if(options.splitImages&&job.image&&raw.length>1024){close();return;}
      // Only a native terminal result releases the single slot. The existing
      // transport validates the envelope, MIME, status and byte limit.
      active=null;
      if(job.cancelled)job.reject(new ImmichError('network'));
      else job.resolve(raw.slice(5));
    }catch{close();}
  }

  const nativeTransport=createNativeTransport(server,{
    request:r=>new Promise<string|SplitImageEnvelope>((resolve,reject)=>{
      if(!token||r.origin!==base.origin||!r.path.startsWith(base.pathname+'/')){
        reject(new ImmichError('network'));return;
      }
      if(active){close();reject(new ImmichError('network'));return;}
      const job:Active={
        token,id:r.id,cancelled:false,deadline:clock.now()+deadlineMs,polls:0,
        image:r.method==='GET'&&(/\/thumbnail$/.test(r.path)||/\/thumbnail\?size=(thumbnail|preview)$/.test(r.path)),maxBytes:r.maxBytes,
        unschedule:null,resolve,reject,
      };
      active=job;
      try{
        const result=module.startRequest(job.token,job.id,r.path.slice(base.pathname.length),
          r.method,r.body,r.maxBytes);
        if(!owns(job))return;
        if(result!=='none'){close();return;}
        job.unschedule=clock.schedule(()=>poll(job),pollMs);
      }catch{close();}
    }),
    cancel:id=>{
      const job=active;
      if(!job||job.id!==id||!owns(job))return false;
      if(job.cancelled)return true;
      job.cancelled=true;
      try{
        if(module.cancel(job.token,id))return true;
      }catch{}
      close();
      return false;
    },
  },{splitImages:options.splitImages});
  function guard<T>(send:(input:string,init:SecureRequestInit)=>Promise<T>){
    return async(input:string,init:SecureRequestInit):Promise<T>=>{
      const current=token;
      if(!current)throw new ImmichError('network');
      const response=await send(input,init);
      // A terminal result can have released its slot before JS resumes.
      if(token!==current||init.signal?.aborted)throw new ImmichError('network');
      return response;
    };
  }
  const transport:ImmichTransport=guard(nativeTransport);
  const encodedImage:ImmichEncodedImageTransport=guard(nativeTransport.encodedImage);
  const client=new ImmichClient(server,'native-session',transport,options.encodedImages?encodedImage:undefined);
  return {transport,client,close};
}
