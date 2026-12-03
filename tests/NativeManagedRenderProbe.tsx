// SPDX-License-Identifier: GPL-3.0-only
// Test-only: direct replacement of one Image, then actual background/warm return.
import React,{useEffect,useRef,useState} from 'react';
import {Image,Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {createManagedSession} from './immich/managedSession';
import type {ManagedSessionModule} from './immich/managedSession';
import {ImmichError} from './immich/client';
import {validDisplaySize} from './managedFormatDimensions';
import {images} from './RenderFixtureExpected';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
type Session=ReturnType<typeof createManagedSession>;
const delay=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms));
const origin='https://127.0.0.1:18786',key='immich-vega-synthetic-network-test';
const prefix='data:image/png;base64,';
function verify(uri:string,index:number){
  const check=images[index];
  if(!uri.startsWith(prefix)||uri.length-prefix.length!==check.length)throw Error('image length or MIME');
  let hash=2166136261;
  for(let i=prefix.length;i<uri.length;i++)hash=Math.imul(hash^uri.charCodeAt(i),16777619)>>>0;
  if(hash!==check.hash)throw Error('fingerprint');
}
export default function App(){
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active'),mounted=useRef(true),started=useRef(false);
  const session=useRef<Session|null>(null),allowBackground=useRef(false),background=useRef(false),fault=useRef(false);
  const serial=useRef(0),loaded=useRef(0),failed=useRef(0),displayed=useRef(false);
  const [image,setImage]=useState({uri:'',id:0}),[message,setMessage]=useState('Ready');
  const report=(text:string)=>{console.info('IMMICH_MEMORY_CONTROL',text);if(mounted.current)setMessage(text);};
  const guard=()=>{if(!mounted.current||!foreground.current||fault.current)throw Error('foreground');};
  const clear=()=>{displayed.current=false;setImage({uri:'',id:++serial.current});};
  const phase=async(label:string,ms=12000)=>{guard();report(label);await delay(ms);guard();};
  useEffect(()=>{
    mounted.current=true;
    const update=(state:unknown)=>{
      foreground.current=state==='active';
      if(state==='background'&&started.current){
        if(!allowBackground.current||!displayed.current||!session.current){fault.current=true;}
        const before=Date.now();
        session.current?.close();session.current=null;clear();
        const elapsed=Date.now()-before;
        if(elapsed<0||elapsed>=1000)fault.current=true;
        background.current=true;allowBackground.current=false;
        console.info('IMMICH_RENDER_LIFECYCLE',fault.current?'FAIL background':'CLOSED background '+elapsed+'ms');
      }
    };
    const sub=manager.addEventListener('change',update);update(manager.getCurrentState());
    return ()=>{mounted.current=false;sub.remove();session.current?.close();session.current=null;};
  },[]);
  const start=async()=>{
    if(started.current||!foreground.current)return;
    started.current=true;
    try{
      report('START split-render');
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9')throw Error('resolver');
      let token='',oldToken='',reads=0,tags=0,closes=0,starts=0;
      const module:ManagedSessionModule={
        openSession:(...args)=>{token=p.openSession(...args);return token;},
        startRequest:(...args)=>{starts++;return p.startRequest(...args);},
        takeRequest:(...args)=>{const r=p.takeRequest(...args);if(r.startsWith('image:'))tags++;return r;},
        takeImageBody:(t,id)=>{
          const body=p.takeImageBody(t,id);reads++;
          if(p.takeImageBody(t,id)!==''||(oldToken&&p.takeImageBody(oldToken,id)!==''))throw Error('replay');
          return body;
        },
        cancel:(...args)=>p.cancel(...args),
        closeSession:t=>{const ok=p.closeSession(t);if(ok)closes++;else fault.current=true;return ok;},
      };
      const open=()=>createManagedSession(origin,key,module,undefined,{encodedImages:true,splitImages:true});
      session.current=open();
      if(await session.current.client.version()!==2)throw Error('version');
      await phase('baseline');
      // Keep the large response local to the synchronous state update/async
      // request helper, not the suspended measurement loop.
      const show=async(index:number)=>{
        const result=await session.current!.client.viewerImage(images[index].id);
        guard();
        if(result.quality!=='preview')throw Error('fallback');
        verify(result.uri,index);
        const id=++serial.current;displayed.current=false;setImage({uri:result.uri,id});
        return id;
      };
      for(let cycle=1;cycle<=6;cycle++){
        guard();
        const id=await show((cycle-1)%3);
        const deadline=Date.now()+10000;
        while(mounted.current&&foreground.current&&loaded.current!==id&&failed.current!==id&&Date.now()<deadline)await delay(50);
        guard();
        if(loaded.current!==id||failed.current===id)throw Error('renderer');
        displayed.current=true;
        if(cycle===3){
          const old=session.current!;
          oldToken=token;allowBackground.current=true;
          report('display-3');
          const deadline=Date.now()+45000;
          while(mounted.current&&!fault.current&&(!background.current||!foreground.current)&&Date.now()<deadline)await delay(100);
          guard();
          if(!background.current||session.current||displayed.current||Number(closes)!==1)throw Error('background cleanup');
          try{await old.client.version();throw Error('stale adapter delivered');}
          catch(e){if(!(e instanceof ImmichError)||e.kind!=='network')throw e;}
          session.current=open();
          if(token===oldToken||p.closeSession(oldToken)||await session.current.client.version()!==2)throw Error('recovery');
          console.info('IMMICH_RENDER_LIFECYCLE','RECOVERED');
          await phase('resumed');
        }else await phase('display-'+cycle);
      }
      clear();session.current?.close();session.current=null;
      if(Number(tags)!==6||Number(reads)!==6||Number(starts)!==8||Number(closes)!==2)throw Error('request counts');
      await phase('cleared',15000);
      await phase('idle-late',15000);
      report('ALL PASS');
    }catch{report('FAIL control');}
    finally{session.current?.close();session.current=null;if(mounted.current)clear();}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: repeated image rendering</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run split-render control</Text>
    </Pressable>
    <Text style={{color:'#fff',fontSize:24}}>{message}</Text>
    {!!image.uri&&<Image key={image.id} source={{uri:image.uri}} style={{width:640,height:360}} resizeMode="contain"
      onLoad={event=>{if(image.id===serial.current){
        const {width,height}=event.nativeEvent.source;
        if(validDisplaySize(width,height,1024,1024))loaded.current=image.id;
        else failed.current=image.id;
      }}}
      onError={()=>{if(image.id===serial.current)failed.current=image.id;}}/>}
  </View>;
}
