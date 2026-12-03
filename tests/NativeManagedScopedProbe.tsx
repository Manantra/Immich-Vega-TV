// SPDX-License-Identifier: GPL-3.0-only
// Test-only: exercise the generated bridge before adding any renderer.
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {images} from './ScopedFixtureExpected';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
type Quality='thumbnail'|'preview';
const origin='https://127.0.0.1:18786',key='immich-vega-synthetic-network-test';
const delay=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms));
export default function App(){
  const manager=useKeplerAppStateManager();
  const running=useRef(false),closed=useRef(false),owner=useRef<{p:Probe,token:string}|null>(null);
  const [message,setMessage]=useState('Ready');
  const report=(m:string)=>{console.info('IMMICH_SCOPED_PROBE',m);setMessage(m);};
  const dispose=()=>{
    closed.current=true;
    const session=owner.current;owner.current=null;
    return !session||session.p.closeSession(session.token);
  };
  useEffect(()=>{
    const sub=manager.addEventListener('change',state=>{if(state==='background'){dispose();}});
    return ()=>{sub.remove();dispose();};
  },[]);
  const start=async()=>{
    if(running.current||closed.current||manager.getCurrentState()!=='active')return;
    running.current=true;
    try{
      report('START scoped bridge');
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9')throw Error('resolver');
      if(p.openSession(origin,'/api',key,'invalid')||p.openSession('https://example.test','/api',key,'gallery'))throw Error('admission');
      const token=p.openSession(origin,'/api',key,'gallery');
      if(!token)throw Error('open');
      owner.current={p,token};
      const check=()=>{if(closed.current||manager.getCurrentState()!=='active')throw Error('closed');};
      let sequence=0;
      const requestId=()=> 'immich-'+(++sequence);
      async function take(id:string){
        for(let i=0;i<300;i++){
          check();const raw=p.takeRequest(token,id);
          if(raw!=='pending'){
            if(p.takeRequest(token,id)!=='invalid_request')throw Error('replay');
            return raw;
          }
          await delay(50);
        }
        throw Error('timeout');
      }
      const path=(i:number,q:Quality)=>'/assets/'+images[i].id+'/thumbnail?size='+q;
      async function version(){
        const id=requestId();
        if(p.startRequest(token,id,'/server/version','GET','',65536)!=='none')throw Error('version start');
        if(await take(id)!=='done:{"error":"none","status":200,"mime":"application/json","body":"eyJtYWpvciI6Mn0="}')throw Error('version');
      }
      const uris=new Set<string>();
      let directory='';
      async function load(i:number,q:Quality,scope:'gallery'|'viewer'){
        const expected=q==='thumbnail'?images[i].thumbnail:(i===0?images[0].preview:images[1].preview);
        const id=requestId(),cap=scope==='gallery'?512*1024:6*1024*1024;
        if(p.startRequest(token,id,path(i,q),'GET','',cap)!=='none')throw Error('start');
        if(p.switchScope(token,scope==='gallery'?'viewer':'gallery')||p.releaseImage(token,id))throw Error('active');
        const raw=await take(id);
        if(!raw.startsWith('file:')||raw.length>512)throw Error('terminal');
        const f=JSON.parse(raw.slice(5));
        const re=scope==='gallery'?/^\/tmp\/immich-scoped-probe-v1\/gallery\/gallery-page-[A-Za-z0-9]{6}\/thumb-[1-9][0-9]*\.png$/:/^\/tmp\/immich-scoped-probe-v1\/viewer\/immich-probe-[A-Za-z0-9]{6}\/immich-[1-9][0-9]*\.png$/;
        const name=scope==='gallery'?'thumb-'+sequence+'.png':id+'.png';
        if(Object.keys(f).sort().join(',')!=='byteLength,mime,path,sha256,status'||
           f.status!==200||f.mime!=='image/png'||f.byteLength!==expected.bytes||f.sha256!==expected.sha256||
           typeof f.path!=='string'||!re.test(f.path)||!f.path.endsWith('/'+name)||uris.has(f.path))throw Error('metadata');
        const next=f.path.slice(0,f.path.lastIndexOf('/'));
        if(directory&&directory!==next)throw Error('directory');
        directory=next;uris.add(f.path);return id;
      }
      await version();
      if(p.startRequest(token,requestId(),path(0,'preview'),'GET','',512*1024)!=='invalid_input')throw Error('gallery scope');
      let first='';
      for(let i=0;i<12;i++){
        const id=await load(i,'thumbnail','gallery');if(!i)first=id;
      }
      if(p.startRequest(token,requestId(),path(0,'thumbnail'),'GET','',512*1024)!=='limit')throw Error('gallery cap');
      await version();
      report('PASS 12 gallery leases');
      if(!p.switchScope(token,'viewer')||p.releaseImage(token,first))throw Error('viewer switch');
      directory='';
      const viewer=await load(0,'preview','viewer');await load(1,'preview','viewer');
      if(p.startRequest(token,requestId(),path(0,'preview'),'GET','',6*1024*1024)!=='busy')throw Error('viewer cap');
      report('PASS 2 viewer leases');
      if(!p.switchScope(token,'gallery')||p.releaseImage(token,viewer))throw Error('gallery switch');
      directory='';
      const last=await load(0,'thumbnail','gallery');
      if(!p.releaseImage(token,last)||p.releaseImage(token,last)||!p.closeSession(token)||p.closeSession(token))throw Error('cleanup');
      owner.current=null;
      const fresh=p.openSession(origin,'/api',key,'viewer');
      if(!fresh||fresh===token)throw Error('fresh');
      owner.current={p,token:fresh};
      if(p.switchScope(token,'gallery')||p.releaseImage(token,last)||!p.closeSession(fresh))throw Error('stale token');
      owner.current=null;closed.current=true;report('ALL PASS scoped bridge');
    }catch{dispose();report('FAIL scoped bridge');}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: scoped native bridge</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run synthetic scope test</Text>
    </Pressable>
    <Text style={{color:'#fff',fontSize:24}}>{message}</Text>
  </View>;
}
