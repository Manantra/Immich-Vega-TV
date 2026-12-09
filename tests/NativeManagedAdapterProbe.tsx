// SPDX-License-Identifier: GPL-3.0-only
// Full JS adapter against a real, fixture-only native session.
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {createManagedSession} from './immich/managedSession';
import type {ManagedSessionModule} from './immich/managedSession';
import {ImmichError} from './immich/client';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
type Session=ReturnType<typeof createManagedSession>;
const origin='https://127.0.0.1:18786',key='immich-vega-synthetic-network-test';
const delay=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms));
async function rejected(promise:Promise<unknown>){
  try{await promise;return false;}catch(e){return e instanceof ImmichError&&e.kind==='network';}
}
export default function App(){
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active');
  const active=useRef<Session|null>(null);
  const started=useRef(false),closed=useRef(false),mounted=useRef(true);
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
          const session=active.current;
          const before=Date.now();
          session.close();
          const ms=Date.now()-before;
          if(ms<0||ms>=1000)throw Error('close timing');
          active.current=null;
          closed.current=true;
          report('SESSION CLOSED background '+ms+'ms');
        }catch(error){report('FAIL '+String(error));}
      }
    };
    const sub=manager.addEventListener('change',update);
    update(manager.getCurrentState());
    return ()=>{mounted.current=false;sub.remove();active.current?.close();active.current=null;};
  },[]);
  const start=async()=>{
    if(started.current||!foreground.current)return;
    started.current=true;
    try{
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9')throw Error('resolver mismatch');
      if(p.openSession('https://example.invalid','/api',key)||p.openSession(origin,'/wrong',key)||
         p.openSession(origin,'/api','wrong'))throw Error('fixture policy');
      let nativeStarts=0,nativeCloses=0,closeAccepted=false;
      let currentToken='',oldToken='',oldId='',polls=0;
      const module:ManagedSessionModule={
        openSession:(...args)=>{currentToken=p.openSession(...args);return currentToken;},
        startRequest:(...args)=>{
          nativeStarts++;
          if(nativeStarts===1){oldToken=args[0];oldId=args[1];}
          return p.startRequest(...args);
        },
        takeRequest:(...args)=>{polls++;return p.takeRequest(...args);},
        cancel:(...args)=>p.cancel(...args),
        closeSession:token=>{nativeCloses++;closeAccepted=p.closeSession(token);return closeAccepted;},
      };
      const session=createManagedSession(origin,key,module);
      active.current=session;
      const first=rejected(session.client.albums());
      const queued=rejected(session.client.version());
      if(nativeStarts!==1)throw Error('queue admission');
      report('REQUEST STARTED');
      const deadline=Date.now()+20000;
      while(mounted.current&&(!closed.current||!foreground.current)&&Date.now()<deadline)await delay(100);
      if(!mounted.current)return;
      if(!closed.current||!foreground.current||!await first||!await queued||
         nativeStarts!==1||nativeCloses!==1||!closeAccepted||
         p.takeRequest(oldToken,oldId)!=='invalid_request')throw Error('close or queue mismatch');
      const count=polls;
      if(!await rejected(session.client.version()))throw Error('closed adapter reused');
      await delay(150);
      if(polls!==count||nativeStarts!==1)throw Error('stale polling');
      const next=createManagedSession(origin,key,module);
      active.current=next;
      if(currentToken===oldToken)throw Error('token reused');
      const version=next.client.version();
      if(p.takeRequest(oldToken,oldId)!=='invalid_request'||p.closeSession(oldToken))throw Error('stale token');
      if(await version!==2||Number(nativeStarts)!==2)throw Error('recovery response');
      next.close();
      if(Number(nativeCloses)!==2||!closeAccepted)throw Error('fresh close failed');
      active.current=null;
      report('ALL PASS');
    }catch(error){report('FAIL '+String(error));}
    finally{active.current?.close();active.current=null;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: full managed adapter</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run JS and native session lifecycle</Text>
    </Pressable>
    {lines.map((line,i)=><Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
