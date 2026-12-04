// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only: full gallery owner + actual PhotoViewer + scoped native bridge.
import React,{useEffect,useLayoutEffect,useRef,useState} from 'react';
import {Image,Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {createScopedFileSession} from './immich/managedFileSession';
import type {ScopedFileModule,ImageScope} from './immich/managedFileSession';
import {createGalleryThumbnailPage,createGalleryThumbnailWindow} from './ui/galleryThumbnailWindow';
import type {ThumbnailTile} from './ui/galleryThumbnailWindow';
import {createViewerLifecycle} from './ui/viewerLifecycle';
import type {ViewerSource} from './ui/viewerLifecycle';
import PhotoViewer from './ui/PhotoViewer';
import {strings} from './ui/strings';
import {images} from './ScopedFixtureExpected';
type Probe=typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
type Session=ReturnType<typeof createScopedFileSession>;
const origin='https://127.0.0.1:18786',key='immich-vega-synthetic-network-test';
const delay=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms));
const ids=images.map(v=>v.id);
// Matched non-rendering control: retain the same viewer owner and release
// protocol, but acknowledge the file lease without mounting a native Image.
function OwnershipViewer({source,photoId,onReady,onFailed,onCleanupFailed}:{
  source:ViewerSource;photoId:string;onReady:()=>void;onFailed:()=>void;onCleanupFailed:()=>void;
}){
  useLayoutEffect(()=>{
    const owner=createViewerLifecycle(source,photoId,'preview',{
      change:state=>{if(state.kind==='rendering'){
        if(!state.image.uri.startsWith('file://')||state.image.quality!=='preview'){owner.loadFailed(state.image);return;}
        owner.loaded(state.image);
      }},
      ready:onReady,failed:onFailed,cleanupFailed:onCleanupFailed,
    });
    void owner.start();
    return ()=>owner.dispose();
  },[source,photoId]);
  return <View style={{flex:1}}><Text style={{color:'#fff'}}>Preview lease held (not rendered)</Text></View>;
}
export default function App({extended=false,ownershipOnly=false,focusWindow=false,thumbnailViewer=false,forceResize=false}:{extended?:boolean;ownershipOnly?:boolean;focusWindow?:boolean;thumbnailViewer?:boolean;forceResize?:boolean}){
  const rounds=extended||ownershipOnly||focusWindow||thumbnailViewer||forceResize?6:1;
  const resizeMethod=forceResize?'resize':undefined;
  const viewerQuality=thumbnailViewer?'thumbnail':'preview';
  const mode=forceResize?'scoped-gallery-resize-long':thumbnailViewer?'scoped-gallery-thumbnail-long':focusWindow?'scoped-gallery-focus-long':ownershipOnly?'scoped-gallery-ownership-long':extended?'scoped-gallery-long':'scoped-gallery-render';
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active'),mounted=useRef(true),started=useRef(false),fault=useRef(false);
  const session=useRef<Session|null>(null),gallery=useRef<ReturnType<typeof createGalleryThumbnailPage>|null>(null);
  const serial=useRef(0),loaded=useRef(0),latest=useRef<readonly ThumbnailTile[]>([]);
  const readyTiles=useRef(new Map<string,string>());
  const [tiles,setTiles]=useState<readonly ThumbnailTile[]>([]);
  const [view,setView]=useState<{source:ViewerSource;photoId:string;serial:number}|null>(null);
  const [message,setMessage]=useState('Ready');
  const report=(m:string)=>{console.info('IMMICH_MEMORY_CONTROL',m);if(mounted.current)setMessage(m);};
  const guard=()=>{if(!mounted.current||!foreground.current||fault.current)throw Error('foreground');};
  const publish=(next:readonly ThumbnailTile[])=>{
    latest.current=next;
    for(const [id,uri] of readyTiles.current)if(!next.some(t=>t.id===id&&t.uri===uri))readyTiles.current.delete(id);
    if(ownershipOnly)for(const t of next)if(t.state==='ready'&&t.uri?.startsWith('file://'))readyTiles.current.set(t.id,t.uri);
    if(mounted.current)setTiles(next);
  };
  const clear=()=>{
    serial.current++;gallery.current?.close();gallery.current=null;publish([]);
    if(mounted.current)setView(null);
  };
  const close=()=>{
    clear();
    const s=session.current;session.current=null;
    if(s&&!s.close()){fault.current=true;return false;}
    return true;
  };
  useEffect(()=>{
    mounted.current=true;
    const sub=manager.addEventListener('change',state=>{
      foreground.current=state==='active';
      if(state==='background'&&started.current){fault.current=true;close();}
    });
    return ()=>{mounted.current=false;sub.remove();close();};
  },[]);
  const phase=async(label:string,ms=12000)=>{guard();report(label);await delay(ms);guard();};
  const wait=async(done:()=>boolean)=>{
    const deadline=Date.now()+20000;
    while(!done()&&Date.now()<deadline){guard();await delay(50);}
    guard();if(!done())throw Error('render deadline');
  };
  const start=async()=>{
    if(started.current||!foreground.current)return;
    started.current=true;
    try{
      report('START '+mode);
      const p=(require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe:Probe}).ImmichTransportProbe;
      if(p.resolverVersion()!=='curl 8.23.0 c-ares 1.34.9')throw Error('resolver');
      let nativeId='',nativePath='',scope:ImageScope='gallery',requests=0,terminals=0,releases=0,switches=0,closes=0;
      const held=new Map<string,number>(),seen=new Set<string>();
      const module:ScopedFileModule={
        openSession:(...args)=>p.openSession(...args),
        startRequest:(token,id,path,method,body,limit)=>{
          if(nativeId)throw Error('overlap');
          if(path.includes('/thumbnail')){
            const used=[...held.values()].reduce((a,b)=>a+b,0);
            if(held.size>=(scope==='gallery'&&!focusWindow?12:2))throw Error('count');
            if(scope==='gallery'&&(!path.endsWith('size=thumbnail')||limit!==Math.min(512*1024,4*1024*1024-used)))throw Error('budget');
            if(scope==='viewer'&&(!path.endsWith('size='+viewerQuality)||limit!==(thumbnailViewer?2:6)*1024*1024))throw Error('viewer');
          }
          const result=p.startRequest(token,id,path,method,body,limit);
          if(result==='none'){nativeId=id;nativePath=path;requests++;}
          return result;
        },
        takeRequest:(token,id)=>{
          if(nativeId!==id)throw Error('wrong id');
          const raw=p.takeRequest(token,id);
          if(raw==='pending')return raw;
          if(raw.startsWith('file:')){
            const value=JSON.parse(raw.slice(5));
            const expected=scope==='gallery'||thumbnailViewer?
              images.find(v=>nativePath==='/assets/'+v.id+'/thumbnail?size=thumbnail')?.thumbnail:
              nativePath==='/assets/'+images[0].id+'/thumbnail?size=preview'?images[0].preview:
              nativePath==='/assets/'+images[1].id+'/thumbnail?size=preview'?images[1].preview:undefined;
            if(scope==='viewer'&&thumbnailViewer&&!ids.slice(0,2).some(id=>nativePath==='/assets/'+id+'/thumbnail?size=thumbnail'))throw Error('viewer route');
            if(!expected||value.byteLength!==expected.bytes||value.sha256!==expected.sha256||seen.has(value.path))throw Error('fingerprint');
            seen.add(value.path);held.set(id,value.byteLength);
          }
          if(p.takeRequest(token,id)!=='invalid_request')throw Error('replay');
          nativeId='';nativePath='';terminals++;return raw;
        },
        releaseImage:(token,id)=>{
          if(nativeId||!held.has(id))throw Error('release ownership');
          const ok=p.releaseImage(token,id);
          if(ok){held.delete(id);releases++;}
          return ok;
        },
        switchScope:(token,next)=>{
          if(nativeId||held.size||next===scope)throw Error('uncleared scope');
          const ok=p.switchScope(token,next);
          if(ok){scope=next;switches++;}
          return ok;
        },
        cancel:(token,id)=>p.cancel(token,id),
        closeSession:token=>{
          const ok=p.closeSession(token);
          nativeId='';nativePath='';held.clear();if(ok)closes++;
          return ok;
        },
      };
      session.current=createScopedFileSession(origin,key,module,'gallery');
      const s=session.current;
      const version=async()=>{if(await s.client.version()!==2)throw Error('version');};
      const showPage=async()=>{
        gallery.current=(focusWindow?createGalleryThumbnailWindow:createGalleryThumbnailPage)(s.source(),{
          change:publish,cleanupFailed:()=>{fault.current=true;},
        });
        gallery.current.show(ids,0);
        const ready=(targets:readonly string[])=>latest.current.length===12&&readyTiles.current.size===targets.length&&
          latest.current.every(t=>targets.includes(t.id)?t.state==='ready'&&!!t.uri&&readyTiles.current.get(t.id)===t.uri:!t.uri);
        await wait(()=>ready(focusWindow?ids.slice(0,2):ids));
        if(held.size!==(focusWindow?2:12))throw Error('gallery count');
        const before=requests;
        gallery.current.show(ids,11);
        if(focusWindow){
          await wait(()=>ready(ids.slice(10,12)));
          if(requests!==before+2||held.size!==2)throw Error('focus window count');
        }else if(requests!==before||readyTiles.current.size!==12)throw Error('focus reload');
      };
      const showViewer=async(i:number)=>{
        const n=++serial.current;
        setView({source:s.source(),photoId:ids[i],serial:n});
        await wait(()=>loaded.current===n);
        if(held.size!==1)throw Error('viewer count');
      };
      await version();await phase('baseline');
      await showPage();await version();await phase('gallery-1');
      for(let round=1;round<=rounds;round++){
        if(!await s.switchScope('viewer')||latest.current.some(t=>t.uri)||held.size!==0)throw Error('gallery switch');
        gallery.current=null;publish([]);
        await showViewer(0);await phase('viewer-'+(2*round-1));
        await showViewer(1);await phase('viewer-'+(2*round));
        serial.current++;setView(null);
        if(!await s.switchScope('gallery')||held.size!==0)throw Error('viewer switch');
        await showPage();await phase('gallery-'+(round+1));
      }
      const expected=(focusWindow?4:12)*(rounds+1)+2*rounds;
      if(!close()||Number(requests)!==expected+2||Number(terminals)!==expected+2||
        Number(releases)!==expected||Number(switches)!==2*rounds||Number(closes)!==1||
        seen.size!==expected)throw Error('cleanup');
      await phase('cleared',15000);await phase('idle-late',15000);
      report('ALL PASS');
    }catch{report('FAIL control');}
    finally{close();}
  };
  return <View style={{flex:1,padding:28,backgroundColor:'#0d1320',gap:8}}>
    <Text style={{color:'#fff',fontSize:24}}>LOCAL TEST ONLY: {forceResize?'full gallery with forced resize':thumbnailViewer?'full gallery with thumbnail viewer':focusWindow?'two-thumbnail focus window':ownershipOnly?'gallery ownership without rendering':'full gallery rendering'}</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:12,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:20}}>Run scoped gallery test</Text>
    </Pressable>
    <Text style={{color:'#fff',fontSize:20}}>{message}</Text>
    {!!tiles.length&&<View style={{width:640,flexDirection:'row',flexWrap:'wrap'}}>
      {tiles.map((tile,i)=><View key={tile.id} style={{width:150,height:104,margin:4,backgroundColor:'#273345',justifyContent:'center',alignItems:'center'}}>
        {tile.uri&&!ownershipOnly?<Image key={tile.uri} source={{uri:tile.uri}} resizeMode="contain" resizeMethod={resizeMethod} style={{width:144,height:98}}
          onLoad={event=>{
            if(!latest.current.some(t=>t.id===tile.id&&t.uri===tile.uri))return;
            const {width,height}=event.nativeEvent.source;
            if(width<=0||height<=0||!Number.isFinite(width)||!Number.isFinite(height)){fault.current=true;return;}
            readyTiles.current.set(tile.id,tile.uri!);
          }}
          onError={()=>{
            if(latest.current.some(t=>t.id===tile.id&&t.uri===tile.uri)){
              gallery.current?.loadFailed(tile.id,tile.uri!);fault.current=true;
            }
          }}/>:<Text style={{color:'#fff'}}>Photo {i+1}</Text>}
      </View>)}
    </View>}
    {view&&<View style={{width:640,height:360}}>
      {ownershipOnly?<OwnershipViewer key={view.serial} source={view.source} photoId={view.photoId}
        onReady={()=>{if(serial.current===view.serial)loaded.current=view.serial;}}
        onFailed={()=>{if(serial.current===view.serial)fault.current=true;}}
        onCleanupFailed={()=>{fault.current=true;}}/>:
      <PhotoViewer key={view.serial} source={view.source} photoId={view.photoId} quality={viewerQuality} resizeMethod={resizeMethod} copy={strings.en}
        onReady={()=>{if(serial.current===view.serial)loaded.current=view.serial;}}
        onFailed={()=>{if(serial.current===view.serial)fault.current=true;}}
        onCleanupFailed={()=>{fault.current=true;}}/>}
    </View>}
  </View>;
}
