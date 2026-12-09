// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {fixtureOrigin,fixtureRoute,fixtureTransport} from './immich-hosted/client-transport.ts';
import type {SecureRequestInit} from '../src/immich/client.ts';

const key='dummy-only';
const init:SecureRequestInit={method:'GET',headers:{'x-api-key':key},redirect:'error',credentials:'omit'};
const api=fixtureOrigin+'/api';
test('fixture route maps only exact test origin and known reads',()=>{
  assert.equal(fixtureRoute(api+'/albums',init,key).path,'/api/albums');
  for(const path of ['/admin/users','/api-keys','/assets','/people?withHidden=true',
                    '/assets/11111111-1111-4111-8111-111111111111/thumbnail?size=original',
                    '/albums?unexpected=1'])
    assert.throws(()=>fixtureRoute(api+path,init,key));
  for(const url of ['https://other.invalid/api/albums',fixtureOrigin+'.other.invalid/api/albums',
                    'http://127.0.0.1:18283/api/albums',api+'/../albums'])
    assert.throws(()=>fixtureRoute(url,init,key));
});
test('fixture admits only exact person thumbnail reads',()=>{
  const person='/people/11111111-1111-4111-8111-111111111111';
  assert.equal(fixtureRoute(api+person+'/thumbnail',init,key).path,'/api'+person+'/thumbnail');
  for(const path of [person,person+'/thumbnail?size=original',person+'/thumbnail/extra','/people/not-a-uuid/thumbnail','/faces'])
    assert.throws(()=>fixtureRoute(api+path,init,key));
  assert.throws(()=>fixtureRoute(api+person+'/thumbnail',{...init,method:'PUT'},key));
});
test('fixture rejects unsafe methods, headers, keys and transport options',()=>{
  for(const invalid of [{...init,method:'DELETE'},{...init,method:'PUT'},
      {...init,headers:{'x-api-key':'other'}},{...init,headers:{'x-api-key':key,cookie:'x'}},
      {...init,redirect:'follow'},{...init,credentials:'include'},{...init,body:'bad'}])
    assert.throws(()=>fixtureRoute(api+'/albums',invalid as SecureRequestInit,key));
});
test('fixture accepts only app-shaped POST search',()=>{
  const search:SecureRequestInit={...init,method:'POST',
    headers:{'x-api-key':key,'content-type':'application/json'},
    body:JSON.stringify({filter:{type:{eq:'IMAGE'}},size:50,orderBy:{field:'fileCreatedAt',direction:'desc'}})};
  assert.equal(fixtureRoute(api+'/search/metadata',search,key).method,'POST');
  assert.throws(()=>fixtureRoute(api+'/albums',search,key));
  assert.throws(()=>fixtureRoute(api+'/search/metadata',{...search,body:'{}'},key));
});
test('aborted fixture request is refused before contacting loopback',async()=>{
  const controller=new AbortController();controller.abort();
  await assert.rejects(fixtureTransport(key)(api+'/albums',{...init,signal:controller.signal}));
});
