// SPDX-License-Identifier: GPL-3.0-only
// Offline large-string controls. No network request or Image.
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {makeSyntheticEnvelope,checkSyntheticEnvelope,parseSyntheticBody,checkSyntheticBody,syntheticUri,checkSyntheticUri} from './syntheticBridgeEnvelope';
import {controlMode} from './ControlMode';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
type Mode='bridge-raw'|'js-raw'|'bridge-parse'|'bridge-uri';
const delay=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms));
// Keep raw/parsed intermediates in this synchronous scope, not the
// suspended async phase loop. Only the result is explicitly retained.
function createValue(mode:Mode,p:Probe):string{
  const raw=mode==='js-raw'?makeSyntheticEnvelope():p.syntheticEnvelope();
  if(!checkSyntheticEnvelope(raw))throw Error('integrity');
  if(mode==='bridge-parse'||mode==='bridge-uri'){
    const body=parseSyntheticBody(raw);
    return mode==='bridge-uri'?syntheticUri(body):body;
  }
  return raw;
}
function checkValue(mode:Mode,value:unknown):boolean{
  return mode==='bridge-parse'?checkSyntheticBody(value):
    mode==='bridge-uri'?checkSyntheticUri(value):checkSyntheticEnvelope(value);
}

export default function App(){
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active'),mounted=useRef(true),started=useRef(false);
  const held=useRef<string|null>(null);
  const [message,setMessage]=useState('Ready');
  const report=(text:string)=>{console.info('IMMICH_MEMORY_CONTROL',text);if(mounted.current)setMessage(text);};
  const guard=()=>{if(!mounted.current||!foreground.current)throw Error('foreground');};
  const phase=async(label:string,ms=9000)=>{guard();report(label);await delay(ms);guard();};
  useEffect(()=>{
    mounted.current=true;
    const update=(state:unknown)=>{
      foreground.current=state==='active';
      if(state==='background')held.current=null;
    };
    const sub=manager.addEventListener('change',update);
    update(manager.getCurrentState());
    return ()=>{mounted.current=false;sub.remove();held.current=null;};
  },[]);
  const start=async(mode:Mode)=>{
    if(started.current||!foreground.current)return;
    started.current=true;
    try{
      report('START '+mode);
      // Initialize the identical module in both controls before baseline.
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9')throw Error('resolver');
      await phase('baseline');
      for(let cycle=1;cycle<=2;cycle++){
        guard();
        held.current=createValue(mode,p);
        if(!checkValue(mode,held.current))throw Error('integrity');
        await phase('held-'+cycle);
        if(!checkValue(mode,held.current))throw Error('integrity after hold');
        held.current=null;
        await phase('cleared-'+cycle);
      }
      await phase('idle',15000);
      report('ALL PASS');
    }catch{report('FAIL control');}
    finally{held.current=null;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: synthetic string control</Text>
    <Pressable hasTVPreferredFocus onPress={()=>start(controlMode)}
      style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run {controlMode} control</Text>
    </Pressable>
    <Text style={{color:'#fff',fontSize:24}}>{message}</Text>
  </View>;
}
