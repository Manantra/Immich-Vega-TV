// SPDX-License-Identifier: GPL-3.0-only
// Full JS adapter against a real, fixture-only native session.
import React,{useEffect,useRef,useState} from 'react';
import {Image,Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {createManagedSession} from './immich/managedSession';
import type {ManagedSessionModule} from './immich/managedSession';
import {ImmichError} from './immich/client';
import {expected} from './ImageFixtureExpected';
import {validDisplaySize} from './managedFormatDimensions';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe & {takeImageBody?:(token:string,id:string)=>string};
type Session=ReturnType<typeof createManagedSession>;
const origin='https://127.0.0.1:18786',key='immich-vega-synthetic-network-test';
const firstId='12345678-1234-4234-8234-123456789002';
const secondId='12345678-1234-4234-8234-123456789003';
const jpegId='12345678-1234-4234-8234-123456789004';
const webpId='12345678-1234-4234-8234-123456789005';
function checkImage(uri:string,kind:'thumbnail'|'preview'|'jpeg'|'webp'){
  const mime=kind==='jpeg'||kind==='webp'?kind:'png';
  const prefix='data:image/'+mime+';base64,';
  if(!uri.startsWith(prefix))throw Error('image MIME');
  const data=uri.slice(prefix.length), check=expected[kind];
  let hash=2166136261;
  for(let i=0;i<data.length;i++)hash=Math.imul(hash^data.charCodeAt(i),16777619)>>>0;
  if(data.length!==check.length||hash!==check.hash)throw Error('image integrity '+kind);
}
const delay=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms));
async function rejected(promise:Promise<unknown>){
  try{await promise;return false;}catch(e){return e instanceof ImmichError&&e.kind==='network';}
}
export default function App({splitImages=false}:{splitImages?:boolean}={}){
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active');
  const active=useRef<Session|null>(null);
  const started=useRef(false),closed=useRef(false),mounted=useRef(true);
  const [lines,setLines]=useState(['READY']);
  const [image,setImage]=useState({uri:'',id:0});
  const imageLoaded=useRef(0),imageFailed=useRef(0),imageId=useRef(0);
  const dimensions=useRef({width:0,height:0});
  const renderResult=useRef('pending');
  const phase=async(label:string)=>{
    if(!mounted.current||!foreground.current)throw Error('lost foreground');
    console.info('IMMICH_MEMORY_PHASE',label);
    await delay(12000);
    if(!mounted.current||!foreground.current)throw Error('lost foreground');
  };
  const display=async(uri:string,label:string,width:number,height:number)=>{
    const id=++imageId.current;
    dimensions.current={width,height};
    renderResult.current='pending';
    setImage({uri,id});
    const deadline=Date.now()+10000;
    while(mounted.current&&imageLoaded.current!==id&&imageFailed.current!==id&&Date.now()<deadline)await delay(50);
    const ok=imageLoaded.current===id&&imageFailed.current!==id;
    console.info('IMMICH_RENDER_RESULT',label+' '+(ok?renderResult.current:renderResult.current==='pending'?'timeout':renderResult.current));
    // Keep a failed phase distinct from a successfully rendered image.
    if(!ok)setImage({uri:'',id:++imageId.current});
    await phase(ok?label:label+'-failed');
    return ok;
  };
  const report=(message:string)=>{
    console.info('IMMICH_LIFECYCLE_PROBE',message);
    if(mounted.current)setLines(old=>[...old,message]);
  };
  useEffect(()=>{
    mounted.current=true;
    const update=(state:unknown)=>{
      foreground.current=state==='active';
      if(state==='background'&&active.current&&!closed.current){
        try{
          const session=active.current;
          const before=Date.now();
          session.close();
          const ms=Date.now()-before;
          if(ms<0||ms>=1000)throw Error('close timing');
          active.current=null;
          closed.current=true;
          report('SESSION CLOSED background '+ms+'ms');
        }catch(error){report('FAIL '+String(error));}
      }
    };
    const sub=manager.addEventListener('change',update);
    update(manager.getCurrentState());
    return ()=>{mounted.current=false;sub.remove();active.current?.close();active.current=null;};
  },[]);
  const start=async()=>{
    if(started.current||!foreground.current)return;
    started.current=true;
    try{
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9')throw Error('resolver mismatch');
      if(p.openSession('https://example.invalid','/api',key)||p.openSession(origin,'/wrong',key)||
         p.openSession(origin,'/api','wrong'))throw Error('fixture policy');
      let nativeStarts=0,nativeCloses=0,closeAccepted=false;
      let currentToken='',oldToken='',oldId='',polls=0,limitResults=0,splitTags=0,splitReads=0;
      if(splitImages&&typeof p.takeImageBody!=='function')throw Error('missing split method');
      const module:ManagedSessionModule={
        openSession:(...args)=>{currentToken=p.openSession(...args);return currentToken;},
        startRequest:(...args)=>{
          nativeStarts++;
          if(nativeStarts===1){oldToken=args[0];oldId=args[1];}
          return p.startRequest(...args);
        },
        takeRequest:(...args)=>{
          polls++;const result=p.takeRequest(...args);
          if(result==='done:{"error":"limit"}')limitResults++;
          if(result.startsWith('image:')){if(!splitImages||result.length>256)throw Error('split metadata');splitTags++;}
          return result;
        },
        takeImageBody:splitImages?(token,id)=>{
          const result=p.takeImageBody!(token,id);
          splitReads++;
          // The real native slot must reject a second read, and a stale token.
          if(p.takeImageBody!(token,id)!==''||p.takeImageBody!(oldToken,id)!=='')throw Error('body replay');
          return result;
        }:undefined,
        cancel:(...args)=>p.cancel(...args),
        closeSession:token=>{nativeCloses++;closeAccepted=p.closeSession(token);return closeAccepted;},
      };
      const session=createManagedSession(origin,key,module,undefined,{encodedImages:true,splitImages});
      active.current=session;
      const first=rejected(session.client.albums());
      const queued=rejected(session.client.version());
      if(nativeStarts!==1)throw Error('queue admission');
      report('REQUEST STARTED');
      const deadline=Date.now()+20000;
      while(mounted.current&&(!closed.current||!foreground.current)&&Date.now()<deadline)await delay(100);
      if(!mounted.current)return;
      if(!closed.current||!foreground.current||!await first||!await queued||
         nativeStarts!==1||nativeCloses!==1||!closeAccepted||
         p.takeRequest(oldToken,oldId)!=='invalid_request')throw Error('close or queue mismatch');
      const count=polls;
      if(!await rejected(session.client.version()))throw Error('closed adapter reused');
      await delay(150);
      if(polls!==count||nativeStarts!==1)throw Error('stale polling');
      const next=createManagedSession(origin,key,module,undefined,{encodedImages:true,splitImages});
      active.current=next;
      if(currentToken===oldToken)throw Error('token reused');
      const version=next.client.version();
      if(p.takeRequest(oldToken,oldId)!=='invalid_request'||p.closeSession(oldToken))throw Error('stale token');
      if(await version!==2||Number(nativeStarts)!==2)throw Error('recovery response');
      await phase('baseline');
      const thumb=next.client.preview(firstId);
      const queuedThumb=next.client.preview(secondId);
      const navigation=next.client.version();
      const [thumbUri,queuedUri,major]=await Promise.all([thumb,queuedThumb,navigation]);
      if(major!==2)throw Error('priority version');
      checkImage(thumbUri,'thumbnail');checkImage(queuedUri,'thumbnail');
      const failed:string[]=[];
      {
        const full=await next.client.viewerImage(firstId);
        if(full.quality!=='preview')throw Error('valid preview downgraded');
        checkImage(full.uri,'preview');
        if(!await display(full.uri,'png',1024,1024))failed.push('png');
      }
      const fallback=await next.client.viewerImage(secondId);
      if(fallback.quality!=='thumbnail'||limitResults!==1)throw Error('oversize not rejected');
      checkImage(fallback.uri,'thumbnail');
      if(Number(nativeStarts)!==8)throw Error('image request count');
      {
        const jpg=await next.client.viewerImage(jpegId);
        if(jpg.quality!=='preview')throw Error('JPEG fallback');
        checkImage(jpg.uri,'jpeg');
        if(!await display(jpg.uri,'jpeg',1920,1080))failed.push('jpeg');
      }
      {
        const webp=await next.client.viewerImage(webpId);
        if(webp.quality!=='preview')throw Error('WebP fallback');
        checkImage(webp.uri,'webp');
        if(!await display(webp.uri,'webp',1920,1080))failed.push('webp');
      }
      if(Number(nativeStarts)!==10)throw Error('format request count');
      if(splitImages&&(Number(splitTags)!==6||Number(splitReads)!==6))throw Error('split response count');
      setImage({uri:'',id:++imageId.current});
      await phase('cleared');
      next.close();
      if(Number(nativeCloses)!==2||!closeAccepted)throw Error('fresh close failed');
      active.current=null;
      if(failed.length)throw Error('image renderer '+failed.join(','));
      report('ALL PASS');
    }catch(error){report('FAIL '+String(error));}
    finally{active.current?.close();active.current=null;}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: managed image formats</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run JPEG/WebP and memory diagnostic</Text>
    </Pressable>
    {!!image.uri&&<Image key={image.id} source={{uri:image.uri}} style={{width:640,height:360}} resizeMode="contain"
      onLoad={event=>{
        if(image.id!==imageId.current)return;
        const source=event.nativeEvent.source;
        const w=source?.width,h=source?.height;
        if(!validDisplaySize(w,h,dimensions.current.width,dimensions.current.height)){
          renderResult.current='dimension mismatch '+String(w)+'x'+String(h);
          imageFailed.current=image.id;
        }else{
          renderResult.current='loaded '+String(w)+'x'+String(h);
          imageLoaded.current=image.id;
        }
      }}
      onError={()=>{if(image.id===imageId.current){renderResult.current='onError';imageFailed.current=image.id;}}}/>}
    {lines.map((line,i)=><Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
