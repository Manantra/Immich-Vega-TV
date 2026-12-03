// SPDX-License-Identifier: GPL-3.0-only
// Disposable TCP DNS probe; no real Immich credentials or resolver changes.
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
type Probe = typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;

export default function App(){
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active');
  const active=useRef<Probe|null>(null);
  const started=useRef(false);
  const accepted=useRef(false);
  const [lines,setLines]=useState(['READY']);
  const report=(message:string)=>{
    console.info('CARES_DNS_PROBE',message);
    setLines(old=>[...old,message]);
  };
  useEffect(()=>{
    const update=(state:unknown)=>{
      foreground.current=state==='active';
      if((state==='inactive'||state==='background')&&active.current&&!accepted.current){
        accepted.current=active.current.cancelProbe('dns-stall');
        report(accepted.current?'CANCEL ACCEPTED '+state:'FAIL cancellation not accepted');
      }
    };
    const sub=manager.addEventListener('change',update);
    update(manager.getCurrentState());
    return ()=>{sub.remove();active.current?.cancelProbe('dns-stall');active.current=null;};
  },[]);
  const start=async()=>{
    if(started.current||!foreground.current)return;
    started.current=true;
    try{
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(await p.runProbe('version','resolver-version')!=='curl 8.23.0 c-ares 1.34.9')throw Error('version mismatch');
      report('VERSION PASS');
      if(!foreground.current)throw Error('foreground lost before query');
      active.current=p;
      const pending=p.runProbe('dns-stall','dns-stall');
      report('DNS STARTED');
      const result=await pending;
      active.current=null;
      if(!accepted.current||result!=='dns cancelled and destroyed')throw Error('DNS cancellation/cleanup mismatch: '+result);
      report('DNS CANCELLED AND DESTROYED');
      const deadline=Date.now()+15000;
      while(!foreground.current&&Date.now()<deadline)await new Promise<void>(r=>setTimeout(r,100));
      if(!foreground.current)throw Error('foreground return missing');
      if(await p.runProbe('dns-recovery','dns-recovery')!=='dns resolved and destroyed')throw Error('recovery failed');
      report('ALL PASS');
    }catch(error){report('FAIL '+String(error));}
    finally{active.current?.cancelProbe('dns-stall');active.current=null;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: c-ares TCP cancellation</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run synthetic DNS cancellation</Text>
    </Pressable>
    {lines.map((line,i)=><Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
