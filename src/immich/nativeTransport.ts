// SPDX-License-Identifier: GPL-3.0-only
// Adapter for an explicitly supplied native bridge; no global fetch fallback.
import {ImmichError, normalizeServer, readUrl} from './client.ts';
import type {ImmichTransport} from './client.ts';
import {RequestQueue} from './requestQueue.ts';

export type NativeRequest = {
  id: string; origin: string; path: string; method: 'GET' | 'POST';
  key: string; body: string; maxBytes: number;
};
export type NativeBridge = {
  request: (request: NativeRequest) => Promise<string>;
  cancel: (id: string) => boolean;
};
const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
let sequence = 0;
const uuid = '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}';
function limitFor(path: string, method: string): number {
  if (method === 'POST' && path === '/search/metadata') return 2 * 1024 * 1024;
  if (method !== 'GET') throw new ImmichError('config');
  if (path === '/server/version') return 65536;
  if (path === '/albums' || new RegExp('^/albums/' + uuid + '$').test(path) ||
      /^\/people\?withHidden=false&size=12&page=[1-9][0-9]*$/.test(path)) return 2 * 1024 * 1024;
  if (new RegExp('^/people/' + uuid + '/thumbnail$').test(path) ||
      new RegExp('^/assets/' + uuid + '/thumbnail\\?size=thumbnail$').test(path)) return 2 * 1024 * 1024;
  if (new RegExp('^/assets/' + uuid + '/thumbnail\\?size=preview$').test(path)) return 6 * 1024 * 1024;
  throw new ImmichError('config');
}
function decode(value: unknown, limit: number): Uint8Array {
  if (typeof value !== 'string' || value.length > Math.ceil(limit / 3) * 4 ||
      value.length % 4 !== 0 || !/^[A-Za-z0-9+/]*={0,2}$/.test(value)) throw new ImmichError('response');
  const padding = value.endsWith('==') ? 2 : value.endsWith('=') ? 1 : 0;
  const length = value.length / 4 * 3 - padding;
  if (length > limit || length < 0) throw new ImmichError('response');
  const bytes = new Uint8Array(length);
  for (let i=0, j=0; i<value.length; i+=4) {
    const a=alphabet.indexOf(value[i]), b=alphabet.indexOf(value[i+1]);
    const c=value[i+2]==='='?0:alphabet.indexOf(value[i+2]);
    const d=value[i+3]==='='?0:alphabet.indexOf(value[i+3]);
    const n=(a<<18)|(b<<12)|(c<<6)|d;
    if (j<length) bytes[j++]=n>>>16;
    if (j<length) bytes[j++]=n>>>8;
    if (j<length) bytes[j++]=n;
  }
  return bytes;
}
// Bind to a single API root. The bridge must independently enforce its own
// origin, credential and endpoint policy. Only one request per adapter at once.
export function createNativeTransport(server: string, bridge: NativeBridge): ImmichTransport & {closeQueue:()=>void} {
  const api=normalizeServer(server);
  const base=readUrl(api);
  const queue=new RequestQueue();
  const transport:ImmichTransport = async (input, init) => {
    if (init.redirect!=='error' || init.credentials!=='omit' || !input.startsWith(api+'/'))
      throw new ImmichError('config');
    const url=readUrl(input);
    if (url.origin!==base.origin || url.username || url.password || url.hash)
      throw new ImmichError('config');
    const method=init.method;
    if (method!=='GET' && method!=='POST') throw new ImmichError('config');
    const relative=url.pathname.slice(base.pathname.length)+url.search;
    if (input!==api+relative) throw new ImmichError('config');
    const maxBytes=limitFor(relative,method);
    const headers=new Headers(init.headers);
    const key=headers.get('x-api-key')??'';
    if (!key || key.length>512 || /[^\x21-\x7e]/.test(key)) throw new ImmichError('config');
    let body='';
    if (method==='POST') {
      if (headers.get('content-type')!=='application/json' || typeof init.body!=='string' ||
          init.body.length>16384) throw new ImmichError('config');
      body=init.body;
    } else if (init.body!=null) throw new ImmichError('config');
    const foreground=!(/\/thumbnail$/.test(relative)||relative.endsWith('?size=thumbnail'));
    return queue.run(foreground,init.signal,async()=>{
      const id='immich-'+String(++sequence);
      const cancel=()=>{try {bridge.cancel(id);} catch {}};
      try {
        init.signal?.addEventListener('abort',cancel);
        if (init.signal?.aborted) throw new ImmichError('network');
        const raw=await bridge.request({id,origin:base.origin,path:url.pathname+url.search,method,key,body,maxBytes});
        if (init.signal?.aborted) throw new ImmichError('network');
        if (typeof raw!=='string' || raw.length>Math.ceil(maxBytes/3)*4+1024) throw new ImmichError('response');
        const envelope=JSON.parse(raw);
        if (!envelope || typeof envelope!=='object') throw new ImmichError('response');
        if (envelope.error==='limit') throw new ImmichError('response');
        if (envelope.error!=='none') throw new ImmichError('network');
        const status=envelope.status;
        if (!Number.isInteger(status) || status<200 || status>599 || (status>=300 && status<400))
          throw new ImmichError('response');
        if (status>=400) return new Response(null,{status});
        const mime=envelope.mime;
        if (!['application/json','image/jpeg','image/png','image/webp'].includes(mime))
          throw new ImmichError('response');
        const bytes=decode(envelope.body,maxBytes);
        return new Response(bytes,{status,headers:{'Content-Type':mime,'Content-Length':String(bytes.length)}});
      } catch (error) {
        if (error instanceof ImmichError) throw error;
        throw new ImmichError('network');
      } finally {
        init.signal?.removeEventListener('abort',cancel);
      }
    });
  };
  return Object.assign(transport,{closeQueue:()=>queue.close()});
}
