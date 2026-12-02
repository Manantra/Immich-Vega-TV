// SPDX-License-Identifier: GPL-3.0-only
// Only modifies a freshly generated local project, never the tracked app.
const fs = require('node:fs');
const variant = process.argv[2];
if (!['photo-memory','photo-storage','media-memory','entry-probe','core-probe'].includes(variant)) throw Error('Invalid diagnostic variant');
if (!fs.existsSync('App.original.txt') || !fs.existsSync('manifest.toml')) throw Error('Run only in generated project');
const entry = 'immich-app/ImmichApp.tsx';
let source = fs.readFileSync(entry,'utf8');
if (variant.endsWith('-probe')) {
  const imports = variant === 'core-probe' ? `import {ImmichClient} from './immich/client';
import {demoFetch} from './immich/demo';
import {pageRange} from './ui/gallery';
import {strings} from './ui/strings';
import {DEFAULT_PREFERENCES} from './ui/preferences';
` : '';
  const check = variant === 'core-probe' ? `
    console.log('IMMICH_PROBE: core imports evaluated');
    const range = pageRange(0, 3);
    const client = new ImmichClient('https://demo.invalid','demo-only',demoFetch);
    client.version().then(version => {
      console.log('IMMICH_PROBE: offline API result', version);
      setMessage(strings[DEFAULT_PREFERENCES.language].welcome + ' / ' + version + ' / ' + range.end);
    }).catch(error => {
      console.error('IMMICH_PROBE: offline API rejected', String(error));
      setMessage('Offline API rejected');
    });
` : "    console.log('IMMICH_PROBE: entry mounted');";
  fs.writeFileSync(entry,`import React, {useEffect,useState} from 'react';
import {Text,View} from 'react-native';
${imports}
console.log('IMMICH_PROBE: module evaluated');
export default function DiagnosticProbe() {
  const [message,setMessage] = useState('DIAGNOSTIC ${variant}');
  useEffect(() => {
    try {
${check}
    } catch (error) {
      console.error('IMMICH_PROBE: synchronous error', String(error));
      setMessage('Probe error');
    }
  }, []);
  return <View style={{flex:1,backgroundColor:'#101827',padding:48}}><Text style={{color:'#fff',fontSize:32}}>{message}</Text></View>;
}
`);
  console.log('Diagnostic variant:',variant);
  process.exit(0);
}
if (variant.endsWith('-memory')) {
  const original = "import AsyncStorage from '@react-native-async-storage/async-storage';";
  if (!source.includes(original)) throw Error('Storage import changed; inspect diagnostic setup');
  source = source.replace(original, "import AsyncStorage from './ui/DiagnosticMemoryStorage';");
  fs.writeFileSync('immich-app/ui/DiagnosticMemoryStorage.ts', `// Diagnostic-only volatile settings; no native storage.
const values = new Map<string,string>();
export default {
  async getItem(key:string) {return values.get(key) ?? null;},
  async setItem(key:string,value:string) {values.set(key,value);},
  async removeItem(key:string) {values.delete(key);},
};
`);
}
if (variant.startsWith('photo-')) {
  fs.writeFileSync('immich-app/ui/VideoScreen.tsx', `import React from 'react';
import {Pressable,Text,View} from 'react-native';
import type {strings} from './strings';
export default function DiagnosticVideoDisabled({copy,onBack}:{copy:typeof strings.en;onBack:()=>void}) {
  return <View><Text style={{color:'#fff'}}>Diagnostic build: native video disabled</Text><Pressable onPress={onBack}><Text style={{color:'#fff'}}>{copy.back}</Text></Pressable></View>;
}
`);
}
if (!source.includes('>Immich Vega TV</Text>')) throw Error('App title changed; inspect diagnostic setup');
source = source.replace('>Immich Vega TV</Text>', '>Immich Vega TV — DIAGNOSTIC '+variant+'</Text>');
fs.writeFileSync(entry,source);
console.log('Diagnostic variant:',variant);
