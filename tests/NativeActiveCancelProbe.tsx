// SPDX-License-Identifier: GPL-3.0-only
// Test-only consumer of the unchanged production module. TLS never completes.
import React,{useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {createNativeSession} from './immich-app/immich/nativeSession';
import type {SessionModule} from './immich-app/immich/nativeSession';

const origin='https://127.0.0.1:18788';
const key='immich-synthetic-cancel-only';
const photo='12345678-1234-4234-8234-123456789002';
const wait=(ms:number)=>new Promise<void>(resolve=>setTimeout(resolve,ms));
const errorOf=async(p:Promise<string>)=>JSON.parse(await p).error;
const outcome=(p:Promise<unknown>)=>p.then(()=> 'unexpected success',e=>e instanceof Error?e.message:'unexpected error');

export default function App(){
  const running=useRef(false);
  const [lines,setLines]=useState(['READY']);
  const run=async()=>{
    if(running.current)return;
    running.current=true;setLines([]);
    let cleanup=()=>{};
    let count=0;
    const check=(ok:boolean,label:string)=>{
      if(!ok)throw new Error(label);
      count++;setLines(old=>[...old,'PASS '+label]);
    };
    try{
      const m=(require('@amazon-devices/immichtransport') as typeof import('@amazon-devices/immichtransport')).ImmichTransport;
      let token=m.openSession(origin,'/api',key);
      if(!token)throw new Error('open');
      cleanup=()=>{m.closeSession(token);};
      const first=errorOf(m.request(token,'first','/albums','GET','',65536));
      await wait(700);
      check(await errorOf(m.request(token,'overlap','/albums','GET','',65536))==='busy','native single worker');
      check(!m.cancel(token,'wrong')&&!m.cancel('wrong','first'),'wrong IDs refused');
      const start=Date.now();
      check(m.cancel(token,'first'),'cancel accepted');
      check(await first==='cancelled','active request cancelled');
      check(Date.now()-start<2500,'cancel settled promptly');
      const second=errorOf(m.request(token,'second','/albums','GET','',65536));
      await wait(700);
      check(m.closeSession(token),'active session closed');
      check(await second==='cancelled','close cancels active request');
      check(await errorOf(m.request(token,'stale','/albums','GET','',65536))==='invalid_session','old token rejected');
      const old=token;
      token=m.openSession(origin,'/api',key);
      check(!!token&&token!==old,'fresh session after cancellation');
      check(m.closeSession(token),'close fresh session');

      const dispatch:string[]=[];
      const settlements:string[]=[];
      const wrapper:SessionModule={
        openSession:(...args)=>m.openSession(...args),
        request:async(...args)=>{
          dispatch.push(args[2]);
          const result=await m.request(...args);
          settlements.push(JSON.parse(result).error);
          return result;
        },
        cancel:(...args)=>m.cancel(...args),
        closeSession:t=>m.closeSession(t),
      };
      const session=createNativeSession(origin,key,wrapper);
      cleanup=session.close;
      const controller=new AbortController();
      const image=outcome(session.client.preview(photo,controller.signal));
      const queued=outcome(session.client.albums());
      const obsolete=outcome(session.client.preview(photo));
      await wait(700);
      check(dispatch.length===1,'queue holds waiting requests');
      controller.abort();
      check(await image==='network'&&settlements[0]==='cancelled','adapter abort reaches native');
      check(dispatch.length===2&&dispatch[1]==='/albums','foreground dispatch after native settlement');
      await wait(700);
      session.close();
      check(await queued==='network'&&await obsolete==='network','close rejects active and queued');
      check(dispatch.length===2&&settlements[1]==='cancelled','discarded job never dispatched: '+dispatch.length+' / '+settlements.join(','));
      if(count!==15)throw new Error('unexpected assertion count '+count);
      console.info('IMMICH_ACTIVE_CANCEL_V2','ALL PASS '+count);
      setLines(old=>[...old,'ALL PASS '+count]);
    }catch(error){
      console.info('IMMICH_ACTIVE_CANCEL_V2','FAIL '+String(error));
      setLines(old=>[...old,'FAIL '+String(error)]);
    }finally{cleanup();running.current=false;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>Native active cancellation</Text>
    <Pressable hasTVPreferredFocus onPress={run} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run cancellation checks</Text>
    </Pressable>
    {lines.slice(-12).map((line,i)=><Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
