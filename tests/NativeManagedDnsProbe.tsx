// SPDX-License-Identifier: GPL-3.0-only
// Test-only, in-process DNS fixture; no real endpoints or credentials.
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
type Probe = typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
type Active={probe:Probe;id:string};
export default function App(){
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active');
  const active=useRef<Active|null>(null);
  const started=useRef(false);
  const observed=useRef(false);
  const destroyed=useRef(false);
  const mounted=useRef(true);
  const [lines,setLines]=useState(['READY']);
  const report=(message:string)=>{
    console.info('MANAGED_DNS_PROBE',message);
    if(mounted.current)setLines(old=>[...old,message]);
  };
  useEffect(()=>{
    mounted.current=true;
    const update=(state:unknown)=>{
      foreground.current=state==='active';
      if(state==='background'&&active.current?.id==='stall'&&!destroyed.current){
        try{
          const p=active.current.probe;
          if(!observed.current||p.takeProbe('stall')!=='DNS pending')throw Error('lookup not pending');
          const result=p.destroyProbe('stall');
          const match=/^destroyed (\d+)ms$/.exec(result);
          if(!match||Number(match[1])>=1000||p.takeProbe('stall')!=='invalid'||p.destroyProbe('stall')!=='invalid')
            throw Error('DNS destruction check failed');
          destroyed.current=true;
          active.current=null;
          report('DNS WORKER DESTROYED background '+match[1]+'ms');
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
      if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9'||p.startProbe('unknown'))throw Error('version or admission');
      if(!p.startProbe('stall'))throw Error('start failed');
      active.current={probe:p,id:'stall'};
      if(p.startProbe('recovery')||p.takeProbe('wrong')!=='invalid'||p.destroyProbe('wrong')!=='invalid')
        throw Error('slot or ID mismatch');
      const deadline=Date.now()+5000;
      let status='pending';
      while(mounted.current&&foreground.current&&status==='pending'&&Date.now()<deadline){
        status=p.takeProbe('stall');
        if(status==='pending')await new Promise<void>(r=>setTimeout(r,25));
      }
      if(!mounted.current)return;
      if(status!=='DNS pending')throw Error(status);
      observed.current=true;
      report('DNS QUERY PENDING');
      const warmDeadline=Date.now()+20000;
      while(mounted.current&&(!destroyed.current||!foreground.current)&&Date.now()<warmDeadline)
        await new Promise<void>(r=>setTimeout(r,100));
      if(!mounted.current)return;
      if(!destroyed.current||!foreground.current||p.takeProbe('stall')!=='invalid')throw Error('warm return');
      if(!p.startProbe('recovery'))throw Error('recovery start');
      active.current={probe:p,id:'recovery'};
      const recoveryDeadline=Date.now()+12000;
      let result='pending';
      while(mounted.current&&foreground.current&&result==='pending'&&Date.now()<recoveryDeadline){
        result=p.takeProbe('recovery');
        if(result==='pending')await new Promise<void>(r=>setTimeout(r,50));
      }
      if(!mounted.current)return;
      if(result!=='DNS resolved; connection refused'||p.takeProbe('recovery')!=='invalid')throw Error(result);
      active.current=null;
      report('ALL PASS');
    }catch(error){report('FAIL '+String(error));}
    finally{if(active.current)active.current.probe.destroyProbe(active.current.id);active.current=null;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: managed DNS worker</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run owned DNS worker destruction</Text>
    </Pressable>
    {lines.map((line,i)=><Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
