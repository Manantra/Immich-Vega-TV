// SPDX-License-Identifier: GPL-3.0-only
import type {Language} from './strings';
import type {SlideSeconds} from './gallery';
import type {ViewerQuality} from '../immich/client';

export type Preferences = {language: Language; seconds: SlideSeconds; viewerQuality: ViewerQuality};
export const DEFAULT_PREFERENCES: Preferences = {language: 'en', seconds: 5, viewerQuality:'preview'};
export const PREFERENCES_KEY = '@immich-vega-tv/preferences-v1';
export type PreferenceStorage = {
  getItem(key: string): Promise<string | null>;
  setItem(key: string, value: string): Promise<void>;
  removeItem(key: string): Promise<void>;
};
export function decodePreferences(raw: string | null): Preferences {
  try {
    const v = JSON.parse(raw ?? 'null');
    return {language: v?.language === 'de' ? 'de' : 'en',
      seconds: v?.seconds === 10 || v?.seconds === 15 ? v.seconds : 5,
      viewerQuality: v?.viewerQuality === 'thumbnail' ? 'thumbnail' : 'preview'};
  } catch {return {...DEFAULT_PREFERENCES};}
}
export function createPreferenceStore(storage: PreferenceStorage) {
  let tail: Promise<void> = Promise.resolve();
  function enqueue(job: () => Promise<void>): Promise<void> {
    const result = tail.then(job);
    tail = result.catch(() => {});
    return result;
  }
  return {
    async load(): Promise<Preferences> {
      await tail;
      return decodePreferences(await storage.getItem(PREFERENCES_KEY));
    },
    save(value: Preferences) {
      // Explicit allowlist: no credentials, server URL or image data.
      const serialized = JSON.stringify(decodePreferences(JSON.stringify({
        language: value.language, seconds: value.seconds, viewerQuality:value.viewerQuality,
      })));
      return enqueue(() => storage.setItem(PREFERENCES_KEY, serialized));
    },
    reset() {return enqueue(() => storage.removeItem(PREFERENCES_KEY));},
  };
}
