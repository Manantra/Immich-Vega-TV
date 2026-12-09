// SPDX-License-Identifier: GPL-3.0-only
// LOCAL TEST ONLY: unchanged production native module; separate fixture CA asset.
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {createNativeSession} from './immich-app/immich/nativeSession';
import type {SessionModule} from './immich-app/immich/nativeSession';

const origin='https://127.0.0.1:18786';
const key='immich-vega-synthetic-network-test';
type Live=ReturnType<typeof createNativeSession>;
const outcome=(p:Promise<unknown>)=>p.then(()=> 'unexpected success',e=>e instanceof Error?e.message:'unexpected error');
export default function App(){
  const manager=useKeplerAppStateManager();
  const live=useRef<Live|null>(null);
  const started=useRef(false);
  const closed=useRef(false);
  const foreground=useRef(manager.getCurrentState()==='active');
  const [lines,setLines]=useState(['READY']);
  const report=(message:string)=>{
    console.info('IMMICH_LIFECYCLE_PROBE',message);
    setLines(old=>[...old,message]);
  };
  useEffect(()=>{
    const update=(state:unknown)=>{
      foreground.current=state==='active';
      const session=live.current;
      if(session&&(state==='inactive'||state==='background')){
        live.current=null;
        closed.current=true;
        session.close();
        report('CLOSED '+state);
      }
    };
    const sub=manager.addEventListener('change',update);
    update(manager.getCurrentState());
    report('READY');
    return ()=>{sub.remove();live.current?.close();live.current=null;};
  },[]);
  const start=async()=>{
    if(started.current||!foreground.current)return;
    started.current=true;
    try{
      const m=(require('@amazon-devices/immichtransport') as typeof import('@amazon-devices/immichtransport')).ImmichTransport;
      const dispatch:string[]=[];
      const settlements:string[]=[];
      let closeAccepted=false;
      let originalToken='';
      const wrapper:SessionModule={
        openSession:(...args)=>{originalToken=m.openSession(...args);return originalToken;},
        request:async(...args)=>{
          dispatch.push(args[2]);
          const result=await m.request(...args);
          const value=JSON.parse(result);
          // The production error envelope must not contain any partial data.
          if(Object.keys(value).length!==1||value.error!=='cancelled')
            throw Error('unexpected native cancellation envelope');
          settlements.push(value.error);
          return result;
        },
        cancel:(...args)=>m.cancel(...args),
        closeSession:t=>{closeAccepted=m.closeSession(t);return closeAccepted;},
      };
      const session=createNativeSession(origin,key,wrapper);
      live.current=session;
      const active=outcome(session.client.albums());
      const waiting=outcome(session.client.albums());
      report('REQUEST STARTED');
      const [a,b]=await Promise.all([active,waiting]);
      if(!closed.current||live.current!==null||!closeAccepted)throw Error('request ended before lifecycle close');
      if(a!=='network'||b!=='network'||dispatch.length!==1||settlements[0]!=='cancelled')
        throw Error('native cancellation or queue mismatch');
      if(await outcome(session.client.albums())!=='network')throw Error('disposed session reused');
      const stale=JSON.parse(await m.request(originalToken,'stale','/albums','GET','',65536));
      if(stale.error!=='invalid_session')throw Error('stale native session reused');
      report('CANCELLED AND DISPOSED');
      // Opening the new session is intentionally deferred until actual warm return.
      const deadline=Date.now()+15000;
      while(!foreground.current&&Date.now()<deadline)await new Promise<void>(r=>setTimeout(r,100));
      if(!foreground.current)throw Error('foreground return missing');
      const next=createNativeSession(origin,key,m);
      live.current=next;
      if(await next.client.version()!==2)throw Error('recovery response mismatch');
      next.close();
      live.current=null;
      report('ALL PASS');
    }catch(error){report('FAIL '+String(error));}
    finally{live.current?.close();live.current=null;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: session response cancellation</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Start request, then leave app</Text>
    </Pressable>
    {lines.map((line,i)=><Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
