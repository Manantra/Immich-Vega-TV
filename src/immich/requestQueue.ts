// SPDX-License-Identifier: GPL-3.0-only
import {ImmichError} from './client.ts';

type Waiting = {foreground:boolean; start:()=>void; reject:()=>void};
// Bounded, single-worker scheduling. A cancelled active worker must settle
// before the next request can enter the native module.
export class RequestQueue {
  private active=false;
  private closed=false;
  private waiting:Waiting[]=[];
  run<T>(foreground:boolean, signal:AbortSignal|null|undefined, work:()=>Promise<T>):Promise<T> {
    return new Promise<T>((resolve,reject)=>{
      if(this.closed||signal?.aborted||this.waiting.length>=8) {
        reject(new ImmichError('network'));return;
      }
      const remove=()=>signal?.removeEventListener('abort',abort);
      const entry:Waiting={
        foreground,
        reject:()=>{remove();reject(new ImmichError('network'));},
        start:()=>{
          remove();
          if(this.closed||signal?.aborted){entry.reject();this.pump();return;}
          this.active=true;
          const finish=()=>{this.active=false;this.pump();};
          try{
            void work().then(value=>{finish();resolve(value);},error=>{finish();reject(error);});
          }catch(error){finish();reject(error);}
        },
      };
      const abort=()=>{
        const index=this.waiting.indexOf(entry);
        if(index!==-1){this.waiting.splice(index,1);entry.reject();}
      };
      this.waiting.push(entry);
      signal?.addEventListener('abort',abort);
      if(signal?.aborted)abort();
      this.pump();
    });
  }
  close():void {
    this.closed=true;
    const pending=this.waiting.splice(0);
    for(const entry of pending)entry.reject();
  }
  private pump():void{
    if(this.closed||this.active||!this.waiting.length)return;
    const priority=this.waiting.findIndex(entry=>entry.foreground);
    this.waiting.splice(priority<0?0:priority,1)[0].start();
  }
}
