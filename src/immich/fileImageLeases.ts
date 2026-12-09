// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only: ownership bookkeeping for bounded native image stores.
// Not a network adapter. No caller-supplied paths or native filesystem access.
import {ImmichError} from './client.ts';

export type ReleaseResult = 'released'|'deferred'|'inactive'|'failed';
export type FileImageLease = Readonly<{
  uri:string; mime:'image/png'|'image/jpeg'|'image/webp'; byteLength:number;
  release:()=>ReleaseResult;
}>;
type NativeOwner = {
  releaseImage:(token:string,id:string)=>boolean;
  closeSession:(token:string)=>boolean;
};
type Active = {id:string; limit:number|null};
type Owned = {id:string; released:boolean; bytes:number};
export type FileLeaseProfile='legacy-viewer'|'scoped-viewer'|'scoped-gallery';
export const GALLERY_FILE_BYTES=512*1024;
export const GALLERY_PAGE_BYTES=4*1024*1024;
const profiles={
  'legacy-viewer':{root:'/tmp/immich-probe-store-v1/',directory:/^immich-probe-[A-Za-z0-9]{6}(?![\s\S])/,count:2},
  'scoped-viewer':{root:'/tmp/immich-scoped-probe-v1/viewer/',directory:/^immich-probe-[A-Za-z0-9]{6}(?![\s\S])/,count:2},
  'scoped-gallery':{root:'/tmp/immich-scoped-probe-v1/gallery/',directory:/^gallery-page-[A-Za-z0-9]{6}(?![\s\S])/,count:12},
} as const;
const extensions={'image/png':'.png','image/jpeg':'.jpg','image/webp':'.webp'} as const;

export class FileImageLeases {
  private active:Active|null=null;
  private leases=new Map<string,Owned>();
  private last=0;
  private directory='';
  private token:string;
  private clean:boolean|undefined;
  constructor(token:string,private readonly native:NativeOwner,private profile:FileLeaseProfile='legacy-viewer',private readonly rootKind:'diagnostic'|'production'='diagnostic'){
    if(typeof token!=='string'||!token||!Object.prototype.hasOwnProperty.call(profiles,profile)||
       (rootKind!=='diagnostic'&&rootKind!=='production')||(rootKind==='production'&&profile==='legacy-viewer'))throw new ImmichError('config');
    this.token=token;
  }
  // Remaining compressed bytes. Released-but-not-yet-removed leases
  // still count until the native worker has joined and removal succeeds.
  imageLimit(requested:number):number{
    if(!this.token)throw new ImmichError('network');
    if(this.profile!=='scoped-gallery')return requested;
    const used=[...this.leases.values()].reduce((sum,lease)=>sum+lease.bytes,0);
    return Math.min(requested,GALLERY_FILE_BYTES,GALLERY_PAGE_BYTES-used);
  }
  // Native switching owns final teardown of the old scope. Never change
  // profile or forget ownership until that switch has succeeded.
  switchProfile(next:'scoped-gallery'|'scoped-viewer',transition:()=>boolean):boolean{
    if(!this.token||this.active||this.profile==='legacy-viewer'||
       (next!=='scoped-gallery'&&next!=='scoped-viewer')||next===this.profile)return false;
    try{
      if(!transition()){this.close();return false;}
      this.leases.clear();this.directory='';this.profile=next;return true;
    }catch{this.close();return false;}
  }
  // Reserve before EVERY native start, including metadata. The caller must
  // call finish only after a native terminal result has joined the worker.
  // false means local capacity is unavailable; do not start a native request.
  begin(id:string,limit:number|null):boolean{
    if(!this.token)throw new ImmichError('network');
    if(this.active)throw new ImmichError('network');
    if(typeof id!=='string')throw new ImmichError('config');
    const serial=Number(id.slice(7));
    if(!/^immich-[1-9][0-9]*(?![\s\S])/.test(id)||!Number.isSafeInteger(serial)||serial<=this.last||
       (limit!==null&&(this.profile==='scoped-gallery'?
         !Number.isSafeInteger(limit)||limit<1||limit>GALLERY_FILE_BYTES:
         limit!==2*1024*1024&&limit!==6*1024*1024)))throw new ImmichError('config');
    if(limit!==null&&(this.leases.size>=profiles[this.profile].count||limit>this.imageLimit(limit)))return false;
    this.last=serial;
    this.active={id,limit};
    return true;
  }
  // For a rejected native start, caller must prove no worker was admitted;
  // uncertain start/terminal state instead requires closing the owner.
  finishWithoutFile(id:string):void{
    this.expect(id);
    this.active=null;
    this.flush();
    if(!this.token)throw new ImmichError('network');
  }
  // A file terminal is valid only for the reserved image job. Keep the
  // capability private until cancellation and deferred releases are resolved.
  finishFile(id:string,raw:string,cancelled=false):FileImageLease|null{
    const job=this.expect(id);
    try{
      if(job.limit===null||typeof raw!=='string'||raw.length>512||!raw.startsWith('file:'))throw Error();
      const v=JSON.parse(raw.slice(5));
      const {root:diagnosticRoot,directory,count}=profiles[this.profile];
      const root=this.rootKind==='production'
        ?'/tmp/immich-image-store-v1/'+(this.profile==='scoped-gallery'?'gallery/':'viewer/')
        :diagnosticRoot;
      if(!v||typeof v!=='object'||Array.isArray(v)||
        Object.keys(v).sort().join(',')!=='byteLength,mime,path,sha256,status'||
        !Number.isInteger(v.status)||v.status<200||v.status>=300||v.status===204||v.status===205||
        typeof v.mime!=='string'||!Object.prototype.hasOwnProperty.call(extensions,v.mime)||
        !Number.isSafeInteger(v.byteLength)||v.byteLength<1||v.byteLength>job.limit||
        typeof v.sha256!=='string'||!/^[a-f0-9]{64}(?![\s\S])/.test(v.sha256)||
        typeof v.path!=='string'||!v.path.startsWith(root))throw Error();
      const mime=v.mime as keyof typeof extensions;
      const relative=v.path.slice(root.length);
      const dir=relative.slice(0,relative.indexOf('/'));
      const name=this.profile==='scoped-gallery'?'thumb-'+id.slice(7):id;
      if(!directory.test(dir)||
        relative!==dir+'/'+name+extensions[mime]||
        (this.directory&&this.directory!==dir)||this.leases.size>=count)throw Error();
      this.directory=dir;
      const owned:Owned={id,released:cancelled,bytes:v.byteLength};
      this.leases.set(id,owned);
      this.active=null;
      this.flush();
      if(!this.token)throw new ImmichError('network');
      if(cancelled)return null;
      return Object.freeze({uri:'file://'+v.path,mime,byteLength:v.byteLength,
        release:()=>this.release(owned)});
    }catch{
      this.close();
      throw new ImmichError('network');
    }
  }
  private expect(id:string):Active{
    if(!this.token||!this.active||this.active.id!==id){
      this.close();
      throw new ImmichError('network');
    }
    return this.active;
  }
  private release(owned:Owned):ReleaseResult{
    if(this.leases.get(owned.id)!==owned||owned.released)return 'inactive';
    owned.released=true;
    if(this.active)return 'deferred';
    this.flush();
    return this.token?'released':'failed';
  }
  private flush():void{
    if(this.active||!this.token)return;
    for(const [id,lease] of this.leases){
      if(!lease.released)continue;
      try{
        if(!this.native.releaseImage(this.token,id)){this.close();return;}
      }catch{this.close();return;}
      this.leases.delete(id);
    }
  }
  // Invalidate all JS capabilities first. Report native cleanup failure,
  // rather than treating an uncertain native session as safe to reuse.
  close():boolean{
    const token=this.token;
    if(!token)return this.clean===true;
    this.token='';this.active=null;this.leases.clear();this.clean=false;
    try{this.clean=this.native.closeSession(token)===true;}catch{}
    return this.clean;
  }
}
