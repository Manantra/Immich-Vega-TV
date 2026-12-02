// SPDX-License-Identifier: GPL-3.0-only
import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createPreferenceStore, decodePreferences, DEFAULT_PREFERENCES, PREFERENCES_KEY} from '../src/ui/preferences.ts';
test('invalid or missing settings recover to defaults', () => {
  for (const raw of [null, 'bad', 'null', '[]', '{"language":"fr","seconds":999}'])
    assert.deepEqual(decodePreferences(raw), DEFAULT_PREFERENCES);
  assert.deepEqual(decodePreferences('{"language":"de","seconds":10}'), {language:'de',seconds:10});
});
test('persists only allowlisted settings and resets only its own key', async () => {
  const values = new Map<string,string>([['other','untouched']]);
  const store = createPreferenceStore({
    getItem: async k => values.get(k) ?? null,
    setItem: async (k,v) => {values.set(k,v);},
    removeItem: async k => {values.delete(k);},
  });
  const input = {language:'de' as const, seconds:15 as const, key:'dummy-secret', server:'private'};
  await store.save(input);
  assert.deepEqual(JSON.parse(values.get(PREFERENCES_KEY)!), {language:'de',seconds:15});
  assert.deepEqual(await store.load(), {language:'de',seconds:15});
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
  const first = store.save({language:'de',seconds:10});
  const second = store.save({language:'de',seconds:15});
  const third = store.reset();
  await assert.rejects(first);
  await second; await third;
  assert.deepEqual(await store.load(), DEFAULT_PREFERENCES);
});
