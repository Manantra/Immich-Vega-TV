// SPDX-License-Identifier: GPL-3.0-only
// Test-only, no login, renderer or network calls.
import React,{useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
const expected='PASS recovered 2; partial removed; live owner and unknown refused; foreign unchanged; clean reopen';
export default function App(){
  const started=useRef(false);
  const [message,setMessage]=useState('Ready');
  const report=(m:string)=>{console.info('IMMICH_RECOVERY_PROBE',m);setMessage(m);};
  const action=()=>{
    if(started.current)return;
    started.current=true;
    report('FIXTURE START');
    try{
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      const result=p.recoveryFixture();
      report(result===expected?result:'FAIL fixture result');
    }catch{report('FAIL fixture call');}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: stale file fixture</Text>
    <Pressable hasTVPreferredFocus onPress={action} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run bounded recovery fixture</Text>
    </Pressable>
    <Text style={{color:'#fff',fontSize:24}}>{message}</Text>
  </View>;
}
