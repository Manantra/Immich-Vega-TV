// SPDX-License-Identifier: GPL-3.0-only
// Disposable consumer: real AppState events and the unchanged session module.
import React,{useEffect,useRef,useState} from 'react';
import {AppState,Pressable,Text,View} from 'react-native';
import {createNativeSession} from './immich-app/immich/nativeSession';

const origin='https://127.0.0.1:18788';
const key='immich-synthetic-cancel-only';
type Live=ReturnType<typeof createNativeSession>;
export default function App(){
  const live=useRef<Live|null>(null);
  const started=useRef(false);
  const [lines,setLines]=useState(['READY']);
  const report=(message:string)=>{
    console.info('IMMICH_LIFECYCLE_PROBE',message);
    setLines(old=>[...old,message]);
  };
  useEffect(()=>{
    const sub=AppState.addEventListener('change',state=>{
      const session=live.current;
      if(session&&(state==='inactive'||state==='background')){
        live.current=null;
        session.close();
        report('CLOSED '+state);
      }
    });
    return ()=>{sub.remove();live.current?.close();live.current=null;};
  },[]);
  const start=async()=>{
    if(started.current)return;
    started.current=true;
    try{
      const m=(require('@amazon-devices/immichtransport') as typeof import('@amazon-devices/immichtransport')).ImmichTransport;
      const session=createNativeSession(origin,key,m);
      live.current=session;
      const result=session.client.albums().then(()=> 'unexpected success',e=>e instanceof Error?e.message:'unexpected error');
      report('REQUEST STARTED');
      const error=await result;
      if(live.current!==null||error!=='network')throw Error('request ended before lifecycle close');
      const disposed=await session.client.albums().then(()=>false,e=>e instanceof Error&&e.message==='network');
      if(!disposed)throw Error('disposed session reused');
      const next=createNativeSession(origin,key,m);
      next.close();
      report('ALL PASS');
    }catch(error){report('FAIL '+String(error));}
    finally{live.current?.close();live.current=null;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>Session lifecycle diagnostic</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Start request, then leave app</Text>
    </Pressable>
    {lines.map((line,i)=><Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
