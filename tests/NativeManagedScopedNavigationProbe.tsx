// SPDX-License-Identifier: GPL-3.0-only
// Synthetic-only D-pad test consumer. Never accepts a user server or key.
import React,{useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {createScopedFileSession} from './immich/managedFileSession';
import type {ScopedFileModule} from './immich/managedFileSession';
import ScopedNavigationScreen from './ui/ScopedNavigationScreen';
import {strings} from './ui/strings';
import {images} from './ScopedFixtureExpected';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
type Session=ReturnType<typeof createScopedFileSession>;
const ids=images.map(v=>v.id);
export default function App(){
  const [session,setSession]=useState<Session|null>(null);
  const [failure,setFailure]=useState(false);
  const started=useRef(false);
  const start=()=>{
    if(started.current)return;started.current=true;
    try{
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9')throw Error('resolver');
      let active='',path='';
      const module:ScopedFileModule={
        openSession:(...args)=>p.openSession(...args),
        startRequest:(token,id,target,method,body,cap)=>{
          if(active)throw Error('overlap');
          const result=p.startRequest(token,id,target,method,body,cap);
          if(result==='none'){active=id;path=target;}
          return result;
        },
        takeRequest:(token,id)=>{
          if(active!==id)throw Error('identity');
          const raw=p.takeRequest(token,id);
          if(raw==='pending')return raw;
          if(raw.startsWith('file:')){
            const expected=images.find(v=>path==='/assets/'+v.id+'/thumbnail?size=thumbnail')?.thumbnail;
            const file=JSON.parse(raw.slice(5));
            if(!expected||file.byteLength!==expected.bytes||file.sha256!==expected.sha256)throw Error('fixture');
          }
          if(p.takeRequest(token,id)!=='invalid_request')throw Error('replay');
          active='';path='';return raw;
        },
        switchScope:(token,scope)=>p.switchScope(token,scope),
        releaseImage:(token,id)=>p.releaseImage(token,id),
        cancel:(token,id)=>p.cancel(token,id),
        closeSession:token=>{const ok=p.closeSession(token);active='';path='';return ok;},
      };
      setSession(createScopedFileSession('https://127.0.0.1:18786','immich-vega-synthetic-network-test',module));
      console.info('IMMICH_SCOPED_NAV','START');
    }catch{setFailure(true);console.info('IMMICH_SCOPED_NAV','FAIL open');}
  };
  return <View style={{flex:1,backgroundColor:'#0d1320'}}>
    <Text style={{fontSize:20,color:'#fff',padding:8}}>LOCAL TEST ONLY: scoped navigation</Text>
    {session?<ScopedNavigationScreen session={session} ids={ids} seconds={10} quality="thumbnail" copy={strings.en}
      onClosed={clean=>console.info('IMMICH_SCOPED_NAV',clean?'CLOSED':'FAIL close')}
      onCleanupFailed={()=>console.info('IMMICH_SCOPED_NAV','FAIL cleanup')}/>:
      failure?<Text testID="session-failed" style={{color:'#fff'}}>Test failed</Text>:
      <Pressable hasTVPreferredFocus testID="open-gallery" onPress={start} style={{padding:20,backgroundColor:'#204263'}}>
        <Text style={{color:'#fff',fontSize:24}}>Open synthetic gallery</Text>
      </Pressable>}
  </View>;
}
