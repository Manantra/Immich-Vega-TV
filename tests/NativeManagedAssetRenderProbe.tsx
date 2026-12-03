// SPDX-License-Identifier: GPL-3.0-only
// Renderer-only control: same three packaged PNGs, no data URI or network.
import React,{useEffect,useRef,useState} from 'react';
import {Image,Pressable,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {validDisplaySize} from './managedFormatDimensions';
const assets=[require('./RenderA.png'),require('./RenderB.png'),require('./RenderC.png')];
const delay=(ms:number)=>new Promise<void>(r=>setTimeout(r,ms));
export default function App(){
  const manager=useKeplerAppStateManager();
  const foreground=useRef(manager.getCurrentState()==='active'),mounted=useRef(true),started=useRef(false);
  const allowBackground=useRef(false),background=useRef(false),fault=useRef(false);
  const serial=useRef(0),loaded=useRef(0),failed=useRef(0),displayed=useRef(false);
  const [image,setImage]=useState({index:-1,id:0}),[message,setMessage]=useState('Ready');
  const report=(text:string)=>{console.info('IMMICH_MEMORY_CONTROL',text);if(mounted.current)setMessage(text);};
  const guard=()=>{if(!mounted.current||!foreground.current||fault.current)throw Error('foreground');};
  const clear=()=>{displayed.current=false;setImage({index:-1,id:++serial.current});};
  const phase=async(label:string,ms=12000)=>{guard();report(label);await delay(ms);guard();};
  useEffect(()=>{
    mounted.current=true;
    const update=(state:unknown)=>{
      foreground.current=state==='active';
      if(state==='background'&&started.current){
        if(!allowBackground.current||!displayed.current)fault.current=true;
        const before=Date.now();
        clear();
        const elapsed=Date.now()-before;
        if(elapsed<0||elapsed>=1000)fault.current=true;
        background.current=true;allowBackground.current=false;
        console.info('IMMICH_RENDER_LIFECYCLE',fault.current?'FAIL background':'CLEARED background '+elapsed+'ms');
      }
    };
    const sub=manager.addEventListener('change',update);update(manager.getCurrentState());
    return ()=>{mounted.current=false;sub.remove();};
  },[]);
  const start=async()=>{
    if(started.current||!foreground.current)return;
    started.current=true;
    try{
      report('START asset-render');
      await phase('baseline');
      for(let cycle=1;cycle<=6;cycle++){
        guard();
        const id=++serial.current;displayed.current=false;
        setImage({index:(cycle-1)%3,id});
        const deadline=Date.now()+10000;
        while(mounted.current&&foreground.current&&loaded.current!==id&&failed.current!==id&&Date.now()<deadline)await delay(50);
        guard();
        if(loaded.current!==id||failed.current===id)throw Error('renderer');
        displayed.current=true;
        if(cycle===3){
          allowBackground.current=true;
          report('display-3');
          const deadline=Date.now()+45000;
          while(mounted.current&&!fault.current&&(!background.current||!foreground.current)&&Date.now()<deadline)await delay(100);
          guard();
          if(!background.current||displayed.current)throw Error('background cleanup');
          console.info('IMMICH_RENDER_LIFECYCLE','RECOVERED');
          await phase('resumed');
        }else await phase('display-'+cycle);
      }
      clear();
      await phase('cleared',15000);
      await phase('idle-late',15000);
      report('ALL PASS');
    }catch{report('FAIL control');}
    finally{if(mounted.current)clear();}
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>LOCAL TEST ONLY: packaged image rendering</Text>
    <Pressable hasTVPreferredFocus onPress={start} style={{padding:24,alignSelf:'flex-start',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>Run asset-render control</Text>
    </Pressable>
    <Text style={{color:'#fff',fontSize:24}}>{message}</Text>
    {image.index>=0&&<Image key={image.id} source={assets[image.index]} style={{width:640,height:360}} resizeMode="contain"
      onLoad={event=>{if(image.id===serial.current){
        const {width,height}=event.nativeEvent.source;
        if(validDisplaySize(width,height,1024,1024))loaded.current=image.id;
        else failed.current=image.id;
      }}}
      onError={()=>{if(image.id===serial.current)failed.current=image.id;}}/>}
  </View>;
}
