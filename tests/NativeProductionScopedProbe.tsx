// SPDX-License-Identifier: GPL-3.0-only
// Direct runtime check of the actual production-candidate module.
// No live endpoint, no real credential, no private certificate.
import React,{useState,useRef} from 'react';
import {Pressable,Text,View} from 'react-native';
import {createProductionScopedFileSession} from './immich/managedFileSession';
import type {ScopedFileModule} from './immich/managedFileSession';
const origin='https://127.0.0.1:18787';
const asset='/assets/12345678-1234-4234-8234-000000000002';
const wait=(ms:number)=>new Promise<void>(resolve=>setTimeout(resolve,ms));
async function terminal(m:ScopedFileModule,token:string,id:string){
  const until=Date.now()+15000;
  for(let n=0;n<300&&Date.now()<until;n++){
    const value=m.takeRequest(token,id);
    if(value!=='pending')return value;
    await wait(50);
  }
  throw Error('poll deadline');
}
export default function App(){
  const [lines,setLines]=useState(['READY']);
  const started=useRef(false);
  async function run(){
    if(started.current)return;
    started.current=true;
    let token='',count=0,m:ScopedFileModule|undefined;
    let bound:ReturnType<typeof createProductionScopedFileSession>|undefined;
    const report=(line:string)=>{console.info('IMMICH_PRODUCTION_SCOPED_CHECK',line);setLines(previous=>[...previous,line]);};
    const check=(ok:boolean,label:string)=>{if(!ok)throw Error(label);count++;report('PASS '+label);};
    try{
      m=(require('@amazon-devices/immichscopedtransport') as typeof import('@amazon-devices/immichscopedtransport')).ImmichScopedTransport;
      check(m.openSession('http://127.0.0.1:18787','/api','synthetic-a','gallery')==='','HTTP rejected');
      check(m.openSession(origin,'/../api','synthetic-a','gallery')==='','prefix rejected');
      check(m.openSession(origin,'/api','','gallery')==='','empty key rejected');
      token=m.openSession(origin,'/api','synthetic-a','gallery');
      check(!!token,'gallery session opened');
      check(m.openSession(origin,'/api','synthetic-b','gallery')==='','replacement rejected');
      const start=(path:string,method='GET',limit=65536)=>m!.startRequest(token,'immich-1',path,method,'',limit);
      check(start('/albums','DELETE')==='invalid_input','mutation rejected');
      check(start('https://other.invalid/api/albums')==='invalid_input','absolute path rejected');
      check(start('/people/12345678-1234-4234-8234-000000000002/thumbnail')==='invalid_input','portrait rejected');
      check(start(asset+'/original')==='invalid_input','original rejected');
      check(start(asset+'/video/playback')==='invalid_input','video rejected');
      check(start(asset+'/thumbnail?size=preview')==='invalid_input','gallery preview rejected');
      check(start(asset+'/thumbnail?size=thumbnail','GET',524289)==='invalid_input','gallery limit rejected');
      check(m.startRequest('wrong','immich-1','/server/version','GET','',65536)==='invalid_session','wrong token rejected');
      check(!m.releaseImage(token,'immich-1')&&!m.cancel(token,'immich-1'),'unknown lease and request rejected');
      check(m.switchScope(token,'viewer')&&m.switchScope(token,'gallery'),'scope transitions');
      check(start('/server/version')==='none','request admitted');
      check(await terminal(m,token,'immich-1')==='done:{"error":"network"}','closed loopback network error');
      check(start('/server/version')==='invalid_input','replayed request rejected');
      const first=token;
      check(m.closeSession(first),'first session closed');token='';
      token=m.openSession(origin,'/api','synthetic-b','gallery');
      check(!!token&&token!==first&&!m.closeSession(first),'replacement isolates old token');
      check(m.startRequest(first,'immich-2','/server/version','GET','',65536)==='invalid_session','old request rejected');
      check(m.closeSession(token),'second session closed');token='';
      bound=createProductionScopedFileSession(origin,'synthetic-c',m);
      let rejected=false;
      try{await bound.client.version();}catch(e){rejected=e instanceof Error&&e.message==='network';}
      check(rejected,'production client network mapping');
      const source=bound.source();
      check(await bound.refreshScope(),'production source renewed');
      rejected=false;
      try{await source.viewerImage('12345678-1234-4234-8234-000000000002',undefined,'thumbnail');}catch(e){rejected=e instanceof Error&&e.message==='network';}
      check(rejected,'old source rejected');
      check(bound.close()&&bound.close(),'production close affirmed');
      bound=undefined;
      if(count!==26)throw Error('check count mismatch');
      report('ALL PASS 26');
    }catch(error){report('FAIL '+(error instanceof Error?error.message:'unknown'));}
    finally{
      if(bound&&!bound.close())report('FAIL cleanup');
      if(token&&m&&!m.closeSession(token))report('FAIL cleanup');
    }
  }
  return <View style={{flex:1,padding:42,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:30}}>Production scoped module check</Text>
    <Pressable hasTVPreferredFocus onPress={run} style={{padding:20,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run offline policy checks</Text>
    </Pressable>
    {lines.slice(-12).map((line,i)=><Text key={i} style={{color:'#fff',fontSize:21}}>{line}</Text>)}
  </View>;
}
