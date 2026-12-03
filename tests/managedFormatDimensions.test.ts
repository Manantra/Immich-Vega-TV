// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {validDisplaySize} from './managedFormatDimensions.ts';
test('format probe allows source-size or sufficient aspect-preserving downsampling',()=>{
  for(const [w,h] of [[1920,1080],[1200,675],[1280,720],[640,360]])
    assert.equal(validDisplaySize(w,h,1920,1080),true);
  assert.equal(validDisplaySize(1024,1024,1024,1024),true);
});
test('format probe rejects missing, tiny, distorted or oversized dimensions',()=>{
  for(const [w,h] of [[undefined,675],[0,0],[320,180],[1200,600],[1921,1080],[1200.5,675],[Infinity,675]])
    assert.equal(validDisplaySize(w,h,1920,1080),false);
});
