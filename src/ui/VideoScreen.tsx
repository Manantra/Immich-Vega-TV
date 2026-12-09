// SPDX-License-Identifier: GPL-3.0-only
import React,{useEffect,useRef,useState} from 'react';
import {Pressable,StyleSheet,Text,View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {VideoPlayer,KeplerVideoView} from '@amazon-devices/react-native-w3cmedia';
import {DEMO_VIDEO_URI,formatTime,seekTarget} from './video';
import {strings} from './strings';
import {createPlayerLifecycleQueue,createPlayerRelease} from './playerLifecycle';

type Copy = typeof strings.en;
const players = createPlayerLifecycleQueue();
let nextPlayerId = 0;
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
  const [revision,setRevision] = useState(0);
  // A replay starts a fresh, serialized native player after the previous
  // player is released. Never rely on seeking an exhausted native pipeline.
  return <VideoInstance key={revision} copy={copy} onBack={onBack}
    replayRequested={revision > 0} onReplay={()=>setRevision(n=>n+1)}/>;
}
function VideoInstance({copy,onBack,replayRequested,onReplay}:{
  copy:Copy;onBack:()=>void;replayRequested:boolean;onReplay:()=>void
}) {
  const manager = useKeplerAppStateManager();
  const foreground = useRef(manager.getCurrentState() === 'active');
  const [isForeground,setIsForeground] = useState(foreground.current);
  const pendingPlay = useRef(false);
  const [starting,setStarting] = useState(false);
  const [player,setPlayer] = useState<VideoPlayer|null>(null);
  const [status,setStatus] = useState<'loading'|'ready'|'error'>('loading');
  const [paused,setPaused] = useState(true);
  const [ended,setEnded] = useState(false);
  const endedRef = useRef(false);
  const replayIntent = useRef(replayRequested && foreground.current);
  const [duration,setDuration] = useState(NaN);
  const [position,setPosition] = useState(0);
  const activePlayer = useRef<VideoPlayer|null>(null);
  const alive = useRef(false);

  const startPlayback = async(p:VideoPlayer) => {
    if(!alive.current||!foreground.current||activePlayer.current!==p||pendingPlay.current)return;
    pendingPlay.current=true;setStarting(true);
    try{
      await p.play();
      if(alive.current&&activePlayer.current===p&&!foreground.current){try{p.pause();}catch{}}
    }catch{if(alive.current&&activePlayer.current===p)setStatus('error');}
    finally{pendingPlay.current=false;if(alive.current)setStarting(false);}
  };
  useEffect(()=>{
    let active = true;
    alive.current = true;
    let native:VideoPlayer|null = null;
    let initialized = false;
    let positionTimer: ReturnType<typeof setInterval> | undefined;
    const handlers: Array<[string,()=>void]> = [];
    const id = ++nextPlayerId;
    const report = (event:string) => console.info('IMMICH_VIDEO_LIFECYCLE', id, event);
    const prepareRelease = () => {
      if(!native||!initialized)return;
      handlers.forEach(([event,handler])=>{try{native?.removeEventListener(event,handler);}catch{}});
      try{native.pause();}catch{}
    };
    const release = createPlayerRelease(async()=>{
      if(!native)return;
      prepareRelease();
      report('DEINITIALIZE');
      await native.deinitialize();
      report('DEINITIALIZED');
    },()=>{
      if(!native||!initialized)return false;
      prepareRelease();
      report('DEINITIALIZE_SYNC');
      const result=native.deinitializeSync(1000);
      report(result==='success'?'DEINITIALIZED_SYNC':'CLEANUP_SYNC_FAILED');
      return result==='success';
    });
    const lease = players.acquire(async(isOpen)=>{
      if (!active || !isOpen()) return;
      if (!foreground.current) {setStatus('error');return;}
      const p = new VideoPlayer();
      native = p;
      report('INITIALIZE');
      await p.initialize();
      initialized = true;
      report('INITIALIZED');
      if (!active || !isOpen()) return;
      const update = () => {if(active){setDuration(p.duration);setPosition(p.currentTime);}};
      const onReady = () => {
        if(!active)return;
        update();setStatus('ready');
        if(replayIntent.current){
          replayIntent.current=false;
          void startPlayback(p);
        }
      };
      const onPause = () => {if(active){update();setPaused(true);}};
      const onEnded = () => {if(active){endedRef.current=true;setEnded(true);onPause();}};
      const onPlay = () => {if(active){if(!foreground.current){try{p.pause();}catch{};return;}update();endedRef.current=false;setEnded(false);setPaused(false);setStatus('ready');}};
      const onError = () => {if(active){setStatus('error');setPaused(true);}};
      handlers.push(['loadedmetadata',onReady],['durationchange',update],['timeupdate',update],
        ['playing',onPlay],['pause',onPause],['ended',onEnded],['seeked',update],['error',onError]);
      handlers.forEach(([event,handler])=>p.addEventListener(event,handler));
      activePlayer.current = p;
      setPlayer(p);
      p.src = DEMO_VIDEO_URI;
      // Some paused seeks do not emit a timely timeupdate on Vega. Read the
      // native clock while foregrounded and release the timer on unmount.
      positionTimer = setInterval(() => {
        if (active && foreground.current) {
          try {update();} catch {}
        }
      }, 500);
      // User explicitly starts playback. No autoplay.
    }, release.release);
    void lease.ready.catch(()=>{if(active)setStatus('error');});
    const updateLifecycle = (state: unknown) => {
      if(!active)return;
      foreground.current = state === 'active';
      if(state === 'background' || state === 'inactive'){
        // Vega may suspend JS immediately after this callback. Release a fully
        // initialized player synchronously, before React navigation or awaits.
        active=false;alive.current=false;replayIntent.current=false;
        activePlayer.current=null;
        if(positionTimer!==undefined)clearInterval(positionTimer);
        if(initialized)release.releaseNow();
        else report('BACKGROUND_BEFORE_INITIALIZED');
        void lease.close().then(ok=>{if(!ok)report('CLEANUP_FAILED');});
        onBack();
        return;
      }
      setIsForeground(foreground.current);
      if(!foreground.current){
        replayIntent.current=false;
        try{activePlayer.current?.pause();}catch{}
      }
    };
    const sub = manager.addEventListener('change',updateLifecycle);
    updateLifecycle(manager.getCurrentState());
    const watchdog = setTimeout(()=>{if(active)setStatus(s=>s==='loading'?'error':s);},20000);
    return ()=>{
      active = false;alive.current=false;foreground.current=false;replayIntent.current=false;activePlayer.current=null;
      // Native pause and release are owned by the shared release guard.
      sub.remove();clearTimeout(watchdog);
      if (positionTimer !== undefined) clearInterval(positionTimer);
      void lease.close().then(released=>{if(!released)report('CLEANUP_FAILED');});
    };
  },[]);
  const toggle = async()=>{
    const p=activePlayer.current;
    if(!p||status!=='ready'||!foreground.current||pendingPlay.current)return;
    try{
      if(endedRef.current||p.ended){onReplay();return;}
      if(p.paused)await startPlayback(p);
      else p.pause();
    }catch{if(alive.current&&activePlayer.current===p)setStatus('error');}
  };
  const seek=(delta:number)=>{
    const p=activePlayer.current;
    if(!p||status!=='ready'||!foreground.current||pendingPlay.current||endedRef.current)return;
    const target=seekTarget(p.currentTime,p.duration,delta);
    if(target!==null){try{p.currentTime=target;}catch{setStatus('error');}}
  };
  const fraction=Number.isFinite(duration)&&duration>0&&Number.isFinite(position)?Math.max(0,Math.min(1,position/duration)):0;
  return <View style={styles.root}>
    <View style={styles.surface}>{player&&<KeplerVideoView style={styles.video} videoPlayer={player}/>}</View>
    {status==='loading'&&<Text style={styles.text}>{copy.videoLoading}</Text>}
    {status==='error'&&<Text accessibilityRole="alert" style={styles.text}>{copy.videoError}</Text>}
    <View style={styles.track}><View style={[styles.fill,{width:`${Math.round(fraction*100)}%` as `${number}%`}]}/></View>
    <Text testID={`video-position-${Number.isFinite(position)?Math.max(0,Math.floor(position)):0}`} style={styles.text}>{formatTime(position)} / {formatTime(duration)}</Text>
    <Text testID={`video-state-${status==='ready'?(starting?'starting':ended?'ended':paused?'paused':'playing'):status}`} style={styles.text}>
      {status==='ready'?(starting?copy.videoLoading:ended?copy.videoEnded:paused?copy.videoPaused:copy.videoPlaying):status==='loading'?copy.videoLoading:copy.videoError}
    </Text>
    <View style={styles.controls}>
      <Control testID="video-seek-back" label={copy.seekBack} onPress={()=>seek(-10)} disabled={!isForeground||starting||ended||status!=='ready'||!Number.isFinite(duration)}/>
      <Control testID="video-play-pause" label={ended?copy.replay:paused?copy.play:copy.pauseVideo} first={status==='ready'&&isForeground&&!starting} onPress={()=>{void toggle();}} disabled={!player||!isForeground||starting||status!=='ready'}/>
      <Control testID="video-seek-ahead" label={copy.seekAhead} onPress={()=>seek(10)} disabled={!isForeground||starting||ended||status!=='ready'||!Number.isFinite(duration)}/>
      <Control testID="video-back" label={copy.back} first={status!=='ready'||!isForeground} onPress={onBack}/>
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
