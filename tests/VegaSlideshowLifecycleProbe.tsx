// SPDX-License-Identifier: GPL-3.0-only
// Disposable diagnostic: no images, credentials, network or persistent state.
import React, {useEffect, useRef, useState} from 'react';
import {AppState, Pressable, Text, View} from 'react-native';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';

export default function App() {
  const manager = useKeplerAppStateManager();
  const started = useRef(false);
  const [lines, setLines] = useState<string[]>([]);
  const report = (message: string) => {
    console.info('IMMICH_SLIDE_LIFECYCLE', message);
    setLines(old => [...old.slice(-9), message]);
  };
  useEffect(() => {
    const kepler = manager.addEventListener('change', state => report('KEPLER ' + String(state)));
    const legacy = AppState.addEventListener('change', state => report('LEGACY ' + String(state)));
    report('INITIAL ' + manager.getCurrentState() + ' legacy=' + AppState.currentState);
    return () => {kepler.remove(); legacy.remove();};
  }, []);
  const start = () => {
    if (started.current) return;
    started.current = true;
    report('START ' + manager.getCurrentState());
    for (const delay of [1000, 5000, 10000, 15000]) {
      setTimeout(() => report('TIMER ' + delay + ' ' + manager.getCurrentState()), delay);
    }
  };
  return <View style={{flex:1,padding:40,backgroundColor:'#0d1320'}}>
    <Pressable hasTVPreferredFocus onPress={start}><Text style={{color:'#fff',fontSize:28}}>Start lifecycle timer diagnostic</Text></Pressable>
    {lines.map((line,i) => <Text key={i} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
