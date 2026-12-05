// SPDX-License-Identifier: GPL-3.0-only
import React,{useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
const expected='PASS distinct keys; old worker joined; stale tokens refused; private files removed';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
export default function App(){
  const started=useRef(false),[message,setMessage]=useState('Ready');
  const report=(m:string)=>{console.info('IMMICH_ACCOUNT_FIXTURE',m);setMessage(m);};
  const run=()=>{
    if(started.current)return;started.current=true;report('START');
    try{
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      report(p.accountReplacementFixture()===expected?expected:'FAIL native fixture');
    }catch{report('FAIL fixture call');}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL OFFLINE TEST: account replacement</Text>
    <Pressable hasTVPreferredFocus onPress={run} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run bounded account fixture</Text>
    </Pressable>
    <Text style={{color:'#fff',fontSize:24}}>{message}</Text>
  </View>;
}
