// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {viewerPresentation} from '../src/ui/viewerPresentation.ts';
test('explicit fullscreen entry requires ready foreground viewer',()=>{
  assert.equal(viewerPresentation(false,'enter'),false);
  assert.equal(viewerPresentation(false,'enter',false),false);
  assert.equal(viewerPresentation(false,'enter',true),true);
  assert.equal(viewerPresentation(true,'enter',true),true);
});
test('reveal, exit, background and load failure restore controls',()=>{
  for(const event of ['reveal','leave','background','failed'] as const){
    assert.equal(viewerPresentation(true,event),false);
    assert.equal(viewerPresentation(false,event),false);
  }
});
