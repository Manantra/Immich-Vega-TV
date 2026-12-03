// SPDX-License-Identifier: GPL-3.0-only
// Disposable, offline diagnostic; never included in the production app.
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {VideoPlayer,KeplerVideoView,KeplerVideoSurfaceView} from '@amazon-devices/react-native-w3cmedia';
type Mode = 'init'|'source'|'surface'|'lean'|'detach';
type State = 'idle'|'opening'|'ready'|'closing'|'error';
const URI = 'file:///pkg/assets/immich-demo.mp4';

function Instance({mode,ready,released,failed,closing,detached}:{
  mode:Mode;ready:()=>void;released:()=>void;failed:()=>void;closing:boolean;detached:()=>void
}) {
  const [surface,setSurface] = useState<VideoPlayer|null>(null);
  const handle=useRef<string|null>(null);
  const metadata=useRef(false);
  const alive=useRef(false);
  const closingRef=useRef(false);
  const finishReady=()=>{if(metadata.current&&(mode!=='detach'||handle.current!==null))ready();};
  const clear=(p:VideoPlayer)=>{
    if(handle.current!==null){
      p.clearSurfaceHandle(handle.current);
      handle.current=null;
    }
  };
  useEffect(()=>{
    let active=true;
    alive.current=true;
    const p=new VideoPlayer();
    let handler: (()=>void)|undefined;
    const error=()=>{if(active)failed();};
    const init=async()=>{
      await p.initialize();
      if(!active)return;
      if(mode==='init'){ready();return;}
      handler=()=>{
        if(!active)return;
        if(!p.paused||p.currentTime!==0||!Number.isFinite(p.duration)||p.duration<=0){failed();return;}
        metadata.current=true;
        finishReady();
      };
      p.addEventListener('loadedmetadata',handler);
      p.addEventListener('error',error);
      if(mode==='surface'||mode==='lean'||mode==='detach')setSurface(p);
      p.src=URI;
    };
    const started=init().catch(error);
    return ()=>{
      active=false;alive.current=false;
      void started.then(async()=>{
        if(mode==='detach')clear(p);
        if(handler)p.removeEventListener('loadedmetadata',handler);
        p.removeEventListener('error',error);
        await p.deinitialize();
        released();
      }).catch(failed);
    };
  },[]);
  useEffect(()=>{
    if(mode!=='detach'||!closing||!surface)return;
    closingRef.current=true;
    try{
      // The surface is still mounted here. Release its documented handle
      // before requesting unmount; deinitialize runs in mount cleanup.
      if(handle.current===null)throw Error('Missing attached surface');
      clear(surface);
      detached();
    }catch{failed();}
  },[closing,surface]);
  return <View style={{height:220,backgroundColor:'#101820'}}>
    {surface&&(mode==='detach'
      ? <KeplerVideoSurfaceView style={{flex:1}} scalingmode="fit"
          onSurfaceViewCreated={h=>{
            if(!alive.current||closingRef.current)return;
            try{
              if(!h||handle.current!==null)throw Error('Unexpected surface');
              surface.setSurfaceHandle(h);
              handle.current=h;
              finishReady();
            }catch{failed();}
          }}
          onSurfaceViewDestroyed={h=>{
            if(handle.current!==h)return;
            try{
              clear(surface);
              if(alive.current&&!closingRef.current)failed();
            }catch{failed();}
          }}/>
      : mode==='lean'
      ? <KeplerVideoView style={{flex:1}} videoPlayer={surface} showControls={false} showCaptions={false} scalingmode="fit"/>
      : <KeplerVideoView style={{flex:1}} videoPlayer={surface}/>)}
  </View>;
}
export default function App(){
  const [mode,setMode]=useState<Mode>('init');
  const [state,setState]=useState<State>('idle');
  const [mounted,setMounted]=useState(false);
  const [cycle,setCycle]=useState(0);
  const locked=useRef(false);
  const failed=()=>{locked.current=true;setState('error');};
  const action=()=>{
    if(state==='idle'&&!locked.current){locked.current=true;setState('opening');setMounted(true);}
    else if(state==='ready'){setState('closing');if(mode!=='detach')setMounted(false);}
  };
  return <View style={{flex:1,padding:40,backgroundColor:'#182434'}}>
    <Text style={{color:'#fff',fontSize:28}}>Offline media memory diagnostic</Text>
    <View style={{flexDirection:'row',gap:18}}>
      {(['init','source','surface','lean','detach'] as const).map(m=>
        <Pressable key={m} testID={'probe-mode-'+m} disabled={state!=='idle'||cycle!==0} onPress={()=>setMode(m)}>
          <Text style={{color:mode===m?'#9cf':'#fff',fontSize:24,padding:12}}>{m}</Text>
        </Pressable>)}
    </View>
    <Text testID={'probe-selected-'+mode} style={{color:'#fff',fontSize:22}}>{mode}</Text>
    <Text testID={'probe-state-'+state} style={{color:'#fff',fontSize:22}}>{state}</Text>
    <Text testID={'probe-cycle-'+cycle} style={{color:'#fff',fontSize:22}}>Released: {cycle}</Text>
    <Pressable testID="probe-action" hasTVPreferredFocus disabled={state!=='idle'&&state!=='ready'} onPress={action}>
      <Text style={{color:'#fff',fontSize:26,padding:12,backgroundColor:'#36537c'}}>{state==='ready'?'Close':'Open'}</Text>
    </Pressable>
    {mounted&&<Instance mode={mode} closing={state==='closing'} detached={()=>setMounted(false)} ready={()=>setState('ready')} failed={failed}
      released={()=>{locked.current=false;setCycle(c=>c+1);setState('idle');}}/>}
  </View>;
}
