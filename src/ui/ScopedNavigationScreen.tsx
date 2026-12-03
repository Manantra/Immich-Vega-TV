// SPDX-License-Identifier: GPL-3.0-only
// Evaluation screen; no production app wiring or real-server login.
import React,{useEffect,useLayoutEffect,useRef,useState} from 'react';
import {BackHandler,Image,Pressable,StyleSheet,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {createScopedNavigation} from './scopedNavigation';
import type {NavigationState} from './scopedNavigation';
import {createGalleryThumbnailPage} from './galleryThumbnailWindow';
import type {ThumbnailTile} from './galleryThumbnailWindow';
import {pageRange} from './gallery';
import type {SlideSeconds} from './gallery';
import type {ViewerQuality} from '../immich/client';
import type {ViewerSource} from './viewerLifecycle';
import PhotoViewer from './PhotoViewer';
import type {strings} from './strings';

type Nav=ReturnType<typeof createScopedNavigation>;
type Session=Parameters<typeof createScopedNavigation>[0];
type Copy=typeof strings.en;
type Props={session:Session;ids:readonly string[];quality:ViewerQuality;seconds:SlideSeconds;copy:Copy;
  onClosed?:(clean:boolean)=>void;onCleanupFailed?:()=>void};
function Action({label,testID,onPress,onFocus,first=false,disabled=false,children,tile=false}:{
  label:string;testID:string;onPress:()=>void;onFocus?:()=>void;first?:boolean;disabled?:boolean;children?:React.ReactNode;tile?:boolean;
}){
  const [focused,setFocused]=useState(false);
  return <Pressable testID={testID} accessibilityLabel={label} accessibilityRole="button"
    hasTVPreferredFocus={first} disabled={disabled} onPress={onPress}
    onFocus={()=>{setFocused(true);onFocus?.();}} onBlur={()=>setFocused(false)}
    style={[styles.action,tile&&styles.tile,focused&&styles.focus,disabled&&styles.disabled]}>
    {children}<Text numberOfLines={1} style={styles.label}>{label}</Text>
  </Pressable>;
}
function Gallery({state,ids,nav,copy,cleanupFailed}:{state:Extract<NavigationState,{kind:'gallery'}>;ids:readonly string[];nav:Nav;copy:Copy;cleanupFailed:()=>void}){
  const range=pageRange(state.page,ids.length);
  const owner=useRef<ReturnType<typeof createGalleryThumbnailPage>|null>(null);
  const [tiles,setTiles]=useState<readonly ThumbnailTile[]>([]);
  const latest=useRef<readonly ThumbnailTile[]>([]);
  const [loaded,setLoaded]=useState<ReadonlyMap<string,string>>(new Map());
  useLayoutEffect(()=>{
    let current=true;
    const g=createGalleryThumbnailPage(state.source,{change:next=>{
      if(!current)return;
      latest.current=next;setTiles(next);
      setLoaded(previous=>new Map([...previous].filter(([id,uri])=>next.some(t=>t.id===id&&t.uri===uri))));
    },cleanupFailed});
    owner.current=g;
    return ()=>{current=false;owner.current=null;latest.current=[];g.close();};
  },[state.source]);
  useLayoutEffect(()=>{
    owner.current?.show(ids.slice(range.start,range.end),state.focus-range.start);
  },[ids,state.source,range.start,range.end,state.focus]);
  const allReady=tiles.length===range.end-range.start&&tiles.every(t=>!!t.uri&&loaded.get(t.id)===t.uri);
  return <>
    <Text testID="gallery-heading" style={styles.heading}>{copy.library} · {copy.page} {state.page+1}</Text>
    <Text testID={allReady?'gallery-all-ready':'gallery-loading'} style={styles.label}>{loaded.size}/{range.end-range.start}</Text>
    <View style={styles.controls}>
      <Action testID="start-slideshow" label={copy.slideshow} onPress={()=>{void nav.open(state.focus,true);}} disabled={ids.length<2}/>
      {range.start>0&&<Action testID="previous-page" label={copy.previousPage} onPress={()=>nav.page(-1)}/>}
      {range.end<ids.length&&<Action testID="next-page" label={copy.nextPage} onPress={()=>nav.page(1)}/>}
      <Action testID="close-gallery" label={copy.disconnect} onPress={()=>{void nav.back();}}/>
    </View>
    <View style={styles.grid}>{ids.slice(range.start,range.end).map((id,i)=>{
      const index=range.start+i,tile=tiles.find(t=>t.id===id),uri=tile?.uri;
      return <Action key={id} testID={'photo-card-'+index} label={copy.photoPosition+' '+(index+1)} tile
        first={state.focus===index} onFocus={()=>nav.focus(index)} onPress={()=>{void nav.open(index);}}>
        <View style={styles.thumbnail}>{uri?<Image key={uri} source={{uri}} resizeMode="contain" style={styles.image}
          onLoad={event=>{
            if(!latest.current.some(t=>t.id===id&&t.uri===uri))return;
            const {width,height}=event.nativeEvent.source;
            if(!Number.isFinite(width)||!Number.isFinite(height)||width<=0||height<=0){owner.current?.loadFailed(id,uri);return;}
            setLoaded(previous=>new Map(previous).set(id,uri));
          }}
          onError={()=>owner.current?.loadFailed(id,uri)}/>:
          <Text style={styles.label}>{tile?.state==='failed'?copy.unavailable:copy.loading}</Text>}</View>
      </Action>;
    })}</View>
  </>;
}
export default function ScopedNavigationScreen({session,ids,quality,seconds,copy,onClosed,onCleanupFailed}:Props){
  const manager=useKeplerAppStateManager();
  const nav=useRef<Nav|null>(null);
  const [state,setState]=useState<NavigationState|null>(null);
  const callbacks=useRef({onClosed,onCleanupFailed});callbacks.current={onClosed,onCleanupFailed};
  const cleanupFailed=()=>{callbacks.current.onCleanupFailed?.();nav.current?.close(true);};
  useLayoutEffect(()=>{
    let active=true;
    const n=createScopedNavigation(session,ids,seconds,next=>{if(active)setState(next);});
    nav.current=n;setState(n.snapshot());
    return ()=>{active=false;nav.current=null;const ok=n.close();if(!ok)callbacks.current.onCleanupFailed?.();};
  },[session,ids,seconds]);
  useEffect(()=>{
    const back=BackHandler.addEventListener('hardwareBackPress',()=>{
      if(!nav.current||['closed','failed'].includes(nav.current.snapshot().kind))return false;
      void nav.current.back();return true;
    });
    const check=(s:unknown)=>{if(s!=='active')nav.current?.close();};
    const sub=manager.addEventListener('change',check);check(manager.getCurrentState());
    return ()=>{back.remove();sub.remove();};
  },[manager]);
  useEffect(()=>{
    if(state?.kind==='closed'||state?.kind==='failed')callbacks.current.onClosed?.(state.kind==='closed');
  },[state?.kind]);
  const n=nav.current;
  return <View style={styles.root}>
    {state?.kind==='gallery'&&n&&<Gallery key={'page-'+state.page} state={state} ids={ids} nav={n} copy={copy} cleanupFailed={cleanupFailed}/>}
    {state?.kind==='viewer'&&n&&<View style={styles.viewer} testID={state.ready?'viewer-image-ready':'viewer-image-pending'}>
      <PhotoViewer key={state.revision} source={state.source} photoId={ids[state.index]} quality={quality} copy={copy}
        onReady={()=>n.ready(state.revision)} onFailed={()=>n.failed(state.revision)} onCleanupFailed={cleanupFailed}/>
      <Text testID={'viewer-position-'+(state.index+1)} style={styles.label}>{copy.photoPosition} {state.index+1}/{ids.length}</Text>
      <Text testID={state.playing?'slideshow-playing':'slideshow-paused'} style={styles.label}>{state.playing?copy.slideshowRunning:copy.slideshowStopped}</Text>
      <View style={styles.controls}>
        <Action testID="previous-photo" label={copy.previous} onPress={()=>n.move(-1)} disabled={ids.length<2}/>
        <Action testID="slideshow-toggle" label={state.playing?copy.pause:copy.resume} onPress={()=>n.toggle()} disabled={ids.length<2||(!state.ready&&!state.playing)}/>
        <Action testID="next-photo" label={copy.next} first={ids.length>1} onPress={()=>n.move(1)} disabled={ids.length<2}/>
        <Action testID="return-gallery" label={copy.returnGallery} first={ids.length===1} onPress={()=>{void n.back();}}/>
      </View>
    </View>}
    {(!state||state.kind==='switching')&&<Text testID="scope-switching" style={styles.heading}>{copy.loading}</Text>}
    {state?.kind==='closed'&&<Text testID="session-closed" style={styles.heading}>{copy.disconnect}</Text>}
    {state?.kind==='failed'&&<Text testID="session-failed" style={styles.heading}>{copy.network}</Text>}
  </View>;
}
const styles=StyleSheet.create({
  root:{flex:1,paddingHorizontal:24,paddingVertical:12,backgroundColor:'#0d1320',gap:6},
  heading:{fontSize:24,color:'#fff',fontWeight:'600'},
  label:{fontSize:16,color:'#e2e8f0'},
  controls:{flexDirection:'row',gap:8,alignItems:'center'},
  action:{padding:6,borderRadius:8,borderWidth:3,borderColor:'transparent',backgroundColor:'#233249'},
  focus:{borderColor:'#93c5fd',backgroundColor:'#334d70'},disabled:{opacity:.5},
  grid:{flexDirection:'row',flexWrap:'wrap',gap:6},
  tile:{width:'23.8%',minWidth:116},
  thumbnail:{height:80,backgroundColor:'#182438',justifyContent:'center',alignItems:'center'},
  image:{width:'100%',height:'100%'},viewer:{flex:1,alignItems:'center',gap:6},
});
