// SPDX-License-Identifier: GPL-3.0-only
import React,{useLayoutEffect,useRef,useState} from 'react';
import {ActivityIndicator,Image,StyleSheet,Text,View} from 'react-native';
import type {ViewerQuality} from '../immich/client';
import type {ViewerSource,ViewerState} from './viewerLifecycle';
import {createViewerLifecycle} from './viewerLifecycle';
import type {strings} from './strings';

type Props={
  source:ViewerSource; photoId:string; quality:ViewerQuality; copy:typeof strings.en;
  resizeMethod?:'auto'|'resize'; hideQualityLabel?:boolean;
  onReady:()=>void; onFailed:()=>void; onCleanupFailed?:()=>void;
};
type Controller=ReturnType<typeof createViewerLifecycle>;
type Snapshot={source:ViewerSource;photoId:string;quality:ViewerQuality;owner:Controller;state:ViewerState};

export default function PhotoViewer({source,photoId,quality,copy,resizeMethod,hideQualityLabel=false,onReady,onFailed,onCleanupFailed}:Props){
  const [snapshot,setSnapshot]=useState<Snapshot|null>(null);
  const current=useRef<Controller|null>(null);
  const callbacks=useRef({onReady,onFailed,onCleanupFailed});
  callbacks.current={onReady,onFailed,onCleanupFailed};
  // Invalidate the old callback owner at the React commit boundary.
  useLayoutEffect(()=>{
    const reportCleanupFailure=callbacks.current.onCleanupFailed;
    const owner=createViewerLifecycle(source,photoId,quality,{
      change:state=>{if(current.current===owner)setSnapshot({source,photoId,quality,owner,state});},
      ready:()=>{if(current.current===owner)callbacks.current.onReady();},
      failed:()=>{if(current.current===owner)callbacks.current.onFailed();},
      cleanupFailed:()=>{reportCleanupFailure?.();},
    });
    current.current=owner;
    void owner.start();
    return ()=>{
      if(current.current===owner)current.current=null;
      owner.dispose();
    };
  },[source,photoId,quality]);
  const active=snapshot&&snapshot.source===source&&snapshot.photoId===photoId&&snapshot.quality===quality?snapshot:null;
  const state=active?.state;
  const image=state?.kind==='rendering'||state?.kind==='ready'?state.image:null;
  return <View style={styles.viewerImage}>
    {state?.kind==='failed'?<Text style={styles.error}>{copy.unavailable}</Text>:image?
      <Image accessibilityLabel={copy.preview} source={{uri:image.uri}} resizeMode="contain" resizeMethod={resizeMethod} style={styles.image}
        onLoad={()=>{if(current.current===active?.owner)active.owner.loaded(image);}}
        onError={()=>{if(current.current===active?.owner)active.owner.loadFailed(image);}}/>:
      <ActivityIndicator accessibilityLabel={copy.loading} color="#93c5fd"/>}
    {!!image&&!hideQualityLabel&&<Text testID={"viewer-quality-"+image.quality} style={styles.muted}>
      {image.quality==='preview'?copy.largerPreview:copy.lowPreview}
    </Text>}
  </View>;
}
const styles=StyleSheet.create({
  viewerImage:{flex:1,width:'100%',minHeight:100,alignItems:'center',justifyContent:'center'},
  image:{width:'100%',flex:1,minHeight:0},
  muted:{fontSize:15,color:'#b5c3d6',marginVertical:3},
  error:{fontSize:18,color:'#fca5a5',marginVertical:8},
});
