// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {ImmichClient} from '../src/immich/client.ts';
import {demoFetch,DEMO_VIDEO_ID} from '../src/immich/demo.ts';
import {demoVideoSource,mayBrowseVideos,DEMO_VIDEO_URI,formatTime,seekTarget} from '../src/ui/video.ts';
test('video search is paginated, visible-only and filters photos',async()=>{
  const client=new ImmichClient('https://example.test','dummy',async(input,init)=>{
    assert.equal(input,'https://example.test/api/search/metadata');
    assert.deepEqual(JSON.parse(String(init?.body)),{visibility:'timeline',type:'VIDEO',page:2,size:12});
    return Response.json({assets:{items:[{id:DEMO_VIDEO_ID,type:'VIDEO',originalFileName:'test.mp4',duration:'00:00:20.000'},{type:'IMAGE'}],nextPage:'3'}});
  });
  assert.deepEqual(await client.libraryVideos(2),{videos:[{id:DEMO_VIDEO_ID,type:'VIDEO',originalFileName:'test.mp4',duration:'00:00:20.000'}],nextPage:3});
});
test('demo video is discoverable without network',async()=>{
  const client=new ImmichClient('https://demo.invalid','demo-only',demoFetch);
  const result=await client.libraryVideos();
  assert.equal(result.videos.length,1);
  assert.equal(result.videos[0].id,DEMO_VIDEO_ID);
  assert.equal(result.nextPage,null);
  assert.equal((await client.libraryPhotos()).photos.length,2);
});
test('Immich playback endpoint contains no credentials',()=>{
  const client=new ImmichClient('https://example.test','dummy-secret');
  assert.equal(client.videoPlaybackUrl(DEMO_VIDEO_ID),'https://example.test/api/assets/'+DEMO_VIDEO_ID+'/video/playback');
  assert.throws(()=>client.videoPlaybackUrl('../private'));
});
test('native player gate permits only the known local demo',()=>{
  assert.equal(demoVideoSource(true,DEMO_VIDEO_ID,DEMO_VIDEO_ID),DEMO_VIDEO_URI);
  assert.equal(demoVideoSource(false,DEMO_VIDEO_ID,DEMO_VIDEO_ID),null);
  assert.equal(demoVideoSource(true,'other',DEMO_VIDEO_ID),null);
});
test('seek clamps positions and rejects invalid durations',()=>{
  assert.equal(seekTarget(3,20,-10),0);
  assert.equal(seekTarget(15,20,10),20);
  assert.equal(seekTarget(2,20,10),12);
  assert.equal(seekTarget(2,NaN,10),null);
});
test('time formatting handles unknown values and long videos',()=>{
  assert.equal(formatTime(NaN),'--:--');
  assert.equal(formatTime(65.8),'01:05');
  assert.equal(formatTime(3661),'1:01:01');
});

test('private video metadata navigation stays gated while the demo remains accessible',()=>{
  assert.equal(mayBrowseVideos(false),false);
  assert.equal(mayBrowseVideos(true),true);
});
