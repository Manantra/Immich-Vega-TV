// SPDX-License-Identifier: GPL-3.0-only
// Only modifies a freshly generated local project, never the tracked app.
const fs = require('node:fs');
const variant = process.argv[2];
if (!['photo-memory','photo-storage','media-memory'].includes(variant)) throw Error('Invalid diagnostic variant');
if (!fs.existsSync('App.original.txt') || !fs.existsSync('manifest.toml')) throw Error('Run only in generated project');
const entry = 'immich-app/ImmichApp.tsx';
let source = fs.readFileSync(entry,'utf8');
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
