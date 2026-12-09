// SPDX-License-Identifier: GPL-3.0-only
// Local form admission only. The native session remains the independent
// authority on origins, TLS, allowed endpoints and request limits.
import {normalizeServer, readUrl} from '../immich/client.ts';

export type ServerCheck = {kind: 'ready'; api: string} |
  {kind: 'empty' | 'https' | 'format' | 'path'};

export const SERVER_INPUT_LIMIT = 3072;
export const KEY_INPUT_LIMIT = 512;
// Reviewed union of permissions for the seven current read operations in
// the pinned OpenAPI contracts; actual account enforcement is still untested.
export const SETUP_READ_PERMISSIONS = ['album.read','asset.read','asset.view','person.read'] as const;
export const setupExamples = {
  secure: 'https://photos.example.test/immich',
  insecure: 'http://photos.example.test',
  extra: 'https://photos.example.test/?example=1',
} as const;
export type SetupExample = keyof typeof setupExamples;

export function checkServer(input: string): ServerCheck {
  const value = input.trim();
  if (!value) return {kind: 'empty'};
  if (value.length > SERVER_INPUT_LIMIT || /[^\x21-\x7e]/.test(value) || /[\\?#@%]/.test(value))
    return {kind: 'format'};
  if (/^http:\/\//i.test(value)) return {kind: 'https'};
  // Require an explicit scheme and authority, not WHATWG URL repair.
  if (!/^https:\/\//i.test(value)) return {kind: 'format'};
  const parts = /^https:\/\/([^/]+)(\/.*)?$/i.exec(value);
  if (!parts || !/^(?:[A-Za-z0-9.-]+|\[[0-9a-fA-F:]+\])(?::[0-9]{1,5})?$/.test(parts[1]))
    return {kind: 'format'};
  const path = (parts[2] ?? '').replace(/\/+$/, '');
  if (!/^(?:\/[A-Za-z0-9_-][A-Za-z0-9._~-]*)*$/.test(path))
    return {kind: 'path'};
  try {
    const api = normalizeServer(value);
    const parsed = readUrl(api);
    // Keep these display checks aligned with native Session.cpp.
    if (parsed.origin.length > 2048 || !/^https:\/\/(?:[A-Za-z0-9.-]+|\[[0-9a-fA-F:]+\])(?::[0-9]{1,5})?$/.test(parsed.origin))
      return {kind: 'format'};
    if (parsed.pathname.length > 1024 || !/^(?:\/[A-Za-z0-9_-][A-Za-z0-9._~-]*)*\/api$/.test(parsed.pathname))
      return {kind: 'path'};
    return {kind: 'ready', api};
  } catch {
    return {kind: 'format'};
  }
}

export function validSetupKey(input: string): boolean {
  const key = input.trim();
  return key.length > 0 && key.length <= KEY_INPUT_LIMIT && !/[^\x21-\x7e]/.test(key);
}

export function mayConnect(liveEnabled: boolean, foreground: boolean, busy: boolean,
  server: string, key: string): boolean {
  // Always fail closed when disabled, even with valid example inputs.
  return liveEnabled && foreground && !busy && checkServer(server).kind === 'ready' && validSetupKey(key);
}

// A callback from a discarded input field must not restore a cleared draft.
// This is logical lifetime control, not a guarantee of JS/keyboard memory erasure.
export function mayEditSetup(liveEnabled:boolean,foreground:boolean,busy:boolean,
  capturedEpoch:number,currentEpoch:number):boolean {
  return liveEnabled && foreground && !busy && capturedEpoch===currentEpoch;
}
