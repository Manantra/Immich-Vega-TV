// SPDX-License-Identifier: GPL-3.0-only
// Test-only, in-process UDP loopback DNS. No real network destination.
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
type Probe = typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
export default function App(){
  const started=useRef(false);
  const active=useRef<Probe|null>(null);
  const [lines,setLines]=useState(['READY']);
  const report=(message:string)=>{
    console.info('CURL_DNS_PROBE',message);
    setLines(old=>[...old,message]);
  };
  useEffect(()=>()=>{active.current?.cancelProbe('curl-dns');active.current=null;},[]);
  const start=async()=>{
    if(started.current)return;
    started.current=true;
    try{
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      active.current=p;
      report('STARTED');
      for(let i=1;i<=3;i++){
        const result=await p.runProbe('curl-dns','curl-dns');
        const match=/^curl DNS cancellation and recovery pass (\d+)ms$/.exec(result);
        if(!match || Number(match[1])>=5000)throw Error(result);
        report('PASS '+i+' '+match[1]+'ms');
      }
      report('ALL PASS 3');
    }catch(error){report('FAIL '+String(error));}
    finally{active.current=null;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: libcurl UDP DNS</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run synthetic DNS cancellation and recovery</Text>
    </Pressable>
    {lines.map((line,i)=><Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
