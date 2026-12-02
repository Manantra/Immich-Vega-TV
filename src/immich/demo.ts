// SPDX-License-Identifier: GPL-3.0-only
// In-process synthetic fixture. No fetch(), network connection or personal data.
import type {ImmichTransport} from './client';
const albumId = '12345678-1234-4234-8234-123456789001';
const photoIds = [
  '12345678-1234-4234-8234-123456789002',
  '12345678-1234-4234-8234-123456789003',
  '12345678-1234-4234-8234-123456789004',
];
export const DEMO_VIDEO_ID = '12345678-1234-4234-8234-123456789021';
const personIds = ['12345678-1234-4234-8234-123456789011','12345678-1234-4234-8234-123456789012'];
const names = ['Sunset (synthetic).png', 'Mountains (synthetic).png', 'Ocean (synthetic).png'];
function u32(n: number) {
  return [(n >>> 24) & 255, (n >>> 16) & 255, (n >>> 8) & 255, n & 255];
}
function chunk(type: string, data: number[]) {
  const bytes = [...type].map(c => c.charCodeAt(0)).concat(data);
  let crc = -1;
  for (const byte of bytes) {
    crc ^= byte;
    for (let b = 0; b < 8; b++) crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0);
  }
  return [...u32(data.length), ...bytes, ...u32(~crc)];
}
export function syntheticPng(index: number): Uint8Array {
  // Tiny original landscape test fixture; PNG with a single uncompressed DEFLATE block.
  const w = 96, h = 54;
  const raw: number[] = [];
  const skies = [[250, 140, 80], [115, 165, 205], [60, 170, 190]];
  const sky = skies[index % skies.length];
  for (let y = 0; y < h; y++) {
    raw.push(0);
    for (let x = 0; x < w; x++) {
      const ridge = 32 + Math.sin(x / 8 + index) * 5 + Math.cos(x / 17) * 5;
      const isGround = y > ridge;
      const sun = (x - 65) ** 2 + (y - 15) ** 2 < 64;
      raw.push(...(isGround ? [25 + y, 65 + y, 85 + index * 30] :
        sun ? [255, 235, 155] : sky.map(c => Math.max(0, c - y))));
    }
  }
  let a = 1, b = 0;
  for (const byte of raw) { a = (a + byte) % 65521; b = (b + a) % 65521; }
  const len = raw.length;
  const zlib = [0x78, 0x01, 0x01, len & 255, len >>> 8, (~len) & 255, ((~len) >>> 8) & 255, ...raw, ...u32((b << 16) | a)];
  return new Uint8Array([137,80,78,71,13,10,26,10,
    ...chunk('IHDR', [...u32(w), ...u32(h), 8, 2, 0, 0, 0]),
    ...chunk('IDAT', zlib), ...chunk('IEND', [])]);
}
export const demoFetch: ImmichTransport = async (input, init) => {
  // Match only the fixed synthetic origin, never parse or request a real host.
  const match = /^https:\/\/demo\.invalid(\/[^?#]*)(?:\?[^#]*)?$/.exec(input);
  if (!match || init?.redirect !== 'error' || init?.credentials !== 'omit' || new Headers(init?.headers).get('x-api-key') !== 'demo-only')
    return new Response(null, {status: 403});
  const json = (data: unknown) => new Response(JSON.stringify(data), {headers: {'Content-Type': 'application/json'}});
  if (match[1] === '/api/server/version') return json({major: 3});
  if (match[1] === '/api/albums') return json([{id: albumId, albumName: 'Demo landscapes', assetCount: 3, albumThumbnailAssetId: photoIds[0]}]);
  if (match[1] === '/api/people') {
    const people = personIds.map((id,i)=>({id,name: i === 0 ? 'Demo A' : '',isHidden:false}));
    return json({people,hasNextPage:false});
  }
  for (let i=0;i<personIds.length;i++) {
    if (match[1] === '/api/people/'+personIds[i]+'/thumbnail')
      return new Response(syntheticPng(i), {headers:{'Content-Type':'image/png'}});
  }
  if (match[1] === '/api/search/metadata' && init?.method === 'POST') {
    const body = JSON.parse(String(init.body));
    if (body.albumIds && body.albumIds[0] !== albumId) return new Response(null, {status: 404});
    if (!body.albumIds && body.visibility !== 'timeline') return new Response(null, {status: 400});
    if (body.type === 'VIDEO') {
      return json({assets:{items:body.page === 1 ? [{id:DEMO_VIDEO_ID,type:'VIDEO',originalFileName:'Demo video.mp4',duration:'00:00:20.000'}] : [],nextPage:null}});
    }
    const items = photoIds.map((id, i) => ({id, type: 'IMAGE', originalFileName: names[i],
      fileCreatedAt: ['2026-11-28T15:00:00Z','2026-10-12T10:00:00Z','2026-07-04T12:00:00Z'][i],
      isFavorite: i !== 1}));
    const filtered = body.personIds ? items.filter((_p,i) => body.personIds[0] === personIds[0] ? i !== 1 : body.personIds[0] === personIds[1] && i === 1) :
      body.isFavorite === true ? items.filter(p => p.isFavorite) : items;
    // Intentionally split library results so the TV pagination path is testable.
    const size = body.albumIds ? 3 : 2;
    const page = body.page ?? 1;
    return json({assets: {items: filtered.slice((page-1)*size, page*size),
      nextPage: page*size < filtered.length ? String(page+1) : null}});
  }
  for (let i = 0; i < photoIds.length; i++) {
    if (match[1] === '/api/assets/' + photoIds[i] + '/thumbnail')
      return new Response(syntheticPng(i), {headers: {'Content-Type': 'image/png'}});
  }
  return new Response(null, {status: 404});
};
