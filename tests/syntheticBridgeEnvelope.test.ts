// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {makeSyntheticEnvelope,checkSyntheticEnvelope} from './syntheticBridgeEnvelope.ts';
test('fixed synthetic bridge envelope has the same body length as the prior PNG control',()=>{
  const value=makeSyntheticEnvelope();
  assert.ok(checkSyntheticEnvelope(value));
  const parsed=JSON.parse(value);
  assert.equal(parsed.body.length,4196080);
  assert.equal(Buffer.from(parsed.body,'base64').length,3147060);
  assert.equal(parsed.mime,'image/png');
});
test('synthetic envelope verifier rejects incorrect length, type and content',()=>{
  const value=makeSyntheticEnvelope();
  for(const bad of [null,12,value.slice(1),value+'x',value.replace('QUJD','AUJD'),value.replace('image/png','image/jpg')])
    assert.equal(checkSyntheticEnvelope(bad),false);
});
