// SPDX-License-Identifier: GPL-3.0-only
// Disposable, offline diagnostic; never included in the production app.
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,Text,View} from 'react-native';
import {VideoPlayer,KeplerVideoView} from '@amazon-devices/react-native-w3cmedia';
type Mode = 'init'|'source'|'surface';
type State = 'idle'|'opening'|'ready'|'closing'|'error';
const URI = 'file:///pkg/assets/immich-demo.mp4';

function Instance({mode,ready,released,failed}:{mode:Mode;ready:()=>void;released:()=>void;failed:()=>void}) {
  const [surface,setSurface] = useState<VideoPlayer|null>(null);
  useEffect(()=>{
    let active=true;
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
        ready();
      };
      p.addEventListener('loadedmetadata',handler);
      p.addEventListener('error',error);
      if(mode==='surface')setSurface(p);
      p.src=URI;
    };
    const started=init().catch(error);
    return ()=>{
      active=false;
      void started.then(async()=>{
        if(handler)p.removeEventListener('loadedmetadata',handler);
        p.removeEventListener('error',error);
        await p.deinitialize();
        released();
      }).catch(failed);
    };
  },[]);
  return <View style={{height:220,backgroundColor:'#101820'}}>
    {surface&&<KeplerVideoView style={{flex:1}} videoPlayer={surface}/>}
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
    else if(state==='ready'){setState('closing');setMounted(false);}
  };
  return <View style={{flex:1,padding:40,backgroundColor:'#182434'}}>
    <Text style={{color:'#fff',fontSize:28}}>Offline media memory diagnostic</Text>
    <View style={{flexDirection:'row',gap:18}}>
      {(['init','source','surface'] as const).map(m=>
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
    {mounted&&<Instance mode={mode} ready={()=>setState('ready')} failed={failed}
      released={()=>{locked.current=false;setCycle(c=>c+1);setState('idle');}}/>}
  </View>;
}
