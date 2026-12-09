// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createPreferenceStore, decodePreferences, DEFAULT_PREFERENCES, PREFERENCES_KEY, mayResetPreferences} from '../src/ui/preferences.ts';
test('invalid or missing settings recover to defaults', () => {
  for (const raw of [null, 'bad', 'null', '[]', '{"language":"fr","seconds":999}'])
    assert.deepEqual(decodePreferences(raw), DEFAULT_PREFERENCES);
  assert.deepEqual(decodePreferences('{"language":"de","seconds":10}'), {...DEFAULT_PREFERENCES,language:'de',seconds:10,viewerQuality:'preview'});
  assert.deepEqual(decodePreferences('{"viewerQuality":"thumbnail"}'), {...DEFAULT_PREFERENCES,viewerQuality:'thumbnail'});
  for(const viewerQuality of ['original','fullsize',720,null,{},'']) {
    assert.deepEqual(decodePreferences(JSON.stringify({viewerQuality})),DEFAULT_PREFERENCES);
  }
});
test('persists only allowlisted settings and resets only its own key', async () => {
  const values = new Map<string,string>([['other','untouched']]);
  const store = createPreferenceStore({
    getItem: async k => values.get(k) ?? null,
    setItem: async (k,v) => {values.set(k,v);},
    removeItem: async k => {values.delete(k);},
  });
  const input = {...DEFAULT_PREFERENCES,shuffle:true,repeat:false,startFullscreen:true,showFullscreenHint:false,language:'de' as const, seconds:15 as const, viewerQuality:'thumbnail' as const, key:'dummy-secret', server:'private'};
  await store.save(input);
  assert.deepEqual(JSON.parse(values.get(PREFERENCES_KEY)!), {...DEFAULT_PREFERENCES,language:'de',seconds:15,viewerQuality:'thumbnail',shuffle:true,repeat:false,startFullscreen:true,showFullscreenHint:false});
  assert.deepEqual(await store.load(), {...DEFAULT_PREFERENCES,language:'de',seconds:15,viewerQuality:'thumbnail',shuffle:true,repeat:false,startFullscreen:true,showFullscreenHint:false});
  await store.reset();
  assert.equal(values.get('other'),'untouched');
  assert.deepEqual(await store.load(), DEFAULT_PREFERENCES);
});
test('writes and reset are serialized; a rejected write does not block later ones', async () => {
  let value: string|null = null;
  let fail = true;
  const store = createPreferenceStore({
    getItem: async () => value,
    setItem: async (_k,v) => {if(fail){fail=false;throw Error('storage');} value=v;},
    removeItem: async () => {value=null;},
  });
  const first = store.save({...DEFAULT_PREFERENCES,language:'de',seconds:10,viewerQuality:'preview'});
  const second = store.save({...DEFAULT_PREFERENCES,language:'de',seconds:15,viewerQuality:'thumbnail'});
  const third = store.reset();
  await assert.rejects(first);
  await second; await third;
  assert.deepEqual(await store.load(), DEFAULT_PREFERENCES);
});

test('old settings migrate with unchanged playback defaults; only strict booleans are accepted',()=>{
  assert.deepEqual(decodePreferences('{"language":"de","seconds":15,"viewerQuality":"thumbnail"}'),
    {...DEFAULT_PREFERENCES,language:'de',seconds:15,viewerQuality:'thumbnail'});
  for(const invalid of ['true','false',0,1,null,{},[]]){
    assert.deepEqual(decodePreferences(JSON.stringify({shuffle:invalid,repeat:invalid,startFullscreen:invalid,showFullscreenHint:invalid})),DEFAULT_PREFERENCES);
  }
  assert.deepEqual(decodePreferences('{"shuffle":true,"repeat":false,"startFullscreen":true,"showFullscreenHint":false}'),
    {...DEFAULT_PREFERENCES,shuffle:true,repeat:false,startFullscreen:true,showFullscreenHint:false});
});

test('reset admission requires an explicit pending confirmation, ready preferences and foreground',()=>{
  for(const pending of [false,true])for(const foreground of [false,true])for(const ready of [false,true])
    assert.equal(mayResetPreferences(pending,foreground,ready),pending&&foreground&&ready);
});

test('untrusted extra account fields and serialization hooks never reach preference storage',async()=>{
  const writes:{key:string;value:string}[]=[];
  const store=createPreferenceStore({
    getItem:async()=>JSON.stringify({...DEFAULT_PREFERENCES,apiKey:'synthetic-key',server:'https://example.test',account:{token:'synthetic-token'}}),
    setItem:async(key,value)=>{writes.push({key,value});},removeItem:async()=>{},
  });
  const loaded=await store.load();assert.deepEqual(loaded,DEFAULT_PREFERENCES);
  const input={...loaded,language:'de' as const,
    get apiKey():string{throw Error('must not inspect credential');},
    get account():never{throw Error('must not inspect account');},
    toJSON(){throw Error('must not serialize entire input');},
    server:'https://example.test',imageUri:'file:///tmp/synthetic',token:'synthetic-token'};
  await store.save(input);
  assert.deepEqual(writes,[{key:PREFERENCES_KEY,value:JSON.stringify({...DEFAULT_PREFERENCES,language:'de'})}]);
});
