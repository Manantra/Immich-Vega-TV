// SPDX-License-Identifier: GPL-3.0-only
// Disposable fixture-only diagnostic. The native production session is not used.
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
type Probe = typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
const origin='https://127.0.0.1:18786';
const key='immich-vega-synthetic-network-test';

export default function App(){
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active');
  const active=useRef<Probe|null>(null);
  const started=useRef(false);
  const accepted=useRef(false);
  const [lines,setLines]=useState(['READY']);
  const report=(message:string)=>{
    console.info('IMMICH_LIFECYCLE_PROBE',message);
    setLines(old=>[...old,message]);
  };
  useEffect(()=>{
    const update=(state:unknown)=>{
      foreground.current=state==='active';
      if((state==='inactive'||state==='background')&&active.current&&!accepted.current){
        accepted.current=active.current.cancelProbe('partial');
        report(accepted.current?'CANCEL ACCEPTED '+state:'FAIL cancellation not accepted');
      }
    };
    const sub=manager.addEventListener('change',update);
    update(manager.getCurrentState());
    report('READY');
    return ()=>{sub.remove();active.current?.cancelProbe('partial');active.current=null;};
  },[]);
  const start=async()=>{
    if(started.current||!foreground.current)return;
    started.current=true;
    try{
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      active.current=p;
      const response=p.requestFixture('partial',origin,'/api/albums','GET',key,'',65536);
      report('REQUEST STARTED');
      const result=JSON.parse(await response);
      active.current=null;
      if(!accepted.current||result.error!=='cancelled'||result.status!==0||result.body!==''||result.mime!=='')
        throw Error('partial response was not discarded');
      report('PARTIAL DISCARDED');
      const deadline=Date.now()+15000;
      while(!foreground.current&&Date.now()<deadline)await new Promise<void>(r=>setTimeout(r,100));
      if(!foreground.current)throw Error('foreground return missing');
      const recovery=JSON.parse(await p.requestFixture('recovery',origin,'/api/server/version','GET',key,'',65536));
      if(recovery.error!=='none'||recovery.status!==200||recovery.mime!=='application/json'||recovery.body!=='eyJtYWpvciI6Mn0=')
        throw Error('recovery response mismatch');
      report('ALL PASS');
    }catch(error){report('FAIL '+String(error));}
    finally{active.current?.cancelProbe('partial');active.current=null;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>Partial HTTPS response cancellation</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run synthetic response cancellation</Text>
    </Pressable>
    {lines.map((line,i)=><Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
