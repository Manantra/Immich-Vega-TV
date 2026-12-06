// SPDX-License-Identifier: GPL-3.0-only
// Standalone diagnostic draft. NEVER include in the main app. Synthetic values only.
import React, {useEffect, useRef, useState} from 'react';
import {Pressable, Text, View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {VideoPlayer, KeplerVideoView} from '@amazon-devices/react-native-w3cmedia';

const origin = 'https://127.0.0.1:18786';
const keyA = 'synthetic-vega-video-a-not-a-secret';
const keyB = 'synthetic-vega-video-b-not-a-secret';
const cases = {
  a: {path:'/a.mp4', key:keyA, positive:true},
  b: {path:'/b.mp4', key:keyB, positive:true},
  same: {path:'/same', key:keyA, positive:false},
  cross: {path:'/cross', key:keyA, positive:false},
  downgrade: {path:'/downgrade', key:keyA, positive:false},
} as const;
type Case = keyof typeof cases;
type Status = 'idle'|'opening'|'metadata'|'playing'|'seeking'|'closing'|'done'|'error';
const report = (name:Case, marker:string) => console.info('IMMICH_VIDEO_HEADER_FIXTURE', name, marker);

// One test per process. No automatic replay, credentials input, or source override.
export default function App() {
  const manager = useKeplerAppStateManager();
  const [selected,setSelected] = useState<Case>('a');
  const [status,setStatus] = useState<Status>('idle');
  const [player,setPlayer] = useState<VideoPlayer|null>(null);
  const used = useRef(false);
  const cancel = useRef<()=>void>(()=>{});
  const mounted = useRef(false);
  useEffect(()=>{
    mounted.current=true;
    const sub=manager.addEventListener('change', state=>{
      if(state!=='active')cancel.current();
    });
    return ()=>{mounted.current=false;sub.remove();cancel.current();};
  },[]);

  const run = async () => {
    if(used.current || manager.getCurrentState()!=='active')return;
    used.current=true;
    const name=selected, spec=cases[name], p=new VideoPlayer();
    let initialized=false, cancelled=false, released=false, result=false;
    const update=(s:Status)=>{if(mounted.current)setStatus(s);};
    let abortWait:()=>void=()=>{};
    const detach=()=>{if(mounted.current)setPlayer(null);};
    const releaseNow=()=>{
      cancelled=true;abortWait();
      if(initialized&&!released){
        released=true;
        try{p.pause();}catch{}
        try{report(name,p.deinitializeSync(1000)==='success'?'CLOSED_SYNC':'CLEANUP_FAILED');}
        catch{report(name,'CLEANUP_FAILED');}
      }
      detach();
    };
    cancel.current=releaseNow;
    const check=()=>{if(cancelled||manager.getCurrentState()!=='active')throw Error('Cancelled');};
    // Install listeners before the action; reject errors and timeouts explicitly.
    const wait=(event:string, action:()=>void, allowError=false)=>new Promise<'event'|'error'>((resolve,reject)=>{
      let timer:ReturnType<typeof setTimeout>;
      let done=false;
      const finish=(value:'event'|'error'|'timeout'|'cancel')=>{
        if(done)return;done=true;clearTimeout(timer);
        p.removeEventListener(event,onEvent);p.removeEventListener('error',onError);
        abortWait=()=>{};
        if(value==='event'||(value==='error'&&allowError))resolve(value);
        else reject(Error('Fixture wait failed'));
      };
      const onEvent=()=>finish('event');const onError=()=>finish('error');
      p.addEventListener(event,onEvent);p.addEventListener('error',onError);
      abortWait=()=>finish('cancel');timer=setTimeout(()=>finish('timeout'),15000);
      try{action();}catch{finish('cancel');}
    });
    try{
      update('opening');report(name,'START');
      await p.initialize();initialized=true;check();
      setPlayer(p);
      const ready=await wait('loadedmetadata',()=>p.setSrcWithCustomHeaders(origin+spec.path,{'x-api-key':spec.key}),!spec.positive);
      check();
      if(!spec.positive){
        if(ready!=='error')throw Error('Unexpected metadata');
        report(name,'PLAYER_ERROR');result=true;
      }else{
        if(ready!=='event'||!Number.isFinite(p.duration)||p.duration<12||!p.paused)throw Error('Invalid metadata');
        update('metadata');report(name,'METADATA');
        // Observe native playing and native time progression, not just play() resolution.
        await wait('playing',()=>{void p.play().catch(()=>abortWait());});check();
        update('playing');
        await new Promise<void>((resolve,reject)=>{
          const initial=p.currentTime;
          const timeout=setTimeout(()=>{clearInterval(tick);abortWait=()=>{};reject(Error('No progression'));},8000);
          const tick=setInterval(()=>{if(p.currentTime>initial+0.5){clearInterval(tick);clearTimeout(timeout);abortWait=()=>{};resolve();}},200);
          abortWait=()=>{clearInterval(tick);clearTimeout(timeout);reject(Error('Cancelled'));};
        });
        check();report(name,'PROGRESSED');p.pause();update('seeking');
        await wait('seeked',()=>{p.currentTime=10;});check();
        if(Math.abs(p.currentTime-10)>1)throw Error('Seek mismatch');
        report(name,'SEEKED');result=true;
      }
    }catch{report(name,'FAILED');}
    finally{
      update('closing');detach();
      if(!released){
        released=true;
        try{if(initialized)p.pause();await p.deinitialize();report(name,'CLOSED');}
        catch{result=false;report(name,'CLEANUP_FAILED');}
      }
      cancel.current=()=>{};
      update(result&&!cancelled?'done':'error');
      report(name,result&&!cancelled?'OBSERVATION_COMPLETE':'INCONCLUSIVE');
    }
  };
  return <View style={{flex:1,padding:40,backgroundColor:'#182434'}}>
    <Text style={{color:'#fff',fontSize:28}}>Synthetic HTTPS video diagnostic</Text>
    <View style={{flexDirection:'row',gap:12}}>{(Object.keys(cases) as Case[]).map(name=>
      <Pressable key={name} disabled={used.current} onPress={()=>setSelected(name)} testID={'video-header-case-'+name}>
        <Text style={{color:selected===name?'#9cf':'#fff',padding:12,fontSize:23}}>{name}</Text>
      </Pressable>)}</View>
    <Pressable testID="video-header-run" hasTVPreferredFocus disabled={used.current} onPress={()=>{void run();}}>
      <Text style={{color:'#fff',fontSize:25,padding:12}}>Run selected case</Text>
    </Pressable>
    <Text testID={'video-header-state-'+status} style={{color:'#fff',fontSize:22}}>{status}</Text>
    {player&&<KeplerVideoView style={{height:320}} videoPlayer={player}/>}
  </View>;
}
