// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {shuffledSlides,nextSlide} from '../src/ui/slideshow.ts';
test('shuffle anchors selected image and visits each loaded index exactly once',()=>{
  for(const count of [2,3,12,18,100])for(const start of [0,Math.floor(count/2),count-1]){
    for(const sample of [0,.25,.5,.999999]){
      const order=shuffledSlides(count,start,()=>sample);
      assert.equal(order[0],start);
      assert.deepEqual([...order].sort((a,b)=>a-b),Array.from({length:count},(_,i)=>i));
      for(let i=0;i<count-1;i++)assert.equal(nextSlide(order[i],count,order,false),order[i+1]);
      assert.equal(nextSlide(order[count-1],count,order,false),null);
      assert.equal(nextSlide(order[count-1],count,order,true),start);
    }
  }
});
test('sequential mode retains wrap default and stops at the last loaded photo without repeat',()=>{
  assert.equal(nextSlide(0,3,null,true),1);
  assert.equal(nextSlide(2,3,null,true),0);
  assert.equal(nextSlide(2,3,null,false),null);
  assert.equal(nextSlide(1,3,null,false),2);
});
test('empty, single and invalid orders cannot schedule a self-advance',()=>{
  assert.deepEqual(shuffledSlides(1,0),[0]);
  for(const [count,start] of [[0,0],[3,-1],[3,3],[NaN,0],[3,.5]])assert.deepEqual(shuffledSlides(count,start),[]);
  assert.throws(()=>shuffledSlides(3,0,()=>1),RangeError);
  assert.equal(nextSlide(0,1,null,true),null);
  assert.equal(nextSlide(0,0,[],true),null);
  assert.equal(nextSlide(-1,3,null,true),null);
  assert.equal(nextSlide(0,3,[1,2],true),null);
  assert.equal(nextSlide(0,3,[1,2,2],true),null);
  assert.equal(nextSlide(0,3,[0,0,2],true),null);
  assert.equal(nextSlide(0,3,[0,99,2],true),null);
});
