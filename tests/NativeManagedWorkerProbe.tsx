// SPDX-License-Identifier: GPL-3.0-only
// Disposable worker-destruction probe. No native Promise or real credentials.
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
type Probe = typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
type Active = {probe:Probe; id:string};
export default function App(){
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active');
  const active=useRef<Active|null>(null);
  const started=useRef(false);
  const destroyed=useRef(false);
  const mounted=useRef(true);
  const [lines,setLines]=useState(['READY']);
  const report=(message:string)=>{
    console.info('IMMICH_LIFECYCLE_PROBE',message);
    if(mounted.current)setLines(old=>[...old,message]);
  };
  useEffect(()=>{
    mounted.current=true;
    const update=(state:unknown)=>{
      foreground.current=state==='active';
      if((state==='inactive'||state==='background')&&active.current?.id==='partial'&&!destroyed.current){
        try{
          const p=active.current.probe;
          const result=p.destroyProbe('partial');
          const match=/^destroyed (\d+)ms$/.exec(result);
          if(!match||Number(match[1])>=1000||p.takeProbe('partial')!=='invalid'||
             p.destroyProbe('partial')!=='invalid')throw Error('destruction check failed');
          destroyed.current=true;
          active.current=null;
          report('WORKER DESTROYED '+state+' '+match[1]+'ms');
        }catch(error){report('FAIL '+String(error));}
      }
    };
    const sub=manager.addEventListener('change',update);
    update(manager.getCurrentState());
    return ()=>{mounted.current=false;sub.remove();if(active.current)active.current.probe.destroyProbe(active.current.id);active.current=null;};
  },[]);
  const start=async()=>{
    if(started.current||!foreground.current)return;
    started.current=true;
    try{
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9')throw Error('resolver mismatch');
      if(p.startProbe('unknown')||p.takeProbe('partial')!=='invalid'||p.destroyProbe('partial')!=='invalid')
        throw Error('idle admission mismatch');
      if(!p.startProbe('partial'))throw Error('start failed');
      active.current={probe:p,id:'partial'};
      if(p.takeProbe('partial')!=='pending'||p.startProbe('recovery')||
         p.takeProbe('wrong')!=='invalid'||p.destroyProbe('wrong')!=='invalid')
        throw Error('single slot or ID mismatch');
      report('REQUEST STARTED');
      const deadline=Date.now()+20000;
      while(mounted.current&&(!destroyed.current||!foreground.current)&&Date.now()<deadline)
        await new Promise<void>(r=>setTimeout(r,100));
      if(!mounted.current)return;
      if(!destroyed.current||!foreground.current||p.takeProbe('partial')!=='invalid')
        throw Error('warm return or stale result mismatch');
      if(!p.startProbe('recovery'))throw Error('fresh worker refused');
      active.current={probe:p,id:'recovery'};
      const recoveryDeadline=Date.now()+15000;
      let result='pending';
      while(mounted.current&&foreground.current&&result==='pending'&&Date.now()<recoveryDeadline){
        result=p.takeProbe('recovery');
        if(result==='pending')await new Promise<void>(r=>setTimeout(r,50));
      }
      if(!mounted.current)return;
      if(result!=='version 2'||p.takeProbe('recovery')!=='invalid'||p.destroyProbe('recovery')!=='invalid')
        throw Error('recovery or slot release mismatch');
      active.current=null;
      report('ALL PASS');
    }catch(error){report('FAIL '+String(error));}
    finally{if(active.current)active.current.probe.destroyProbe(active.current.id);active.current=null;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: managed HTTPS worker</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run owned worker destruction</Text>
    </Pressable>
    {lines.map((line,i)=><Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
