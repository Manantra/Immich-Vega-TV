// SPDX-License-Identifier: GPL-3.0-only
// Disposable Vega VVD diagnostic. Never use real accounts.
import React, {useEffect, useRef, useState} from 'react';
import {Pressable, Text, View} from 'react-native';

type Probe = typeof import('@amazon-devices/immichtransportprobe').ImmichTransportProbe;
export default function App() {
  const [lines, setLines] = useState<string[]>(['READY']);
  const [busy, setBusy] = useState(false);
  const [ticks, setTicks] = useState(0);
  const [focused, setFocused] = useState(false);
  const sequence = useRef(0);
  const running = useRef(false);
  const active = useRef<{probe: Probe; id: string} | null>(null);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    const timer = setInterval(() => setTicks(n => n + 1), 250);
    return () => {
      mounted.current = false;
      clearInterval(timer);
      if (active.current) active.current.probe.cancelProbe(active.current.id);
    };
  }, []);
  const run = async () => {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    setLines([]);
    const report = (line: string) => {
      console.info('ASYNC_TRANSPORT_PROBE', line);
      if (mounted.current) setLines(previous => [...previous, line]);
    };
    try {
      const probe = (require('@amazon-devices/immichtransportprobe') as {ImmichTransportProbe: Probe}).ImmichTransportProbe;
      const next = () => 'probe-' + String(++sequence.current);
      const check = async (scenario: string, expected: string) => {
        const id = next();
        active.current = {probe, id};
        const result = await probe.runProbe(id, scenario);
        active.current = null;
        if (result !== expected) throw new Error(scenario + ': ' + result);
        report('PASS ' + scenario);
      };
      await check('direct', 'none 200 2');
      await check('redirect', 'redirect 302 0');
      await check('untrusted', 'tls 0 0');
      await check('large', 'limit 0 0');
      const id = next();
      active.current = {probe, id};
      const pending = probe.runProbe(id, 'slow');
      // Observe the JS timer while the native request is waiting for the server.
      const checks = new Promise<void>((resolve, reject) => {
        setTimeout(() => {
          try {
            if (probe.cancelProbe('other-id')) throw new Error('wrong id accepted');
            const another = probe.runProbe(next(), 'direct');
            if (!probe.cancelProbe(id)) throw new Error('active cancel failed');
            another.then(result => {
              if (result !== 'busy 0 0') reject(new Error('concurrent result ' + result));
              else { report('PASS busy and ID isolation'); resolve(); }
            }, reject);
          } catch (error) { reject(error); }
        }, 400);
      });
      const [cancelled] = await Promise.all([pending, checks]);
      active.current = null;
      if (cancelled !== 'cancelled 0 0') throw new Error('cancel: ' + cancelled);
      report('PASS JS timer and cancellation');
      await check('direct', 'none 200 2');
      report('ALL PASS');
    } catch (error) {
      if (active.current) active.current.probe.cancelProbe(active.current.id);
      active.current = null;
      report('FAIL ' + String(error));
    } finally {
      running.current = false;
      if (mounted.current) setBusy(false);
    }
  };
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320',gap:12}}>
    <Text style={{color:'#fff',fontSize:32}}>Async HTTPS diagnostic</Text>
    <Text style={{color:'#b5c3d6',fontSize:24}}>JS heartbeat: {ticks}</Text>
    <Pressable testID="async-probe-run" hasTVPreferredFocus onPress={run}
      onFocus={()=>setFocused(true)} onBlur={()=>setFocused(false)} disabled={busy}
      style={{alignSelf:'flex-start',padding:20,borderWidth:3,borderColor:focused?'#fff':'#52708a',backgroundColor:'#204263'}}>
      <Text style={{color:'#fff',fontSize:24}}>{busy?'Running…':'Run synthetic HTTPS tests'}</Text>
    </Pressable>
    {lines.map((line,index)=><Text key={index} style={{color:'#fff',fontSize:22}}>{line}</Text>)}
  </View>;
}
