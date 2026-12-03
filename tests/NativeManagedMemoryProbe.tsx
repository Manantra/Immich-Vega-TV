// SPDX-License-Identifier: GPL-3.0-only
// Test-only memory controls: full network/JS URI without Image, or packaged
// byte-identical PNG via Image without transport or JS base64 conversion.
import React,{useEffect,useRef,useState} from 'react';
import {Image,Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {createManagedSession} from './immich/managedSession';
import {validDisplaySize} from './managedFormatDimensions';
import {expected} from './ImageFixtureExpected';
import {controlMode} from './ControlMode';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
type Session=ReturnType<typeof createManagedSession>;
type Mode='transport'|'encoded'|'encoded-long'|'split'|'split-long'|'asset';
const delay=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms));
const id='12345678-1234-4234-8234-123456789002';
function check(uri:string){
  const prefix='data:image/png;base64,';
  if(!uri.startsWith(prefix))throw Error('MIME');
  let hash=2166136261;
  for(let i=prefix.length;i<uri.length;i++)hash=Math.imul(hash^uri.charCodeAt(i),16777619)>>>0;
  if(uri.length-prefix.length!==expected.preview.length||hash!==expected.preview.hash)throw Error('integrity');
}
export default function App(){
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active');
  const mounted=useRef(true),started=useRef(false);
  const session=useRef<Session|null>(null);
  const held=useRef<string|null>(null);
  const loaded=useRef(0),failed=useRef(0),serial=useRef(0);
  const [image,setImage]=useState(0),[message,setMessage]=useState('Choose control');
  const report=(text:string)=>{console.info('IMMICH_MEMORY_CONTROL',text);if(mounted.current)setMessage(text);};
  const guard=()=>{if(!mounted.current||!foreground.current)throw Error('lost foreground');};
  const phase=async(label:string,ms=9000)=>{guard();report(label);await delay(ms);guard();};
  useEffect(()=>{
    mounted.current=true;
    const update=(state:unknown)=>{
      foreground.current=state==='active';
      if(state==='background'){session.current?.close();session.current=null;held.current=null;setImage(0);}
    };
    const sub=manager.addEventListener('change',update);
    update(manager.getCurrentState());
    return ()=>{mounted.current=false;sub.remove();session.current?.close();session.current=null;held.current=null;};
  },[]);
  const start=async(mode:Mode)=>{
    if(started.current||!foreground.current)return;
    started.current=true;
    const split=mode==='split'||mode==='split-long';
    const long=mode==='encoded-long'||mode==='split-long';
    try{
      report('START '+mode);
      if(mode!=='asset'){
        const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
        if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9')throw Error('resolver');
        session.current=createManagedSession('https://127.0.0.1:18786','immich-vega-synthetic-network-test',p,undefined,{encodedImages:mode==='encoded'||mode==='encoded-long'||split,splitImages:split});
        if(await session.current.client.version()!==2)throw Error('version');
      }
      await phase('baseline');
      for(let cycle=1;cycle<=(long?6:2);cycle++){
        guard();
        if(mode!=='asset'){
          const response=await session.current!.client.viewerImage(id);
          if(response.quality!=='preview')throw Error('fallback');
          check(response.uri);
          held.current=response.uri;
        }else{
          const n=++serial.current;
          setImage(n);
          const deadline=Date.now()+10000;
          while(mounted.current&&loaded.current!==n&&failed.current!==n&&Date.now()<deadline)await delay(50);
          if(loaded.current!==n||failed.current===n)throw Error('asset renderer');
        }
        await phase('held-'+cycle);
        if(mode!=='asset'){
          if(!held.current)throw Error('missing held data');
          check(held.current);
          held.current=null;
        }else{
          ++serial.current;
          setImage(0);
        }
        await phase('cleared-'+cycle);
      }
      session.current?.close();session.current=null;
      if(long){
        await phase('idle-early',15000);
        await phase('idle-late',15000);
      }else await phase('idle',15000);
      report('ALL PASS');
    }catch{report('FAIL control');}
    finally{session.current?.close();session.current=null;held.current=null;if(mounted.current)setImage(0);}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: PNG memory controls</Text>
    <Pressable hasTVPreferredFocus onPress={()=>start(controlMode)}
      style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run {controlMode} control</Text>
    </Pressable>
    <Text style={{color:'#fff',fontSize:24}}>{message}</Text>
    {!!image&&<Image key={image} source={require('./ControlImage.png')} style={{width:640,height:360}} resizeMode="contain"
      onLoad={event=>{if(image===serial.current){
        const {width,height}=event.nativeEvent.source;
        if(validDisplaySize(width,height,1024,1024))loaded.current=image;
        else failed.current=image;
      }}}
      onError={()=>{if(image===serial.current)failed.current=image;}}/>}
  </View>;
}
