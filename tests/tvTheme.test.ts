// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {tvColors, tvLayout} from '../src/ui/tvTheme.ts';
import {PAGE_SIZE} from '../src/ui/gallery.ts';

function luminance(hex: string) {
  const channels = [1,3,5].map(i => parseInt(hex.slice(i,i+2),16)/255)
    .map(v => v<=0.04045 ? v/12.92 : ((v+0.055)/1.055)**2.4);
  return channels[0]*0.2126+channels[1]*0.7152+channels[2]*0.0722;
}
function contrast(a: string, b: string) {
  const [lo,hi]=[luminance(a),luminance(b)].sort((x,y)=>x-y);
  return (hi+0.05)/(lo+0.05);
}
test('TV text and focus colors meet contrast targets on their intended surfaces', () => {
  for (const background of [tvColors.background,tvColors.surface,tvColors.elevated,tvColors.accentSurface,tvColors.focusSurface,tvColors.imageWell]) {
    assert.ok(contrast(tvColors.text,background)>=4.5);
    assert.ok(contrast(tvColors.muted,background)>=4.5);
    assert.ok(contrast(tvColors.accent,background)>=4.5);
  }
  assert.ok(contrast(tvColors.focus,tvColors.focusSurface)>=3);
  assert.ok(contrast(tvColors.focus,tvColors.background)>=3);
});
test('four TV columns fit the safe gutters and preserve twelve-image pages', () => {
  for (const [w,h] of [[720,480],[960,540],[1280,720],[1920,1080],[3840,2160]]) {
    const l=tvLayout(w,h);
    assert.equal(l.columns,4);
    assert.ok(l.tileWidth*l.columns+l.gap*(l.columns-1)+2*l.gutter<=w);
    assert.ok(l.tileWidth>=140);
    assert.equal(PAGE_SIZE,12);
  }
});
test('compact layout reduces density and decorative artwork on smaller windows', () => {
  const l=tvLayout(640,360);
  assert.equal(l.columns,2);
  assert.ok(l.compact);
  assert.equal(l.showArtwork,false);
  assert.equal(tvLayout(960,540).showArtwork,true);
  assert.equal(tvLayout(1920,1080).compact,false);
  assert.deepEqual(tvLayout(NaN,0),tvLayout(960,540));
});

test('browse toolbars stay pinned at TV sizes with a scrollable fallback for small windows', () => {
  for (const [w,h] of [[900,480],[960,540],[1280,720],[1920,1080],[3840,2160]])
    assert.equal(tvLayout(w,h).pinBrowseControls,true);
  for (const [w,h] of [[899,540],[960,479],[640,360],[720,480]])
    assert.equal(tvLayout(w,h).pinBrowseControls,false);
});

test('setup heading remains pinned on normal TV sizes with a small-window fallback',()=>{
  for (const [w,h] of [[900,480],[960,540],[1280,720],[1920,1080],[3840,2160]])
    assert.equal(tvLayout(w,h).pinSetupHeader,true);
  for (const [w,h] of [[899,540],[960,479],[640,360],[720,480]])
    assert.equal(tvLayout(w,h).pinSetupHeader,false);
});
