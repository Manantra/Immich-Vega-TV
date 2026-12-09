// SPDX-License-Identifier: GPL-3.0-only
// Consumer of the unmodified official SDK basic-turbo-module template.
// Diagnostic only: this is not the production network implementation.
import React from 'react';
import {Text,View} from 'react-native';
import {ImmichTransportProbe} from '@amazon-devices/immichtransportprobe';

export default function App() {
  const version = ImmichTransportProbe.getMajorVersion();
  return <View style={{flex:1,padding:48,backgroundColor:'#0d1320'}}>
    <Text style={{color:'#fff',fontSize:32}}>Official TurboModule test</Text>
    <Text style={{color:'#fff',fontSize:24}}>{version===1?'NATIVE MODULE PASS':'NATIVE MODULE FAIL'} — version {version}</Text>
  </View>;
}
