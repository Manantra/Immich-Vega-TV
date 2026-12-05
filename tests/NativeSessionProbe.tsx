// SPDX-License-Identifier: GPL-3.0-only
import React,{useState,useRef} from 'react';
import {Pressable,Text,View} from 'react-native';
import {createNativeSession} from './immich-app/immich/nativeSession';
import {ImmichClient} from './immich-app/immich/client';

export default function App(){
  const [lines,setLines]=useState(['READY']);
  const running=useRef(false);
  const report=(line:string)=>{console.info('IMMICH_SESSION_CHECK',line);setLines(old=>[...old,line]);};
  const run=async()=>{
    if(running.current)return;
    running.current=true;setLines([]);
    try{
      const m=(require('@amazon-devices/immichtransport') as typeof import('@amazon-devices/immichtransport')).ImmichTransport;
      const check=(ok:boolean,label:string)=>{if(!ok)throw new Error(label);report('PASS '+label);};
      const err=async(p:Promise<string>,expected:string)=>JSON.parse(await p).error===expected;
      const origin='https://127.0.0.1:18787';
      check(m.openSession('http://127.0.0.1:18787','/api','dummy')==='','HTTP rejected');
      check(m.openSession(origin,'/../api','dummy')==='','prefix rejected');
      const token=m.openSession(origin,'/api','dummy');
      check(!!token,'open');
      check(m.openSession('https://localhost:18787','/api','other')==='','replacement rejected');
      check(await err(m.request(token,'a','https://other.invalid/api/albums','GET','',65536),'invalid_input'),'absolute path rejected');
      check(await err(m.request(token,'a','/albums','DELETE','',65536),'invalid_input'),'mutation rejected');
      check(await err(m.request('wrong','a','/albums','GET','',65536),'invalid_session'),'wrong token rejected');
      check(!m.cancel(token,'missing'),'wrong request rejected');
      check(m.closeSession(token),'close');
      check(await err(m.request(token,'a','/albums','GET','',65536),'invalid_session'),'closed token rejected');
      const second=m.openSession(origin,'/sub/api','other');
      check(!!second&&second!==token&&!m.closeSession(token),'stale token isolated');
      check(await err(m.request(second,'connection','/server/version','GET','',65536),'network'),'loopback connection failure');
      check(m.closeSession(second),'close second');
      const bound=createNativeSession(origin,'dummy',m);
      const client=new ImmichClient(origin,'dummy',bound.transport);
      let failed=false;
      try{await client.version();}catch(e){failed=e instanceof Error&&e.message==='network';}
      check(failed,'client error mapping');
      bound.close();
      let disposed=false;
      try{await client.version();}catch(e){disposed=e instanceof Error&&e.message==='network';}
      check(disposed,'disposed adapter');
      report('SESSION ALL PASS 15');
    }catch(error){report('FAIL '+String(error));}
    finally{running.current=false;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>Native session isolation</Text>
    <Pressable hasTVPreferredFocus onPress={run} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run session checks</Text>
    </Pressable>
    {lines.slice(-12).map((line,i)=><Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
