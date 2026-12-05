// SPDX-License-Identifier: GPL-3.0-only
// Test-only adapter: logical HTTPS fixture origin -> fixed loopback HTTP.
// Never import this into src or package it with the Vega app.
import {request} from 'node:http';
import type {ImmichTransport, SecureRequestInit} from '../../src/immich/client.ts';

export const fixtureOrigin='https://immich-contract.invalid';
const prefix=fixtureOrigin+'/api';
const uuid='[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}';
const imageRoute=new RegExp('^/assets/'+uuid+'/thumbnail\\?size=(thumbnail|preview)$');
const personImageRoute=new RegExp('^/people/'+uuid+'/thumbnail$');
const MAX=8*1024*1024;

export function fixtureRoute(input:string, init:SecureRequestInit, key:string) {
  if(!input.startsWith(prefix+'/') || init.redirect!=='error' || init.credentials!=='omit')
    throw new Error('fixture policy');
  const route=input.slice(prefix.length);
  const headers=new Headers(init.headers);
  if(headers.get('x-api-key')!==key || !key || /[^\x21-\x7e]/.test(key))
    throw new Error('fixture key');
  const post=init.method==='POST' && route==='/search/metadata';
  const get=init.method==='GET' && (route==='/server/version'||route==='/albums'||
    route==='/people?withHidden=false&size=12&page=1'||imageRoute.test(route)||personImageRoute.test(route));
  if(!post&&!get)throw new Error('fixture route');
  const names=[...headers.keys()].sort().join(',');
  if(post) {
    if(names!=='content-type,x-api-key'||headers.get('content-type')!=='application/json'||
       typeof init.body!=='string'||init.body.length>16384)throw new Error('fixture search body');
    const body=JSON.parse(init.body);
    if(!body || !body.filter || ![12,50].includes(body.size) ||
       body.orderBy?.field!=='fileCreatedAt'||body.orderBy?.direction!=='desc')
      throw new Error('fixture search shape');
  } else if(names!=='x-api-key'||init.body!=null)throw new Error('fixture GET body');
  return {path:'/api'+route,method:post?'POST':'GET',
    headers:post?{'x-api-key':key,'Content-Type':'application/json'}:{'x-api-key':key},
    body:post?init.body as string:undefined};
}

export function fixtureTransport(key:string):ImmichTransport {
  return async(input,init)=>{
    const checked=fixtureRoute(input,init,key);
    if(init.signal?.aborted)throw new Error('fixture aborted');
    return await new Promise<Response>((resolve,reject)=>{
      // Node's direct HTTP client does not follow redirects or use fetch cookies.
      const req=request({hostname:'127.0.0.1',port:18283,agent:false,
        path:checked.path,method:checked.method,headers:checked.headers,
        signal:init.signal??undefined,timeout:14000},res=>{
        const status=res.statusCode??0;
        if(status<200||status>599||(status>=300&&status<400)){
          res.destroy();req.destroy();reject(new Error('fixture status'));return;
        }
        const chunks:Buffer[]=[];let total=0;
        res.on('data',(chunk:Buffer)=>{
          total+=chunk.length;
          if(total>MAX){res.destroy();req.destroy();reject(new Error('fixture body limit'));}
          else chunks.push(chunk);
        });
        res.on('error',reject);
        res.on('aborted',()=>reject(new Error('fixture aborted response')));
        res.on('end',()=>{
          const mime=res.headers['content-type'];
          try {
            resolve(new Response(status===204||status===205?null:Buffer.concat(chunks),
              {status,headers:typeof mime==='string'?{'content-type':mime}:{}}));
          } catch {reject(new Error('fixture response'));}
        });
      });
      req.on('error',reject);
      req.on('timeout',()=>req.destroy(new Error('fixture timeout')));
      req.end(checked.body);
    });
  };
}
