// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {checkServer, setupExamples, validSetupKey, mayConnect, mayEditSetup, SETUP_READ_PERMISSIONS} from '../src/ui/serverSetup.ts';
import {normalizeServer} from '../src/immich/client.ts';

test('local address check agrees with the existing API normalizer on admitted syntax',()=>{
  for(const url of [
    'https://photos.example.test',' https://photos.example.test:8443/sub/api/ ',
    'https://photos.example.test/immich','https://[2001:db8::1]:8443/photos',
    'https://192.0.2.1','HTTPS://photos.example.test/api',
  ])assert.deepEqual(checkServer(url),{kind:'ready',api:normalizeServer(url)});
});
test('examples are reserved non-production hosts with distinct local feedback',()=>{
  assert.deepEqual(checkServer(setupExamples.secure),{kind:'ready',api:'https://photos.example.test/immich/api'});
  assert.deepEqual(checkServer(setupExamples.insecure),{kind:'https'});
  assert.deepEqual(checkServer(setupExamples.extra),{kind:'format'});
});
test('ambiguous and disallowed address forms fail without echoing raw input',()=>{
  const values=['','  ','photos.example.test','https:///example.test','https://user:password@example.test',
    'https://example.test?','https://example.test#','https://example.test/a%2fb','https://example.test/a/../b',
    'https://example.test/a//b','https://example.test/./b','https://example.test\\other.test',
    'https://ex\nample.test','https://example.test:65536','https://example.test/'+ 'x'.repeat(1024),
    'https://example.test/'+ 'x'.repeat(3072)];
  for(const value of values){
    const checked=checkServer(value);
    assert.notEqual(checked.kind,'ready',value);
    assert.deepEqual(Object.keys(checked),['kind']);
  }
  assert.equal(checkServer('http://example.test').kind,'https');
  assert.equal(checkServer('https://example.test/path/../other').kind,'path');
});
test('local key check matches printable native key constraints',()=>{
  for(const key of ['example-key','  test-key  ','a'.repeat(512)])assert.equal(validSetupKey(key),true);
  for(const key of ['','   ','two words','line\nbreak','ümlaut','a'.repeat(513)])assert.equal(validSetupKey(key),false);
});
test('connection admission remains fail closed and requires valid inputs and foreground',()=>{
  const server=setupExamples.secure,key='test-only';
  assert.equal(mayConnect(false,true,false,server,key),false);
  assert.equal(mayConnect(true,false,false,server,key),false);
  assert.equal(mayConnect(true,true,true,server,key),false);
  assert.equal(mayConnect(true,true,false,setupExamples.insecure,key),false);
  assert.equal(mayConnect(true,true,false,server,''),false);
  assert.equal(mayConnect(true,true,false,server,key),true);
});

test('setup guidance lists exactly the four reviewed read permissions',()=>{
  assert.deepEqual([...SETUP_READ_PERMISSIONS],['album.read','asset.read','asset.view','person.read']);
});

test('discarded setup callbacks and inactive input cannot restore a session draft',()=>{
  assert.equal(mayEditSetup(true,true,false,5,5),true);
  assert.equal(mayEditSetup(true,true,false,4,5),false);
  assert.equal(mayEditSetup(false,true,false,5,5),false);
  assert.equal(mayEditSetup(true,false,false,5,5),false);
  assert.equal(mayEditSetup(true,true,true,5,5),false);
});
