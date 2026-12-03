// SPDX-License-Identifier: GPL-3.0-only
// Integration diagnostic using the real ImmichClient, no production account.
import React,{useState,useRef} from 'react';
import {Image,Pressable,Text,View} from 'react-native';
import {ImmichClient} from './immich-app/immich/client';
import {createNativeTransport} from './immich-app/immich/nativeTransport';
const origin='https://127.0.0.1:18786';
const key='immich-vega-synthetic-network-test';
const photo='12345678-1234-4234-8234-123456789002';
export default function App(){
  const [lines,setLines]=useState(['READY']);
  const [uri,setUri]=useState('');
  const [busy,setBusy]=useState(false);
  const running=useRef(false);
  const report=(line:string)=>{
    console.info('IMMICH_NATIVE_FIXTURE',line);
    setLines(old=>[...old,line]);
  };
  const run=async()=>{
    if(running.current)return;
    running.current=true;setBusy(true);setLines([]);setUri('');
    try{
      const probe=(require('@amazon-devices/immichtransportprobe') as typeof import('@amazon-devices/immichtransportprobe')).ImmichTransportProbe;
      const transport=createNativeTransport(origin,{
        request:r=>probe.requestFixture(r.id,r.origin,r.path,r.method,r.key,r.body,r.maxBytes),
        cancel:id=>probe.cancelProbe(id),
      });
      const client=new ImmichClient(origin,key,transport);
      if(await client.version()!==3)throw new Error('version');
      report('PASS version');
      const albums=await client.albums();
      if(albums.length!==1||albums[0].albumName!=='Synthetic album'||albums[0].coverId!==photo)throw new Error('albums');
      report('PASS albums');
      const page=await client.albumPhotos(albums[0].id,3);
      if(page.photos.length!==1||page.photos[0].id!==photo||page.nextPage!==null)throw new Error('metadata');
      report('PASS metadata');
      const preview=await client.preview(photo);
      if(!preview.startsWith('data:image/png;base64,iVBORw0KGgo'))throw new Error('thumbnail');
      report('PASS thumbnail');
      const viewer=await client.viewerImage(photo);
      if(viewer.quality!=='preview'||viewer.uri!==preview)throw new Error('preview');
      report('PASS preview');
      setUri(viewer.uri);
      const rejected=JSON.parse(await probe.requestFixture('bad-origin','https://example.invalid','/api/albums','GET',key,'',65536));
      if(rejected.error!=='invalid_input')throw new Error('native origin guard');
      const wrongKey=JSON.parse(await probe.requestFixture('bad-key',origin,'/api/albums','GET','wrong-key','',65536));
      if(wrongKey.error!=='invalid_input')throw new Error('native key guard');
      report('PASS native guards');
      report('CLIENT ALL PASS 6');
    }catch(error){report('FAIL '+String(error));}
    finally{running.current=false;setBusy(false);}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>Immich client native HTTPS fixture</Text>
    <Pressable hasTVPreferredFocus disabled={busy} onPress={run} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run synthetic integration</Text>
    </Pressable>
    {lines.map((line,i)=><Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
    {uri!==''&&<Image source={{uri}} style={{width:192,height:108}} onLoad={()=>report('IMAGE RENDERED')} onError={()=>report('IMAGE FAILED')}/>}
  </View>;
}
