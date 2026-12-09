// SPDX-License-Identifier: GPL-3.0-only
// Isolated SDK-generated TurboModule consumer. No network or credentials.
import React, {useRef, useState} from 'react';
import {Pressable, Text, View} from 'react-native';

type Probe = typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
type Stage = 'ready' | 'loaded' | 'bridge' | 'versions' | 'failed';

export default function App() {
  const probe = useRef<Probe | null>(null);
  const [stage, setStage] = useState<Stage>('ready');
  const [detail, setDetail] = useState('UI READY — module not requested');
  const [focused, setFocused] = useState(false);
  const next = () => {
    try {
      console.info('TRANSPORT_PROBE begin', stage);
      if (stage === 'ready') {
        // Metro resolves this dependency at build time; evaluation is deferred.
        const loaded = require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe: Probe};
        probe.current = loaded.ImmichTransportProbe;
        if (!probe.current) throw new Error('module missing');
        setStage('loaded');
        setDetail('MODULE LOADED');
      } else if (stage === 'loaded' && probe.current) {
        const version = probe.current.getMajorVersion();
        if (version !== 1) throw new Error('unexpected bridge version');
        setStage('bridge');
        setDetail('BRIDGE PASS — version 1');
      } else if (stage === 'bridge' && probe.current) {
        const version = probe.current.getString('version');
        if (!version.includes('libcurl/8.23.0') || !version.includes('OpenSSL/3.5.10')) {
          throw new Error('unexpected library versions');
        }
        setStage('versions');
        setDetail('LIBRARIES PASS — ' + version);
      }
      console.info('TRANSPORT_PROBE returned', stage);
    } catch (error) {
      console.info('TRANSPORT_PROBE failed', stage);
      setStage('failed');
      setDetail('FAIL at ' + stage + ' — ' + String(error));
    }
  };
  const labels = {ready: '1. Load module', loaded: '2. Test bridge', bridge: '3. Check library versions', versions: 'Finished', failed: 'Failed'};
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:24}}>
    <Text style={{color:'#fff',fontSize:32}}>Native HTTP/TLS library diagnostic</Text>
    <Text testID="transport-stage" style={{color:'#fff',fontSize:24}}>{detail}</Text>
    <Pressable testID="transport-next" hasTVPreferredFocus onFocus={()=>setFocused(true)}
      onBlur={()=>setFocused(false)} onPress={next} disabled={stage==='versions'||stage==='failed'}
      style={{alignSelf:'flex-start',padding:24,borderWidth:3,borderColor:focused?'#fff':'#52708a',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>{labels[stage]}</Text>
    </Pressable>
    <Text style={{color:'#b5c3d6',fontSize:18}}>Version checks only. No network request.</Text>
  </View>;
}
