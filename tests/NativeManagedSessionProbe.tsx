// SPDX-License-Identifier: GPL-3.0-only
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
type Active={probe:Probe;token:string};
export default function App(){
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active');
  const active=useRef<Active|null>(null);
  const started=useRef(false);
  const closed=useRef(false);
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
      if(state==='background'&&active.current&&!closed.current){
        try{
          const {probe:p,token}=active.current;
          if(p.takeProbe(token,'immich-1')!=='pending')throw Error('response not pending');
          const result=p.closeProbe(token);
          const match=/^closed (\d+)ms$/.exec(result);
          if(!match||Number(match[1])>=1000||
             p.takeProbe(token,'immich-1')!=='invalid_request'||
             p.cancelProbe(token,'immich-1')||p.closeProbe(token)!=='invalid_session')
            throw Error('session close failed');
          active.current=null;
          closed.current=true;
          report('SESSION CLOSED background '+match[1]+'ms');
        }catch(error){report('FAIL '+String(error));}
      }
    };
    const sub=manager.addEventListener('change',update);
    update(manager.getCurrentState());
    return ()=>{mounted.current=false;sub.remove();if(active.current)active.current.probe.closeProbe(active.current.token);active.current=null;};
  },[]);
  const start=async()=>{
    if(started.current||!foreground.current)return;
    started.current=true;
    try{
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9')throw Error('resolver mismatch');
      const old=p.openProbe();
      if(!old)throw Error('open failed');
      active.current={probe:p,token:old};
      if(p.openProbe()||p.startProbe(old,'immich-1','/users')!=='invalid_input'||
         p.startProbe('wrong','immich-1','/albums')!=='invalid_session'||
         p.startProbe(old,'immich-1','/albums')!=='none'||
         p.startProbe(old,'immich-2','/server/version')!=='busy'||
         p.takeProbe('wrong','immich-1')!=='invalid_request')throw Error('admission mismatch');
      report('REQUEST STARTED');
      const deadline=Date.now()+20000;
      while(mounted.current&&(!closed.current||!foreground.current)&&Date.now()<deadline)
        await new Promise<void>(r=>setTimeout(r,100));
      if(!mounted.current)return;
      if(!closed.current||!foreground.current)throw Error('warm return');
      const token=p.openProbe();
      if(!token||token===old)throw Error('fresh session refused');
      active.current={probe:p,token};
      if(p.startProbe(token,'immich-1','/server/version')!=='none'||
         p.takeProbe(old,'immich-1')!=='invalid_request'||p.cancelProbe(old,'immich-1')||
         p.closeProbe(old)!=='invalid_session')throw Error('stale token accepted');
      const recoveryDeadline=Date.now()+15000;
      let result='pending';
      while(mounted.current&&foreground.current&&result==='pending'&&Date.now()<recoveryDeadline){
        result=p.takeProbe(token,'immich-1');
        if(result==='pending')await new Promise<void>(r=>setTimeout(r,50));
      }
      if(!mounted.current)return;
      if(result!=='version 2'||p.takeProbe(token,'immich-1')!=='invalid_request'||
         p.startProbe(token,'immich-1','/server/version')!=='invalid_input'||
         !/^closed \d+ms$/.test(p.closeProbe(token)))throw Error('recovery failed');
      active.current=null;
      report('ALL PASS');
    }catch(error){report('FAIL '+String(error));}
    finally{if(active.current)active.current.probe.closeProbe(active.current.token);active.current=null;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: managed HTTPS session</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run managed session background test</Text>
    </Pressable>
    {lines.map((line,i)=><Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
