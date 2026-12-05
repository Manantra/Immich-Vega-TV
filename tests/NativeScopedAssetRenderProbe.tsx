// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only: matching packaged image bytes, no transport or file leases.
import React,{useEffect,useRef,useState} from 'react';
import {Image,Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {galleryAssets,previewAssets} from './ScopedRenderAssets';
const delay=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms));
type Tile={source:number;size:number;index:number};
type Display={id:number;tiles:Tile[];gallery:boolean};
export default function App({distinct=false}:{distinct?:boolean}){
  const mode=distinct?'scoped-assets-distinct':'scoped-assets-repeated';
  const manager=useKeplerAppStateManager();
  const active=useRef(manager.getCurrentState()==='active'),mounted=useRef(true),started=useRef(false),fault=useRef(false);
  const serial=useRef(0),ready=useRef(new Set<number>()),total=useRef(0);
  const [display,setDisplay]=useState<Display|null>(null),[message,setMessage]=useState('Ready');
  const report=(m:string)=>{console.info('IMMICH_MEMORY_CONTROL',m);if(mounted.current)setMessage(m);};
  const guard=()=>{if(!mounted.current||!active.current||fault.current)throw Error('foreground or image error');};
  const clear=()=>{serial.current++;ready.current.clear();if(mounted.current)setDisplay(null);};
  useEffect(()=>{
    mounted.current=true;
    const sub=manager.addEventListener('change',state=>{
      active.current=state==='active';
      if(state==='background'&&started.current){fault.current=true;clear();}
    });
    return ()=>{mounted.current=false;sub.remove();serial.current++;ready.current.clear();};
  },[]);
  const phase=async(label:string,ms=12000)=>{guard();report(label);await delay(ms);guard();};
  const show=async(gallery:boolean,index:number)=>{
    guard();ready.current.clear();
    const id=++serial.current;
    const tiles:Tile[]=gallery?galleryAssets[distinct?index:0].map((source,i)=>({source,size:250,index:i})):
      [{source:previewAssets[distinct?index: index%2],size:720,index:0}];
    setDisplay({id,tiles,gallery});
    const deadline=Date.now()+15000;
    while(ready.current.size!==tiles.length&&Date.now()<deadline){guard();await delay(50);}
    guard();if(ready.current.size!==tiles.length)throw Error('readiness');
    total.current+=tiles.length;
  };
  const start=async()=>{
    if(started.current||!active.current)return;
    started.current=true;
    try{
      report('START '+mode);
      await phase('baseline');
      await show(true,0);await phase('gallery-1');
      for(let round=1;round<=6;round++){
        await show(false,2*round-2);await phase('viewer-'+(2*round-1));
        await show(false,2*round-1);await phase('viewer-'+(2*round));
        await show(true,round);await phase('gallery-'+(round+1));
      }
      if(total.current!==96)throw Error('display count');
      clear();await phase('cleared',15000);await phase('idle-late',15000);
      report('ALL PASS');
    }catch{report('FAIL control');}finally{clear();}
  };
  return <View style={{flex:1,padding:28,backgroundColor:'#0d1320',gap:8}}>
    <Text style={{color:'#fff',fontSize:24}}>LOCAL TEST ONLY: {mode}</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:12,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:20}}>Run packaged renderer control</Text>
    </Pressable>
    <Text style={{color:'#fff',fontSize:20}}>{message}</Text>
    {display&&<View key={display.id} style={display.gallery?{width:640,flexDirection:'row',flexWrap:'wrap'}:{width:640,height:360}}>
      {display.tiles.map(tile=><View key={tile.index} style={display.gallery?{width:150,height:104,margin:4,justifyContent:'center',alignItems:'center'}:{flex:1}}>
        <Image source={tile.source} resizeMode="contain" style={display.gallery?{width:144,height:98}:{width:'100%',flex:1}}
          onLoad={event=>{
            if(serial.current!==display.id)return;
            const {width,height}=event.nativeEvent.source;
            const min=display.gallery?98:360;
            if(!Number.isFinite(width)||!Number.isFinite(height)||width<min||height<min||
              width>tile.size||height>tile.size||Math.abs(width-height)>1){fault.current=true;return;}
            ready.current.add(tile.index);
          }}
          onError={()=>{if(serial.current===display.id)fault.current=true;}}/>
      </View>)}
    </View>}
  </View>;
}
