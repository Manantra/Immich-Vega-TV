// SPDX-License-Identifier: GPL-3.0-only
// Test-only: hold two synthetic private image files across official terminate-app.
// Deliberately omit the ordinary background close handler in this control.
import React,{useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {images} from './FileFixtureExpected';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
const origin='https://127.0.0.1:18786',key='immich-vega-synthetic-network-test';
const delay=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms));
export default function App(){
  const held=useRef<{p:Probe,token:string}|null>(null),busy=useRef(false),finished=useRef(false);
  const [message,setMessage]=useState('Ready');
  const report=(m:string)=>{console.info('IMMICH_RECOVERY_PROBE',m);setMessage(m);};
  const action=async()=>{
    if(busy.current||finished.current)return;
    busy.current=true;
    try{
      if(held.current){
        const {p,token}=held.current;
        if(!p.closeSession(token)||p.releaseImage(token,'immich-1')||p.closeSession(token))throw Error('close');
        held.current=null;
        const fresh=p.openSession(origin,'/api',key);
        if(!fresh||fresh===token||p.recoveredCount()!==0||!p.closeSession(fresh))throw Error('clean reopen');
        finished.current=true;report('CLEAN PASS');return;
      }
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9')throw Error('resolver');
      const token=p.openSession(origin,'/api',key);
      if(!token)throw Error('open');
      held.current={p,token};
      const count=p.recoveredCount();
      if(count!==0&&count!==1&&count!==2)throw Error('recovery count');
      report('RECOVERED '+count);
      for(let index=0;index<2;index++){
        const expected=images[index],id='immich-'+(index+1);
        if(p.startRequest(token,id,'/assets/'+expected.id+'/thumbnail?size=preview','GET','',6*1024*1024)!=='none')throw Error('start');
        let raw='';
        for(let i=0;i<300;i++){
          raw=p.takeRequest(token,id);
          if(raw!=='pending')break;
          await delay(50);
        }
        if(!raw.startsWith('file:')||raw.length>512||p.takeRequest(token,id)!=='invalid_request')throw Error('terminal');
        const file=JSON.parse(raw.slice(5));
        if(file.status!==200||file.mime!=='image/png'||file.byteLength!==expected.bytes||file.sha256!==expected.sha256||
           typeof file.path!=='string'||!/^\/tmp\/immich-probe-store-v1\/immich-probe-[A-Za-z0-9]{6}\/immich-[1-9][0-9]*\.png$/.test(file.path)||
           !file.path.endsWith('/'+id+'.png'))throw Error('file');
      }
      if(p.startRequest(token,'immich-3','/assets/'+images[0].id+'/thumbnail?size=preview','GET','',6*1024*1024)!=='busy')throw Error('bound');
      report('HELD 2');
    }catch{
      finished.current=true;
      if(held.current){held.current.p.closeSession(held.current.token);held.current=null;}
      report('FAIL recovery');
    }finally{busy.current=false;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: file recovery</Text>
    <Pressable hasTVPreferredFocus onPress={action} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Create / close synthetic file leases</Text>
    </Pressable>
    <Text style={{color:'#fff',fontSize:24}}>{message}</Text>
  </View>;
}
