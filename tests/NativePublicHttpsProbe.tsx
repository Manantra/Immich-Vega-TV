// SPDX-License-Identifier: GPL-3.0-only
// Disposable public HTTPS diagnostic: fixed endpoint, no credentials.
import React, {useState, useRef} from 'react';
import {Pressable, Text, View} from 'react-native';

export default function App() {
  const running = useRef(false);
  const sequence = useRef(0);
  const [lines, setLines] = useState(['READY']);
  const [busy, setBusy] = useState(false);
  const run = async () => {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    setLines([]);
    const report = (line: string) => {
      console.info('PUBLIC_CA_PROBE', line);
      setLines(previous => [...previous, line]);
    };
    try {
      const probe = (require('@amazon-devices/immichtransportprobe') as typeof import('@amazon-devices/immichtransportprobe')).ImmichTransportProbe;
      const trusted = await probe.runProbe('public-' + (++sequence.current), 'public-trusted');
      report('trusted ' + trusted);
      if (!/^none 200 [1-9][0-9]*$/.test(trusted)) throw new Error('positive control failed');
      const untrusted = await probe.runProbe('public-' + (++sequence.current), 'public-untrusted');
      report('untrusted ' + untrusted);
      if (untrusted !== 'tls 0 0') throw new Error('negative control failed');
      report('PUBLIC CA ALL PASS 2');
    } catch (error) {
      report('FAIL ' + String(error));
    } finally {
      running.current = false;
      setBusy(false);
    }
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:24}}>
    <Text style={{color:'#fff',fontSize:32}}>Public HTTPS certificate diagnostic</Text>
    <Pressable hasTVPreferredFocus disabled={busy} onPress={run}
      style={{alignSelf:'flex-start',padding:24,backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>{busy?'Testing…':'Test public HTTPS'}</Text>
    </Pressable>
    {lines.map((line,index)=><Text key={index} style={{color:'#fff',fontSize:24}}>{line}</Text>)}
  </View>;
}
