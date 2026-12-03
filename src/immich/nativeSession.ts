// SPDX-License-Identifier: GPL-3.0-only
import {ImmichError, normalizeServer, readUrl} from './client.ts';
import {createNativeTransport} from './nativeTransport.ts';
import type {ImmichTransport} from './client.ts';

export type SessionModule = {
  openSession(origin:string,apiPrefix:string,key:string):string;
  request(session:string,id:string,relative:string,method:string,body:string,maxBytes:number):Promise<string>;
  cancel(session:string,id:string):boolean;
  closeSession(session:string):boolean;
};
export function createNativeSession(server:string,key:string,module:SessionModule):{
  transport:ImmichTransport; close:()=>void;
}{
  const api=normalizeServer(server);
  const base=readUrl(api);
  let token=module.openSession(base.origin,base.pathname,key.trim());
  if(!token)throw new ImmichError('config');
  const transport=createNativeTransport(server,{
    request:async r=>{
      if(!token||r.origin!==base.origin||!r.path.startsWith(base.pathname+'/'))
        throw new ImmichError('network');
      const current=token;
      const raw=await module.request(current,r.id,r.path.slice(base.pathname.length),r.method,r.body,r.maxBytes);
      if(token!==current)throw new ImmichError('network');
      return raw;
    },
    cancel:id=>!!token&&module.cancel(token,id),
  });
  return {transport,close:()=>{
    const current=token;
    token='';
    if(current)module.closeSession(current);
  }};
}
