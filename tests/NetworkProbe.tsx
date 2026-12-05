// SPDX-License-Identifier: GPL-3.0-only
// Diagnostic-only entry component. Never import into the production application.
// Fixed loopback origins and a public synthetic credential; no user input.
import React, {useEffect, useState} from 'react';
import {ScrollView, Text, View} from 'react-native';

const ORIGIN = 'http://127.0.0.1:18781';
const KEY = 'immich-vega-synthetic-network-test';
const CODES = [301,302,303,307,308];

type ProbeOptions = RequestInit & {redirect: 'error'; credentials: 'omit' | 'include'};

async function request(path: string, method: 'GET' | 'POST' = 'GET',
    credentials: 'omit' | 'include' = 'omit') {
  const controller = new AbortController();
  const options: ProbeOptions = {
    method, redirect: 'error', credentials, signal: controller.signal,
    headers: {'x-api-key': KEY, ...(method === 'POST' ? {'Content-Type':'application/json'} : {})},
    ...(method === 'POST' ? {body:'{"synthetic":true}'} : {}),
  };
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    return await Promise.race([
      fetch(ORIGIN + path, options),
      new Promise<never>((_, reject) => {
        timer = setTimeout(() => {controller.abort();reject(new Error('probe timeout'));}, 5000);
      }),
    ]);
  } finally {if(timer !== undefined)clearTimeout(timer);}
}

export default function NetworkProbe() {
  const [lines,setLines] = useState<string[]>(['Starting loopback-only diagnostic...']);
  useEffect(()=>{
    let active = true;
    const say = (line: string) => {
      console.log('IMMICH_NET_PROBE: '+line);
      if(active)setLines(previous=>[...previous,line]);
    };
    void (async()=>{
      try {
        const direct = await request('/direct');
        const body = await direct.json();
        if (!direct.ok || body.key !== true) {say('DIRECT FAILED');return;}
        say('DIRECT PASS');
        let returned = 0, rejected = 0;
        for(const scope of ['same','cross']){
          for(const code of CODES){
            for(const method of ['GET','POST'] as const){
              if(!active)return;
              const name = scope+'-'+code+'-'+method;
              try {
                const r = await request('/redirect/'+name,method);
                // Even a rejection is insufficient proof: inspect destination logs.
                say(name+' returned '+r.status);
                returned++;
              } catch {say(name+' rejected');rejected++;}
            }
          }
        }
        await request('/cookie/clear','GET','include');
        await request('/cookie/set');
        const omitted = await (await request('/cookie/check')).json();
        say('COOKIE omit->omit '+(omitted.probe_cookie===true?'PRESENT':'ABSENT'));
        await request('/cookie/clear','GET','include');
        await request('/cookie/set','GET','include');
        const included = await (await request('/cookie/check','GET','include')).json();
        say('COOKIE include control '+(included.probe_cookie===true?'PRESENT':'ABSENT'));
        const isolated = await (await request('/cookie/check')).json();
        say('COOKIE include->omit '+(isolated.probe_cookie===true?'PRESENT':'ABSENT'));
        await request('/cookie/clear','GET','include');
        say('DONE returned='+returned+' rejected='+rejected+'; inspect host logs');
      } catch {say('PROBE FAILED; inspect host reachability');}
    })();
    return ()=>{active=false;};
  },[]);
  return <View style={{flex:1,padding:28,backgroundColor:'#0d1320'}}>
    <Text style={{fontSize:28,color:'#fff',fontWeight:'bold'}}>Immich network diagnostic (HTTP loopback only)</Text>
    <ScrollView style={{flex:1}} contentContainerStyle={{paddingTop:12}}><Text style={{color:'#dbeafe',fontSize:16,lineHeight:21}}>{lines.join('\n')}</Text></ScrollView>
    <Text style={{color:'#fff',fontSize:20}}>{lines[lines.length-1]}</Text>
  </View>;
}
