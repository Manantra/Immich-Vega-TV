// SPDX-License-Identifier: GPL-3.0-only
// Offline-only two-account consumer of the real scoped navigation screen.
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {createScopedFileSession} from './immich/managedFileSession';
import type {ScopedFileModule} from './immich/managedFileSession';
import ScopedNavigationScreen from './ui/ScopedNavigationScreen';
import {strings} from './ui/strings';
import {expectedImages} from './OfflineNavigationExpected';

type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
type Session=ReturnType<typeof createScopedFileSession>;
type Active={account:0|1;session:Session};
const ids=Array.from({length:12},(_,i)=>'12345678-1234-4234-8234-'+String(i+2).padStart(12,'0'));
const keys=['synthetic-navigation-a','synthetic-navigation-b'] as const;
export default function App(){
  const manager=useKeplerAppStateManager();
  const current=useRef<Active|null>(null);
  const phase=useRef<0|1|2|-1>(0);
  const [next,setNext]=useState<0|1|2|-1>(0);
  const [active,setActive]=useState<Active|null>(null);
  const report=(message:string)=>console.info('IMMICH_OFFLINE_NAV',message);
  const advance=(owner:Active,clean:boolean)=>{
    if(current.current!==owner)return;
    current.current=null;
    phase.current=clean?(owner.account===0?1:2):-1;
    setActive(null);setNext(phase.current);
    report(clean?(owner.account===0?'CLOSED A':'CLOSED B'):'FAIL cleanup');
  };
  useEffect(()=>()=>{const owner=current.current;current.current=null;if(owner)owner.session.close();},[]);
  const start=()=>{
    if(current.current||phase.current===2||phase.current===-1||manager.getCurrentState()!=='active')return;
    const account=phase.current;
    try{
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(p.resolverVersion()!=='offline-navigation-audit-v2')throw Error('wrong fixture');
      const expected=expectedImages[account];
      let issued=0;
      const module:ScopedFileModule={
        openSession:(...args)=>p.openSession(...args),
        startRequest:(...args)=>p.startRequest(...args),
        takeRequest:(token,id)=>{
          const raw=p.takeRequest(token,id);
          if(raw.startsWith('file:')){
            const file=JSON.parse(raw.slice(5));
            if(file.mime!=='image/png'||file.byteLength!==expected.bytes||file.sha256!==expected.sha256)throw Error('fixture identity');
            if(p.takeRequest(token,id)!=='invalid_request')throw Error('replay');
            issued++;
          }
          return raw;
        },
        switchScope:(...args)=>p.switchScope(...args),
        cancel:(...args)=>p.cancel(...args),
        releaseImage:(...args)=>p.releaseImage(...args),
        closeSession:(token)=>{
          const clean=p.closeSession(token);
          if(clean)report('AUDITED CLOSE '+(account===0?'A':'B')+' '+issued);
          else report('FAIL native close audit');
          return clean;
        },
      };
      const owner={account,session:createScopedFileSession('https://example.test',keys[account],module)};
      current.current=owner;setActive(owner);
      report(account===0?'OPEN A':'OPEN B');
    }catch{phase.current=-1;setNext(-1);report('FAIL open');}
  };
  return <View style={{flex:1,backgroundColor:'#0d1320'}}>
    <Text style={{color:'#fff',fontSize:20,padding:8}}>OFFLINE TEST ONLY: two synthetic accounts</Text>
    {active?<ScopedNavigationScreen key={active.account} session={active.session} ids={ids} seconds={10} quality="preview" copy={strings.en}
      onClosed={clean=>advance(active,clean)} onCleanupFailed={()=>advance(active,false)}/>:
      next===2?<Text testID="offline-nav-complete" style={{color:'#fff'}}>Both sessions closed</Text>:
      next===-1?<Text testID="offline-nav-failed" style={{color:'#fff'}}>Test failed</Text>:
      <Pressable hasTVPreferredFocus testID={next===0?'open-account-a':'open-account-b'} onPress={start} style={{padding:20,backgroundColor:'#204263'}}>
        <Text style={{color:'#fff',fontSize:24}}>Open synthetic account {next===0?'A (blue)':'B (orange)'}</Text>
      </Pressable>}
  </View>;
}
