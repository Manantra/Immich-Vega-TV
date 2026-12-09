// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only: synthetic HTTPS images materialized by the native worker.
import React,{useEffect,useRef,useState} from 'react';
import {Image,Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {validDisplaySize} from './managedFormatDimensions';
import {images} from './FileFixtureExpected';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe & {recoveredCount?:()=>number};
type Session={p:Probe,token:string};
const delay=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms));
const origin='https://127.0.0.1:18786',key='immich-vega-synthetic-network-test';
export default function App({extended=false,previewSize=1024}:{extended?:boolean;previewSize?:720|1024}={}){
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active'),mounted=useRef(true),started=useRef(false);
  const session=useRef<Session|null>(null),allowBackground=useRef(false),background=useRef(false),fault=useRef(false);
  const serial=useRef(0),loaded=useRef(0),failed=useRef(0),displayed=useRef(false);
  const [image,setImage]=useState({uri:'',id:0}),[message,setMessage]=useState('Ready');
  const report=(text:string)=>{console.info('IMMICH_MEMORY_CONTROL',text);if(mounted.current)setMessage(text);};
  const guard=()=>{if(!mounted.current||!foreground.current||fault.current)throw Error('foreground');};
  const clear=()=>{displayed.current=false;setImage({uri:'',id:++serial.current});};
  const close=()=>{
    const s=session.current;session.current=null;
    if(s&&!s.p.closeSession(s.token)){fault.current=true;return false;}
    return true;
  };
  const phase=async(label:string,ms=12000)=>{guard();report(label);await delay(ms);guard();};
  useEffect(()=>{
    mounted.current=true;
    const update=(state:unknown)=>{
      foreground.current=state==='active';
      if(state==='background'&&started.current){
        if(!allowBackground.current||!displayed.current||!session.current)fault.current=true;
        const before=Date.now();
        clear();close();
        const elapsed=Date.now()-before;
        if(elapsed<0||elapsed>=1000)fault.current=true;
        background.current=true;allowBackground.current=false;
        console.info('IMMICH_RENDER_LIFECYCLE',fault.current?'FAIL background':'CLOSED background '+elapsed+'ms');
      }
    };
    const sub=manager.addEventListener('change',update);update(manager.getCurrentState());
    return ()=>{mounted.current=false;sub.remove();close();};
  },[]);
  const start=async()=>{
    if(started.current||!foreground.current)return;
    started.current=true;
    try{
      if(previewSize===720&&!extended)throw Error('invalid test configuration');
      report(previewSize===720?'START file-render-720':extended?'START file-render-long':'START file-render');
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9')throw Error('resolver');
      let number=0,previous='',oldToken='',oldId='',requests=0,releases=0;
      const open=()=>{
        const token=p.openSession(origin,'/api',key);
        if(!token||token===oldToken)throw Error('open');
        session.current={p,token};
        if(extended&&p.recoveredCount?.()!==0)throw Error('unexpected residue');
      };
      // Test harness, not a production client. The native Session still
      // enforces endpoint, origin, credential and byte-limit admission.
      const request=async(path:string,limit:number)=>{
        guard();
        const s=session.current!;
        const id='immich-'+(++number);
        if(p.startRequest(s.token,id,path,'GET','',limit)!=='none')throw Error('start');
        requests++;
        const deadline=Date.now()+15000;
        for(let i=0;i<300&&Date.now()<deadline;i++){
          guard();
          if(session.current!==s)throw Error('stale request');
          const raw=p.takeRequest(s.token,id);
          if(raw==='pending'){await delay(50);continue;}
          if(raw.length>512||p.takeRequest(s.token,id)!=='invalid_request')throw Error('terminal');
          return {id,raw};
        }
        throw Error('timeout');
      };
      const version=async()=>{
        const {raw}=await request('/server/version',65536);
        if(!raw.startsWith('done:'))throw Error('version tag');
        const v=JSON.parse(raw.slice(5));
        if(v.error!=='none'||v.status!==200||v.mime!=='application/json'||v.body!=='eyJtYWpvciI6Mn0=')throw Error('version body');
      };
      open();await version();
      await phase('baseline');
      const cycles=extended?12:6;
      for(let cycle=1;cycle<=cycles;cycle++){
        const expected=images[(cycle-1)%3];
        const {id,raw}=await request('/assets/'+expected.id+'/thumbnail?size=preview',6*1024*1024);
        if(!raw.startsWith('file:'))throw Error('file tag');
        const file=JSON.parse(raw.slice(5));
        if(file.status!==200||file.mime!=='image/png'||file.byteLength!==expected.bytes||file.sha256!==expected.sha256||
           typeof file.path!=='string'||!(extended?/^\/tmp\/immich-probe-store-v1\/immich-probe-[A-Za-z0-9]{6}\/immich-[1-9][0-9]*\.png$/:/^\/tmp\/immich-probe-[A-Za-z0-9]{6}\/immich-[1-9][0-9]*\.png$/).test(file.path)||
           !file.path.endsWith('/'+id+'.png'))throw Error('file metadata');
        const n=++serial.current;displayed.current=false;
        setImage({uri:'file://'+file.path,id:n});
        const deadline=Date.now()+10000;
        while(mounted.current&&foreground.current&&loaded.current!==n&&failed.current!==n&&Date.now()<deadline)await delay(50);
        guard();
        if(loaded.current!==n||failed.current===n)throw Error('renderer');
        displayed.current=true;
        if(previous){
          if(!p.releaseImage(session.current!.token,previous)||p.releaseImage(session.current!.token,previous))throw Error('release');
          releases++;
        }
        previous=id;
        if(cycle===3){
          oldToken=session.current!.token;oldId=id;allowBackground.current=true;
          report('display-3');
          const deadline=Date.now()+45000;
          while(mounted.current&&!fault.current&&(!background.current||!foreground.current)&&Date.now()<deadline)await delay(100);
          guard();
          if(!background.current||session.current||displayed.current)throw Error('background cleanup');
          if(p.releaseImage(oldToken,oldId)||p.closeSession(oldToken))throw Error('stale token');
          previous='';open();await version();
          console.info('IMMICH_RENDER_LIFECYCLE','RECOVERED');
          await phase('resumed');
        }else await phase('display-'+cycle);
      }
      clear();
      if(!close()||requests!==cycles+2||releases!==cycles-2)throw Error('cleanup');
      await phase('cleared',15000);
      await phase('idle-late',15000);
      report('ALL PASS');
    }catch{report('FAIL control');}
    finally{close();if(mounted.current)clear();}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: private image files</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run file-render control</Text>
    </Pressable>
    <Text style={{color:'#fff',fontSize:24}}>{message}</Text>
    {!!image.uri&&<Image key={image.id} source={{uri:image.uri}} style={{width:640,height:360}} resizeMode="contain"
      onLoad={event=>{if(image.id===serial.current){
        const {width,height}=event.nativeEvent.source;
        if(validDisplaySize(width,height,previewSize,previewSize))loaded.current=image.id;
        else failed.current=image.id;
      }}}
      onError={()=>{if(image.id===serial.current)failed.current=image.id;}}/>}
  </View>;
}
