// SPDX-License-Identifier: GPL-3.0-only
import React,{useEffect,useRef,useState} from 'react';
import {AppState,Pressable,StyleSheet,Text,View} from 'react-native';
import {VideoPlayer,KeplerVideoView} from '@amazon-devices/react-native-w3cmedia';
import {DEMO_VIDEO_URI,formatTime,seekTarget} from './video';
import {strings} from './strings';

type Copy = typeof strings.en;
let cleanupTail: Promise<void> = Promise.resolve();
function Control({label,disabled,onPress,first=false,testID}:{label:string;disabled?:boolean;onPress:()=>void;first?:boolean;testID?:string}) {
  const [focus,setFocus] = useState(false);
  return <Pressable testID={testID} accessibilityRole="button" disabled={disabled} hasTVPreferredFocus={first && !disabled}
    onPress={onPress} onFocus={()=>setFocus(true)} onBlur={()=>setFocus(false)}
    style={[styles.button,focus&&styles.focus,disabled&&styles.disabled]}>
    <Text style={styles.text}>{label}</Text>
  </Pressable>;
}
// Deliberately only supports the bundled synthetic fixture. No remote URI prop.
export default function VideoScreen({copy,onBack}:{copy:Copy;onBack:()=>void}) {
  const [player,setPlayer] = useState<VideoPlayer|null>(null);
  const [status,setStatus] = useState<'loading'|'ready'|'error'>('loading');
  const [paused,setPaused] = useState(true);
  const [duration,setDuration] = useState(NaN);
  const [position,setPosition] = useState(0);
  const activePlayer = useRef<VideoPlayer|null>(null);
  const alive = useRef(false);

  useEffect(()=>{
    let active = true;
    alive.current = true;
    let native:VideoPlayer|null = null;
    let initialized = false;
    let positionTimer: ReturnType<typeof setInterval> | undefined;
    const handlers: Array<[string,()=>void]> = [];
    const start = cleanupTail.then(async()=>{
      if (!active) return;
      const p = new VideoPlayer();
      native = p;
      await p.initialize();
      initialized = true;
      if (!active) return;
      const update = () => {if(active){setDuration(p.duration);setPosition(p.currentTime);}};
      const onReady = () => {if(active){update();setStatus('ready');}};
      const onPause = () => {if(active){update();setPaused(true);}};
      const onPlay = () => {if(active){update();setPaused(false);setStatus('ready');}};
      const onError = () => {if(active){setStatus('error');setPaused(true);}};
      handlers.push(['loadedmetadata',onReady],['durationchange',update],['timeupdate',update],
        ['playing',onPlay],['pause',onPause],['ended',onPause],['seeked',update],['error',onError]);
      handlers.forEach(([event,handler])=>p.addEventListener(event,handler));
      activePlayer.current = p;
      setPlayer(p);
      p.src = DEMO_VIDEO_URI;
      // Some paused seeks do not emit a timely timeupdate on Vega. Read the
      // native clock while foregrounded and release the timer on unmount.
      positionTimer = setInterval(() => {
        if (active && AppState.currentState === 'active') {
          try {update();} catch {}
        }
      }, 500);
      // User explicitly starts playback. No autoplay.
    }).catch(()=>{if(active)setStatus('error');});
    const sub = AppState.addEventListener('change',state=>{
      if(state!=='active' && activePlayer.current) {
        try{activePlayer.current.pause();}catch{}
      }
    });
    const watchdog = setTimeout(()=>{if(active)setStatus(s=>s==='loading'?'error':s);},20000);
    return ()=>{
      active = false;alive.current=false;activePlayer.current=null;
      sub.remove();clearTimeout(watchdog);
      if (positionTimer !== undefined) clearInterval(positionTimer);
      cleanupTail = start.then(async()=>{
        if(!native)return;
        if(initialized){
          handlers.forEach(([event,handler])=>{try{native?.removeEventListener(event,handler);}catch{}});
          try{native.pause();}catch{}
        }
        try{await native.deinitialize();}catch{}
      }).catch(()=>{});
    };
  },[]);
  const toggle = async()=>{
    const p=activePlayer.current;
    if(!p||status==='error'||AppState.currentState==='background'||AppState.currentState==='inactive')return;
    try{
      if(p.paused){
        if(p.ended)p.currentTime=0;
        await p.play();
      }else p.pause();
    }catch{if(alive.current&&activePlayer.current===p)setStatus('error');}
  };
  const seek=(delta:number)=>{
    const p=activePlayer.current;
    if(!p||status!=='ready')return;
    const target=seekTarget(p.currentTime,p.duration,delta);
    if(target!==null){try{p.currentTime=target;setPosition(target);}catch{setStatus('error');}}
  };
  const fraction=Number.isFinite(duration)&&duration>0&&Number.isFinite(position)?Math.max(0,Math.min(1,position/duration)):0;
  return <View style={styles.root}>
    <View style={styles.surface}>{player&&<KeplerVideoView style={styles.video} videoPlayer={player}/>}</View>
    {status==='loading'&&<Text style={styles.text}>{copy.videoLoading}</Text>}
    {status==='error'&&<Text accessibilityRole="alert" style={styles.text}>{copy.videoError}</Text>}
    <View style={styles.track}><View style={[styles.fill,{width:`${Math.round(fraction*100)}%` as `${number}%`}]}/></View>
    <Text testID="video-position" style={styles.text}>{formatTime(position)} / {formatTime(duration)}</Text>
    <View style={styles.controls}>
      <Control testID="video-seek-back" label={copy.seekBack} onPress={()=>seek(-10)} disabled={status!=='ready'||!Number.isFinite(duration)}/>
      <Control testID="video-play-pause" label={paused?copy.play:copy.pauseVideo} first={status==='ready'} onPress={()=>{void toggle();}} disabled={!player||status!=='ready'}/>
      <Control testID="video-seek-ahead" label={copy.seekAhead} onPress={()=>seek(10)} disabled={status!=='ready'||!Number.isFinite(duration)}/>
      <Control testID="video-back" label={copy.back} onPress={onBack}/>
    </View>
  </View>;
}
const styles=StyleSheet.create({
  root:{flex:1},surface:{flex:1,minHeight:140,backgroundColor:'#000'},video:{flex:1},
  text:{fontSize:18,color:'#fff',marginVertical:6},
  track:{height:6,backgroundColor:'#334155',marginTop:12},fill:{height:6,backgroundColor:'#93c5fd'},
  controls:{flexDirection:'row',flexWrap:'wrap',gap:12},
  button:{padding:12,borderRadius:8,borderWidth:3,borderColor:'transparent',backgroundColor:'#233249'},
  focus:{borderColor:'#93c5fd'},disabled:{opacity:0.5}
});
