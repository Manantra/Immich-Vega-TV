// SPDX-License-Identifier: GPL-3.0-only
// Platform-independent read-only Immich transport.
export type Album = { id: string; albumName: string; assetCount: number; coverId?: string };
export type Photo = { id: string; type: 'IMAGE'; originalFileName: string; takenAt?: string };
export type PhotoPage = { photos: Photo[]; nextPage: number | null };
export type VideoAsset = {id:string; type:'VIDEO'; originalFileName:string; duration?:string};
export type VideoPage = {videos:VideoAsset[]; nextPage:number|null};
export type Person = {id: string; name: string};
export type PersonPage = {people: Person[]; nextPage: number | null};
export type ViewerImage = {uri: string; quality: 'preview' | 'thumbnail'};
// Select only the server-generated sizes supported by our existing API policy.
export type ViewerQuality = 'preview' | 'thumbnail';
// Required security options describe our transport contract, not a guarantee
// that the platform's global fetch implements them. Never use global fetch implicitly.
export type SecureRequestInit = RequestInit & {redirect: 'error'; credentials: 'omit'};
export type ImmichTransport = (input: string, init: SecureRequestInit) => Promise<Response>;
// Explicit, separate capability for validated native image envelopes.
// Never masquerade an encoded image as a Fetch Response with an empty body.
export type EncodedImageResponse = {
  status:number; ok:boolean; redirected:boolean; mime:string; base64:string; byteLength:number;
};
export type ImmichEncodedImageTransport = (input:string, init:SecureRequestInit)=>Promise<EncodedImageResponse>;

export function readUrl(input: string) {
  // Vega documents these URL properties, but its SDK declarations omit them.
  // Validate actual values instead of asserting an unsupported type.
  const value: unknown = new URL(input);
  if (!value || typeof value !== 'object' ||
      !('protocol' in value) || typeof value.protocol !== 'string' ||
      !('hostname' in value) || typeof value.hostname !== 'string' ||
      !('username' in value) || typeof value.username !== 'string' ||
      !('password' in value) || typeof value.password !== 'string' ||
      !('search' in value) || typeof value.search !== 'string' ||
      !('hash' in value) || typeof value.hash !== 'string' ||
      !('pathname' in value) || typeof value.pathname !== 'string' ||
      !('origin' in value) || typeof value.origin !== 'string') {
    throw new ImmichError('config');
  }
  return {protocol: value.protocol, hostname: value.hostname, username: value.username,
    password: value.password, search: value.search, hash: value.hash,
    pathname: value.pathname, origin: value.origin};
}

export class ImmichError extends Error {
  constructor(public readonly kind: 'config' | 'auth' | 'permission' | 'network' | 'server' | 'response' | 'unsupported') {
    super(kind);
    this.name = 'ImmichError';
  }
}

export function normalizeServer(input: string): string {
  let url: ReturnType<typeof readUrl>;
  try { url = readUrl(input.trim()); } catch { throw new ImmichError('config'); }
  if (url.protocol !== 'https:' || !url.hostname || url.username || url.password ||
      url.search || url.hash) throw new ImmichError('config');
  const path = url.pathname.replace(/\/+$/, '').replace(/\/api$/, '');
  return url.origin + path + '/api';
}

function record(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new ImmichError('response');
  return value as Record<string, unknown>;
}
function id(value: unknown): string {
  if (typeof value !== 'string' || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value))
    throw new ImmichError('response');
  return value;
}
function text(value: unknown): string {
  if (typeof value !== 'string') throw new ImmichError('response');
  return value;
}
function album(value: unknown): Album {
  const a = record(value);
  if (typeof a.assetCount !== 'number' || !Number.isSafeInteger(a.assetCount) || a.assetCount < 0)
    throw new ImmichError('response');
  return {id: id(a.id), albumName: text(a.albumName), assetCount: a.assetCount,
    ...(a.albumThumbnailAssetId == null ? {} : {coverId: id(a.albumThumbnailAssetId)})};
}
function photos(value: unknown): Photo[] {
  if (!Array.isArray(value)) throw new ImmichError('response');
  return value.filter(v => record(v).type === 'IMAGE').map(v => {
    const a = record(v);
    return {id: id(a.id), type: 'IMAGE', originalFileName: text(a.originalFileName),
      ...(typeof a.fileCreatedAt === 'string' && Number.isFinite(Date.parse(a.fileCreatedAt)) ? {takenAt: a.fileCreatedAt} : {})};
  });
}
const BASE64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
function base64(bytes: Uint8Array): string {
  const parts: string[] = [];
  let chunk = '';
  for (let i = 0; i < bytes.length; i += 3) {
    const n = (bytes[i] << 16) | ((bytes[i + 1] ?? 0) << 8) | (bytes[i + 2] ?? 0);
    chunk += BASE64[n >>> 18] + BASE64[(n >>> 12) & 63] +
      (i + 1 < bytes.length ? BASE64[(n >>> 6) & 63] : '=') +
      (i + 2 < bytes.length ? BASE64[n & 63] : '=');
    if (chunk.length >= 8192) { parts.push(chunk); chunk = ''; }
  }
  parts.push(chunk);
  return parts.join('');
}

export class ImmichClient {
  readonly api: string;
  private readonly key: string;
  private readonly transport?: ImmichTransport;
  constructor(server: string, key: string, transport?: ImmichTransport,
      private readonly encodedImages?: ImmichEncodedImageTransport) {
    this.api = normalizeServer(server);
    this.key = key.trim();
    this.transport = transport;
    if (!this.key || /[^\x21-\x7e]/.test(this.key)) throw new ImmichError('config');
  }

  private request<T>(path: string, decode: (r: Response) => Promise<T>,
      body?: object, signal?: AbortSignal): Promise<T> {
    return this.requestWith(this.transport,path,decode,body,signal);
  }
  private async requestWith<T,R extends Pick<Response,'status'|'ok'|'redirected'>>(
      transport:((input:string,init:SecureRequestInit)=>Promise<R>)|undefined,
      path:string, decode:(r:R)=>Promise<T>, body?:object, signal?:AbortSignal):Promise<T>{
    if (!transport) throw new ImmichError('unsupported');
    const controller = new AbortController();
    const abort = () => controller.abort();
    signal?.addEventListener('abort', abort);
    if (signal?.aborted) abort();
    const timeout = setTimeout(() => controller.abort(), 15000);
    try {
      if (controller.signal.aborted) throw new ImmichError('network');
      const response = await transport(this.api + path, {
        method: body ? 'POST' : 'GET',
        headers: {'x-api-key': this.key, ...(body ? {'Content-Type': 'application/json'} : {})},
        redirect: 'error', credentials: 'omit', signal: controller.signal,
        ...(body ? {body: JSON.stringify(body)} : {}),
      });
      if (controller.signal.aborted) throw new ImmichError('network');
      if (response.redirected) throw new ImmichError('network');
      if (response.status === 401) throw new ImmichError('auth');
      if (response.status === 403) throw new ImmichError('permission');
      if (!response.ok) throw new ImmichError('server');
      try {
        const value=await decode(response);
        if(controller.signal.aborted)throw new ImmichError('network');
        return value;
      } catch (e) {
        if (e instanceof ImmichError) throw e;
        throw new ImmichError('response');
      }
    } catch (e) {
      if (e instanceof ImmichError) throw e;
      throw new ImmichError('network');
    } finally { clearTimeout(timeout); signal?.removeEventListener('abort', abort); }
  }
  private json(path: string, body?: object): Promise<unknown> {
    return this.request(path, r => r.json(), body);
  }

  async version(): Promise<number> {
    const v = record(await this.json('/server/version'));
    if (v.major !== 2 && v.major !== 3) throw new ImmichError('unsupported');
    return v.major;
  }
  async albums(): Promise<Album[]> {
    const data = await this.json('/albums');
    if (!Array.isArray(data)) throw new ImmichError('response');
    return data.map(album);
  }
  async albumPhotos(albumId: string, major: number, page = 1): Promise<PhotoPage> {
    const safeId = id(albumId);
    if (!Number.isSafeInteger(page) || page < 1) throw new ImmichError('config');
    if (major === 2) {
      if (page !== 1) throw new ImmichError('config');
      const data = record(await this.json('/albums/' + safeId));
      return {photos: photos(data.assets), nextPage: null};
    }
    if (major !== 3) throw new ImmichError('unsupported');
    return this.searchPhotos({albumIds: [safeId]}, page);
  }
  async libraryPhotos(favorites = false, page = 1): Promise<PhotoPage> {
    // Explicit timeline visibility: Immich v3 changed the default to all visible assets.
    return this.searchPhotos({visibility: 'timeline', ...(favorites ? {isFavorite: true} : {})}, page);
  }
  async people(page = 1): Promise<PersonPage> {
    if (!Number.isSafeInteger(page) || page < 1) throw new ImmichError('config');
    const data = record(await this.json('/people?withHidden=false&size=12&page=' + page));
    if (!Array.isArray(data.people) || typeof data.hasNextPage !== 'boolean') throw new ImmichError('response');
    const people = data.people.map(record).filter(p => p.isHidden === false).map(p => ({id:id(p.id), name:text(p.name)}));
    return {people, nextPage: data.hasNextPage ? page + 1 : null};
  }
  async personPhotos(personId: string, page = 1): Promise<PhotoPage> {
    return this.searchPhotos({personIds: [id(personId)], visibility: 'timeline'}, page);
  }
  async personThumbnail(personId: string, signal?: AbortSignal): Promise<string> {
    return this.image('/people/' + id(personId) + '/thumbnail', 2 * 1024 * 1024, signal);
  }
  async libraryVideos(page = 1): Promise<VideoPage> {
    if (!Number.isSafeInteger(page) || page < 1) throw new ImmichError('config');
    const data = record(await this.json('/search/metadata', {visibility:'timeline',type:'VIDEO',page,size:12}));
    const assets = record(data.assets);
    if (!Array.isArray(assets.items)) throw new ImmichError('response');
    const videos: VideoAsset[] = assets.items.map(record).filter(a => a.type === 'VIDEO').map(a => ({
      id:id(a.id),type:'VIDEO',originalFileName:text(a.originalFileName),
      ...(typeof a.duration === 'string' && /^\d{1,6}:\d{2}:\d{2}(\.\d+)?$/.test(a.duration) ? {duration:a.duration} : {})
    }));
    const next = assets.nextPage;
    const nextPage = next == null ? null : Number(next);
    if (nextPage !== null && (!Number.isSafeInteger(nextPage) || nextPage <= page)) throw new ImmichError('response');
    return {videos,nextPage};
  }
  // Returns an endpoint only, never a credential-bearing URL. Not a playable source
  // until the native transport has verified authentication for all range requests.
  videoPlaybackUrl(videoId: string): string {
    return this.api + '/assets/' + id(videoId) + '/video/playback';
  }
  private async searchPhotos(filter: object, page: number): Promise<PhotoPage> {
    if (!Number.isSafeInteger(page) || page < 1) throw new ImmichError('config');
    const data = record(await this.json('/search/metadata', {...filter, type: 'IMAGE', page, size: 50}));
    const assets = record(data.assets);
    const next = assets.nextPage;
    const nextPage = next === null || next === undefined ? null : Number(next);
    if (nextPage !== null && (!Number.isSafeInteger(nextPage) || nextPage <= page))
      throw new ImmichError('response');
    return {photos: photos(assets.items), nextPage};
  }
  async preview(photoId: string, signal?: AbortSignal): Promise<string> {
    return this.image('/assets/' + id(photoId) + '/thumbnail?size=thumbnail', 2 * 1024 * 1024, signal);
  }
  async viewerImage(photoId: string, signal?: AbortSignal, quality: ViewerQuality = 'preview'): Promise<ViewerImage> {
    const safeId = id(photoId);
    if (quality !== 'preview' && quality !== 'thumbnail') throw new ImmichError('config');
    // Explicit economy mode never upgrades to a larger image, even on failure.
    if (quality === 'thumbnail') return {uri: await this.preview(safeId, signal), quality:'thumbnail'};
    try {
      return {uri: await this.image('/assets/' + safeId + '/thumbnail?size=preview', 6 * 1024 * 1024, signal), quality:'preview'};
    } catch (e) {
      // Do not retry on authentication, permission or transport failures.
      if (!(e instanceof ImmichError) || (e.kind !== 'server' && e.kind !== 'response')) throw e;
      return {uri: await this.preview(safeId, signal), quality:'thumbnail'};
    }
  }
  private image(path: string, limit: number, signal?: AbortSignal): Promise<string> {
    if(this.encodedImages)return this.requestWith(this.encodedImages,path,async r=>{
      if(r.mime!=='image/jpeg'&&r.mime!=='image/png'&&r.mime!=='image/webp')
        throw new ImmichError('response');
      if(!Number.isSafeInteger(r.byteLength)||r.byteLength<1||r.byteLength>limit||
         typeof r.base64!=='string'||r.base64.length!==Math.ceil(r.byteLength/3)*4)
        throw new ImmichError('response');
      return 'data:'+r.mime+';base64,'+r.base64;
    },undefined,signal);
    return this.request(path, async r => {
      const mime = r.headers.get('content-type')?.split(';')[0].trim();
      if (mime !== 'image/jpeg' && mime !== 'image/png' && mime !== 'image/webp')
        throw new ImmichError('response');
      if (Number(r.headers.get('content-length')) > limit) throw new ImmichError('response');
      const bytes = new Uint8Array(await r.arrayBuffer());
      if (!bytes.length || bytes.length > limit) throw new ImmichError('response');
      return 'data:' + mime + ';base64,' + base64(bytes);
    }, undefined, signal);
  }
}
