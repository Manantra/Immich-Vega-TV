// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only: actual app PhotoViewer + managed file adapter + native module.
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {createManagedFileSession} from './immich/managedFileSession';
import type {ManagedFileModule} from './immich/managedFileSession';
import {ImmichError} from './immich/client';
import PhotoViewer from './ui/PhotoViewer';
import {strings} from './ui/strings';
import {images} from './FileFixtureExpected';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
type Session=ReturnType<typeof createManagedFileSession>;
const delay=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms));
const origin='https://127.0.0.1:18786',key='immich-vega-synthetic-network-test';
export default function App(){
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active'),mounted=useRef(true),started=useRef(false);
  const session=useRef<Session|null>(null),allowBackground=useRef(false),background=useRef(false),fault=useRef(false);
  const serial=useRef(0),loaded=useRef(0),failed=useRef(0),displayed=useRef(false);
  const [view,setView]=useState<{source:Session;photoId:string;id:number}|null>(null),[message,setMessage]=useState('Ready');
  const report=(text:string)=>{console.info('IMMICH_MEMORY_CONTROL',text);if(mounted.current)setMessage(text);};
  const guard=()=>{if(!mounted.current||!foreground.current||fault.current)throw Error('foreground');};
  const clear=()=>{displayed.current=false;serial.current++;setView(null);};
  const close=()=>{
    const s=session.current;session.current=null;
    if(s&&!s.close()){fault.current=true;return false;}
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
      report('START file-viewer-render');
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9')throw Error('resolver');
      let nativeId='',nativePath='',lastToken='',requests=0,releases=0,closes=0,terminals=0;
      // Observe the actual native interface. No bypass of adapter admission,
      // cancellation, ownership or response validation.
      const module:ManagedFileModule={
        openSession:(...args)=>{
          const token=p.openSession(...args);
          if(!token||token===lastToken)return '';
          if(p.recoveredCount()!==0){p.closeSession(token);return '';}
          lastToken=token;return token;
        },
        startRequest:(token,id,path,method,body,limit)=>{
          if(nativeId)throw Error('overlap');
          const result=p.startRequest(token,id,path,method,body,limit);
          if(result==='none'){nativeId=id;nativePath=path;requests++;}
          return result;
        },
        takeRequest:(token,id)=>{
          if(nativeId!==id)throw Error('wrong id');
          const raw=p.takeRequest(token,id);
          if(raw==='pending')return raw;
          if(raw.startsWith('file:')){
            const expected=images.find(v=>nativePath==='/assets/'+v.id+'/thumbnail?size=preview');
            if(!expected||raw.length>512)throw Error('unexpected fixture');
            const value=JSON.parse(raw.slice(5));
            if(value.byteLength!==expected.bytes||value.sha256!==expected.sha256)throw Error('fixture fingerprint');
          }
          if(p.takeRequest(token,id)!=='invalid_request')throw Error('replay');
          nativeId='';nativePath='';terminals++;
          return raw;
        },
        releaseImage:(token,id)=>{
          if(nativeId)throw Error('release while active');
          if(!p.releaseImage(token,id))return false;
          releases++;return true;
        },
        cancel:(token,id)=>p.cancel(token,id),
        closeSession:token=>{
          const ok=p.closeSession(token);
          nativeId='';nativePath='';
          if(ok)closes++;
          return ok;
        },
      };
      const open=()=>{session.current=createManagedFileSession(origin,key,module);};
      const version=async()=>{if(await session.current!.client.version()!==2)throw Error('version');};
      const rejected=async(promise:Promise<unknown>)=>{
        try{await promise;}catch(e){if(e instanceof ImmichError&&e.kind==='network')return;}
        throw Error('expected local refusal');
      };
      open();await version();
      await phase('baseline');
      for(let cycle=1;cycle<=6;cycle++){
        guard();
        const expected=images[(cycle-1)%3];
        const n=++serial.current;displayed.current=false;
        // The real app component owns the request and its lease. This harness
        // never receives a file URI or releases a delivered lease itself.
        setView({source:session.current!,photoId:expected.id,id:n});
        const deadline=Date.now()+15000;
        while(mounted.current&&foreground.current&&loaded.current!==n&&failed.current!==n&&Date.now()<deadline)await delay(50);
        guard();
        if(loaded.current!==n||failed.current===n)throw Error('viewer load');
        const expectedReleases=cycle<=3?cycle-1:cycle-2;
        if(releases!==expectedReleases)throw Error('viewer cleanup');
        displayed.current=true;
        if(cycle===3){
          const old=session.current!;
          allowBackground.current=true;report('display-3');
          const deadline=Date.now()+45000;
          while(mounted.current&&!fault.current&&(!background.current||!foreground.current)&&Date.now()<deadline)await delay(100);
          guard();
          if(!background.current||session.current||displayed.current)throw Error('background cleanup');
          await rejected(old.viewerImage(expected.id));
          open();await version();
          console.info('IMMICH_RENDER_LIFECYCLE','RECOVERED');
          await phase('resumed');
        }else await phase('display-'+cycle);
      }
      clear();
      if(!close()||requests!==8||terminals!==8||releases!==4||closes!==2)throw Error('cleanup');
      await phase('cleared',15000);
      await phase('idle-late',15000);
      report('ALL PASS');
    }catch{report('FAIL control');}
    finally{close();if(mounted.current)clear();}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: application photo viewer</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run application viewer control</Text>
    </Pressable>
    <Text style={{color:'#fff',fontSize:24}}>{message}</Text>
    {view&&<View style={{width:640,height:360}}>
      <PhotoViewer key={view.id} source={view.source} photoId={view.photoId} quality="preview" copy={strings.en}
        onReady={()=>{if(view.id===serial.current)loaded.current=view.id;}}
        onFailed={()=>{if(view.id===serial.current)failed.current=view.id;}}
        onCleanupFailed={()=>{fault.current=true;}}/>
    </View>}
  </View>;
}
