// SPDX-License-Identifier: GPL-3.0-only
import React, {useEffect, useRef, useState} from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import {createPreferenceStore, DEFAULT_PREFERENCES, mayResetPreferences} from './ui/preferences';
import type {Preferences} from './ui/preferences';
import {useKeplerAppStateManager} from '@amazon-devices/react-native-kepler';
import {ActivityIndicator, BackHandler, Image, Pressable, ScrollView, StyleSheet, Text, TextInput, useWindowDimensions, View} from 'react-native';
import {ImmichClient, ImmichError, searchPageNumber} from './immich/client';
import type {Album, Photo, Person, VideoAsset, SearchPage} from './immich/client';
import {ConnectionSlot} from './immich/connectionSlot';
import {createScreenImageOwner} from './immich/screenImageOwner';
import type {ScopedScreenSession,ScreenImageOwner} from './immich/screenImageOwner';
import {useScopedRegion,useScopedThumbnails} from './ui/useScopedImages';
import type {ConnectionHandle} from './immich/connectionSlot';
import {demoFetch, DEMO_VIDEO_ID} from './immich/demo';
import {modernExtendedDemoFetch, extendedAlbumName} from './immich/extendedDemo';
import VideoScreen from './ui/VideoScreen';
import PhotoViewer from './ui/PhotoViewer';
import {demoVideoSource, mayBrowseVideos} from './ui/video';
import {galleryPage, pageRange, stepPhoto, SLIDE_SECONDS, mergePhotoPage} from './ui/gallery';
import {adjacentLoadedPage, libraryFocusTarget, loadedPagePosition, preferredCardIndex} from './ui/browseFocus';
import type {LibraryFocus} from './ui/browseFocus';
import {strings} from './ui/strings';
import type {Language} from './ui/strings';
import {tvColors as colors, tvLayout} from './ui/tvTheme';
import WelcomeArtwork from './ui/WelcomeArtwork';
import {viewerPresentation} from './ui/viewerPresentation';
import {shuffledSlides, nextSlide} from './ui/slideshow';
import {checkServer, validSetupKey, mayConnect, mayEditSetup, setupExamples, SERVER_INPUT_LIMIT, KEY_INPUT_LIMIT, SETUP_READ_PERMISSIONS} from './ui/serverSetup';
import type {SetupExample} from './ui/serverSetup';

// Release gate: keep disabled until actual Immich and lifecycle tests pass.
const LIVE_CONNECTIONS_ENABLED = false;
type Screen = 'setup' | 'server-setup' | 'albums' | 'photos' | 'preview' | 'settings' | 'people' | 'videos' | 'video';
const preferenceStore = createPreferenceStore(AsyncStorage);
type Copy = typeof strings.en;
type GallerySource = {kind: 'album'; album: Album} | {kind: 'person'; person: Person} | {kind: 'timeline' | 'favorites'};
type Session = {client: ImmichClient; major: number; demo: boolean; extendedDemo: boolean; images:ScreenImageOwner|null};
export type OpenNativeConnection = (server: string, key: string) => ScopedScreenSession & {client:ImmichClient};

function Action({label, onPress, disabled = false, first = false, children, tile = false, testID, width, variant = "default", detail, selected}: {
  label: string; onPress: () => void; disabled?: boolean; first?: boolean;
  children?: React.ReactNode; tile?: boolean; testID?: string; width?: number;
  variant?: "default" | "primary" | "category"; detail?: string; selected?: boolean;
}) {
  const [focused, setFocused] = useState(false);
  return <Pressable testID={testID} accessibilityRole="button" accessibilityLabel={label} accessibilityState={{disabled, ...(selected !== undefined ? {selected} : {})}} disabled={disabled}
    onPress={onPress} onFocus={() => setFocused(true)} onBlur={() => setFocused(false)}
    hasTVPreferredFocus={first && !disabled} style={[styles.button, tile && styles.tile,
      variant === 'primary' && styles.primaryButton, variant === 'category' && styles.categoryButton,
      width !== undefined && {width}, selected && styles.selectedButton, focused && styles.focus, disabled && styles.disabled]}>
    {children}<Text numberOfLines={2} style={[styles.buttonText, tile && styles.tileText, variant === 'category' && styles.categoryTitle]}>{label}</Text>
    {!!detail && <Text numberOfLines={2} style={styles.categoryDetail}>{detail}</Text>}
  </Pressable>;
}

function PhotoCard({photo, uri, label, first, onPress, date, disabled, testID, width,onImageError}: {
  photo: Photo; uri?: string | null; label: string; first: boolean; onPress: () => void; date?: string; disabled?: boolean; testID?: string; width: number; onImageError?:(uri:string)=>void;
}) {
  const [failedUri, setFailedUri] = useState<string|null>(null);
  const failed=!!uri&&failedUri===uri;
  return <Action tile width={width} testID={testID} label={photo.originalFileName} first={first} onPress={onPress} disabled={disabled}>
    <View style={styles.thumbnail}>
      {uri && !failed ? <Image key={uri} source={{uri}} resizeMode="cover" style={styles.thumbImage}
        onError={() => {setFailedUri(uri);onImageError?.(uri);}}/> : uri === undefined && !failed ?
        <ActivityIndicator color="#93c5fd"/> : <Text style={styles.body}>{label}</Text>}
    </View>
    {!!date && <Text style={styles.muted}>{date}</Text>}
  </Action>;
}

// Use ordinary flex layout rather than a platform-specific sticky header.
// Remount only the scrolling region on a page change, not the toolbar;
// this avoids carrying the previous page's bottom scroll offset forward.
function BrowsePane({pinned, pageStart, toolbarID, toolbar, children}: {
  pinned: boolean; pageStart: number; toolbarID: string; toolbar: React.ReactNode; children: React.ReactNode;
}) {
  const header = <View testID={toolbarID} style={pinned && styles.browseToolbar}>{toolbar}</View>;
  return <View style={styles.browsePane}>
    {pinned && header}
    <ScrollView key={pageStart} style={styles.scroll} contentContainerStyle={styles.scrollContent}>
      {!pinned && header}
      {children}
    </ScrollView>
  </View>;
}

export default function ImmichApp({openNative}: {openNative?: OpenNativeConnection} = {}) {
  const liveEnabled = LIVE_CONNECTIONS_ENABLED && !!openNative;
  const {width, height} = useWindowDimensions();
  const layout = tvLayout(width, height);
  const gridLayout = [styles.grid, {gap: layout.gap}];
  const [prefs, setPrefs] = useState<Preferences>(DEFAULT_PREFERENCES);
  const preferenceRef = useRef(prefs);
  const [preferencesReady, setPreferencesReady] = useState(false);
  const [resetPending, setResetPendingState] = useState(false);
  const resetPendingRef = useRef(false);
  const setResetPending = (pending:boolean) => {
    resetPendingRef.current = pending;
    setResetPendingState(pending);
  };
  const [storageError, setStorageError] = useState(false);
  const writeGeneration = useRef(0);
  const {language, seconds, viewerQuality, shuffle, repeat, startFullscreen, showFullscreenHint} = prefs;
  const copy = strings[language];
  useEffect(() => {
    let active = true;
    preferenceStore.load().then(value => {
      if (active) {preferenceRef.current = value; setPrefs(value);}
    }).catch(() => {if (active) setStorageError(true);})
      .finally(() => {if (active) setPreferencesReady(true);});
    return () => {active = false; writeGeneration.current++;};
  }, []);
  const persist = (value: Preferences, reset = false) => {
    if (!preferencesReady) return;
    preferenceRef.current = value; setPrefs(value);
    const current = ++writeGeneration.current;
    setStorageError(false);
    const write = reset ? preferenceStore.reset() : preferenceStore.save(value);
    void write.catch(() => {if (current === writeGeneration.current) setStorageError(true);});
  };
  const setLanguage = (value: Language) => persist({...preferenceRef.current, language: value});
  const cycleSeconds = () => {
    const current = preferenceRef.current;
    persist({...current, seconds: SLIDE_SECONDS[(SLIDE_SECONDS.indexOf(current.seconds) + 1) % SLIDE_SECONDS.length]});
  };
  const [server, setServer] = useState('');
  const [key, setKey] = useState('');
  const setupEpoch=useRef(0);
  const setupEditEpoch=setupEpoch.current;
  const clearSetupDraft=(keepServer=false)=>{
    setupEpoch.current++;
    setKey('');
    if(!keepServer)setServer('');
  };
  const [setupStep, setSetupStep] = useState<1|2>(1);
  const [setupExample, setSetupExample] = useState<SetupExample>('secure');
  const [screen, setScreen] = useState<Screen>('setup');
  const [settingsFrom, setSettingsFrom] = useState<'setup' | 'server-setup' | 'albums' | 'photos' | 'people' | 'videos'>('setup');
  const [albumPage, setAlbumPage] = useState(0);
  const [libraryFocus, setLibraryFocus] = useState<LibraryFocus>('open-timeline');
  const [personFocus, setPersonFocus] = useState<string | null>(null);
  const [people, setPeople] = useState<Person[]>([]);
  const [videos, setVideos] = useState<VideoAsset[]>([]);
  const [videoPage, setVideoPage] = useState<SearchPage>(1);
  const [videoNext, setVideoNext] = useState<SearchPage | null>(null);
  const [videoBlocked, setVideoBlocked] = useState(false);
  const [peoplePage, setPeoplePage] = useState(1);
  const [peopleNext, setPeopleNext] = useState<number | null>(null);
  const [portraits, setPortraits] = useState<Record<string, string | null>>({});
  const [covers, setCovers] = useState<Record<string, string | null>>({});
  const [albums, setAlbums] = useState<Album[]>([]);
  const [selected, setSelected] = useState<GallerySource | null>(null);
  const [photos, setPhotos] = useState<Photo[]>([]);
  const [nextPage, setNextPage] = useState<SearchPage | null>(null);
  const [page, setPage] = useState(0);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [fullscreen, setFullscreen] = useState(false);
  const [slideshowFinished, setSlideshowFinished] = useState(false);
  const slideOrder = useRef<number[] | null>(null);
  const pendingFullscreen = useRef(false);
  const clearSlideSession = () => {
    pendingFullscreen.current = false;
    slideOrder.current = null;
    setSlideshowFinished(false);
  };
  // Vega's public component-specific lifecycle API (RN 0.83).
  const appStateManager = useKeplerAppStateManager();
  const foreground = useRef(appStateManager.getCurrentState() === 'active');
  const [isForeground, setIsForeground] = useState(foreground.current);
  const [ready, setReady] = useState(false);
  const [requestBusy, setBusy] = useState(false);
  const [error, setError] = useState<keyof Copy | null>(null);
  const [thumbs, setThumbs] = useState<Record<string, string | null>>({});
  const session = useRef<Session | null>(null);
  const connections = useRef(new ConnectionSlot()).current;
  const disconnectRef=useRef<()=>void>(()=>{});
  const generation = useRef(0);
  const range = pageRange(page, photos.length);
  const albumRange = pageRange(albumPage, albums.length);
  const photo = photos[index];
  // The actual live owner is never the legacy metadata/image client.
  const scopedOwner=session.current?.images??null;
  const coverPage=albums.slice(albumRange.start,albumRange.end);
  const photoPage=photos.slice(range.start,range.end);
  const regionKey=screen==='albums'?'covers:'+albumRange.start+':'+coverPage.map(a=>a.id+':'+(a.coverId??'')).join(',')
    :screen==='photos'?'photos:'+range.start+':'+(selected?.kind==='album'?selected.album.id:selected?.kind==='person'?selected.person.id:selected?.kind)+':'+photoPage.map(p=>p.id).join(',')
    :screen==='preview'?'viewer':'empty';
  const region=useScopedRegion(scopedOwner,regionKey,
    screen==='albums'||screen==='photos'?'gallery':screen==='preview'?'viewer':null);
  const cleanupScoped=()=>{if(scopedOwner&&session.current?.images===scopedOwner)disconnectRef.current();};
  const imageIds=screen==='albums'?[...new Set(coverPage.flatMap(a=>a.coverId?[a.coverId]:[]))]
    :screen==='photos'?photoPage.map(p=>p.id):[];
  const managedTiles=useScopedThumbnails(screen==='albums'||screen==='photos'?region.source:undefined,imageIds,cleanupScoped);
  const busy=requestBusy||region.pending;
  const viewerSource=session.current?.demo?session.current.client:region.source;

  const libraryTarget = libraryFocusTarget(libraryFocus, albums.map(a => a.id), albumPage);
  const peopleTarget = preferredCardIndex(people.map(p => p.id), 0, personFocus);
  const albumPosition = loadedPagePosition(albumPage, albums.length);
  const photoPosition = loadedPagePosition(page, photos.length);
  const changeAlbumPage = (delta: -1 | 1) => {
    const next = adjacentLoadedPage(albumPage, albums.length, delta);
    const start = pageRange(next, albums.length).start;
    setAlbumPage(next);
    setLibraryFocus(albums[start] ? {albumId: albums[start].id} : 'open-timeline');
  };
  const changePhotoPage = (delta: -1 | 1) => {
    const next = adjacentLoadedPage(page, photos.length, delta);
    setIndex(pageRange(next, photos.length).start);
    setPage(next);
  };

  useEffect(() => {
    const s = session.current;
    setPortraits({});
    if (screen !== 'people' || !s?.demo) return;
    let active = true;
    const controller = new AbortController();
    const load = async () => {
      for (const person of people) {
        if (!active) return;
        let uri: string | null = null;
        try {uri = await s.client.personThumbnail(person.id, controller.signal);} catch {}
        if (active) setPortraits(previous => ({...previous, [person.id]: uri}));
      }
    };
    void load();
    return () => {active = false; controller.abort();};
  }, [screen, people]);

  // Covers are optional; missing or failed covers use the count tile.
  useEffect(() => {
    const s = session.current;
    setCovers({});
    if (screen !== 'albums' || !s?.demo) return;
    let active = true;
    const controller = new AbortController();
    const load = async () => {
      for (const album of albums.slice(albumRange.start, albumRange.end)) {
        if (!active) return;
        let uri: string | null = null;
        if (album.coverId) {
          try {uri = await s.client.preview(album.coverId, controller.signal);} catch {}
        }
        if (active) setCovers(previous => ({...previous, [album.id]: uri}));
      }
    };
    void load();
    return () => {active = false; controller.abort();};
  }, [screen, albums, albumRange.start, albumRange.end]);

  // Load at most one visible page, sequentially. No unbounded thumbnail cache.
  useEffect(() => {
    const s = session.current;
    setThumbs({});
    if (screen !== 'photos' || !s?.demo) return;
    let active = true;
    const controller = new AbortController();
    const load = async () => {
      for (const p of photos.slice(range.start, range.end)) {
        if (!active) return;
        let uri: string | null = null;
        try {uri = await s.client.preview(p.id, controller.signal);} catch {}
        if (active) setThumbs(previous => ({...previous, [p.id]: uri}));
      }
    };
    void load();
    return () => {active = false; controller.abort();};
  }, [screen, photos, range.start, range.end]);

  useEffect(() => {
    if (screen !== 'preview' || !playing || !ready || !isForeground || photos.length < 2) return;
    const timer = setTimeout(() => {
      if (!foreground.current) return;
      const next = nextSlide(index, photos.length, slideOrder.current, repeat);
      if (next === null) {
        pendingFullscreen.current = false;
        setPlaying(false); setFullscreen(false); setSlideshowFinished(true);
      } else {
        setReady(false); setIndex(next);
      }
    }, seconds * 1000);
    return () => clearTimeout(timer);
  }, [screen, playing, ready, seconds, index, photos.length, isForeground, repeat]);

  const run = async (work: (active: () => boolean) => Promise<void>) => {
    const current = ++generation.current;
    const active = () => current === generation.current;
    setBusy(true); setError(null);
    try {await work(active);}
    catch (e) {
      if (active()) setError(connections.cleanupFailed ? 'cleanup' : e instanceof ImmichError ? (e.kind === 'server' ? 'serverError' : e.kind) : 'unknown');
    } finally {if (active()) setBusy(false);}
  };
  const disconnect = () => {
    generation.current++; session.current = null;
    const clean = connections.clear();
    setCovers({}); setThumbs({});
    clearSetupDraft(); setSetupStep(1); setSetupExample('secure'); setAlbums([]); setPhotos([]); setSelected(null); setNextPage(null); setAlbumPage(0);
    setLibraryFocus('open-timeline'); setPersonFocus(null);
    setPeople([]); setPeoplePage(1); setPeopleNext(null); setPortraits({});
    setVideos([]); setVideoPage(1); setVideoNext(null); setVideoBlocked(false);
    clearSlideSession(); setFullscreen(false); setPlaying(false); setReady(false); setIndex(0); setPage(0);
    setResetPending(false);
    setBusy(false); setError(clean ? null : 'cleanup'); setScreen('setup');
  };
  const back = () => {
    generation.current++; setBusy(false); setError(null);
    if (screen === 'settings') {
      if (resetPendingRef.current) setResetPending(false);
      else setScreen(settingsFrom);
    }
    else if (screen === 'server-setup') {
      if (!connections.clear()) setError('cleanup');
      clearSetupDraft(setupStep===2);
      if (setupStep === 2) setSetupStep(1);
      else {setSetupExample('secure'); setScreen('setup');}
    }
    else if (screen === 'video') {setScreen('videos');}
    else if (screen === 'videos') {setVideos([]); setVideoPage(1); setVideoNext(null); setVideoBlocked(false); setScreen('albums');}
    else if (screen === 'preview') {
      pendingFullscreen.current = false;
      if (fullscreen) {setFullscreen(previous => viewerPresentation(previous, 'reveal')); return true;}
      clearSlideSession(); setFullscreen(false); setPlaying(false); setReady(false); setPage(galleryPage(index, photos.length)); setScreen('photos');
    } else if (screen === 'photos') {
      setPhotos([]); setSelected(null); setNextPage(null); setPage(0); setScreen(selected?.kind === 'person' ? 'people' : 'albums');
    } else if (screen === 'people') {setPeople([]); setPeopleNext(null); setPeoplePage(1); setPersonFocus(null); setScreen('albums');}
    else if (screen === 'albums') disconnect();
    else {if (!connections.clear()) setError('cleanup'); clearSetupDraft(); return false;}
    return true;
  };
  useEffect(() => {
    const subscription = BackHandler.addEventListener('hardwareBackPress', back);
    return () => subscription.remove();
  }, [screen, index, photos.length, settingsFrom, selected, fullscreen, setupStep]);
  // Keep the latest disconnect callback without repeatedly registering listeners.
  disconnectRef.current = disconnect;
  useEffect(() => {
    const updateLifecycle = (state: unknown) => {
      // Only a confirmed active component may play a slideshow.
      foreground.current = state === 'active';
      setIsForeground(foreground.current);
      if (!foreground.current) {
        setResetPending(false);
        pendingFullscreen.current = false;
        setFullscreen(previous => viewerPresentation(previous, 'background')); setPlaying(false); clearSetupDraft(); setSetupStep(1);
        if (connections.hasLiveConnection) disconnectRef.current();
      }
    };
    const subscription = appStateManager.addEventListener('change', updateLifecycle);
    updateLifecycle(appStateManager.getCurrentState());
    return () => subscription.remove();
  // The documented manager is bound to this mounted interactive component.
  }, [connections]);
  useEffect(() => () => {
    generation.current++;
    setupEpoch.current++;
    foreground.current=false;
    session.current = null;
    connections.clear();
  }, [connections]);

  const mayEditDraft=()=>mayEditSetup(liveEnabled,foreground.current,busy,setupEditEpoch,setupEpoch.current);
  const connect = (demo = false, extendedDemo = false) => {
    if(!demo&&!mayEditDraft())return;
    return run(async active => {
      if (!demo) {
        if (!liveEnabled || !openNative || !foreground.current) throw new ImmichError('unsupported');
        if (checkServer(server).kind !== 'ready' || !validSetupKey(key)) throw new ImmichError('config');
      }
      if (!connections.clear()) {clearSetupDraft(); setError('cleanup'); return;}
      clearSetupDraft(); setSetupStep(1);
      const scoped=demo?null:openNative!(server,key);
      const images:ScreenImageOwner|null=scoped?createScreenImageOwner(scoped,()=>{
        if(session.current?.images===images)disconnectRef.current();
      }):null;
      const connection=scoped??{client:new ImmichClient('https://demo.invalid','demo-only',extendedDemo?modernExtendedDemoFetch:demoFetch),close:()=>{}};
      const handle: ConnectionHandle = {demo, close: images?images.close:connection.close};
      if (!connections.replace(handle)) {setError('cleanup'); return;}
      let established = false;
      try {
        const major = await (demo ? connection.client.version() : connection.client.versionForLiveConnection());
        if (!active() || !connections.owns(handle)) return;
        const items = await connection.client.albums();
        if (!active() || !connections.owns(handle)) return;
        session.current = {client: connection.client, major, demo, extendedDemo: demo && extendedDemo, images};
        setAlbums(items); setAlbumPage(0); setLibraryFocus('open-timeline'); setPersonFocus(null); setScreen('albums');
        established = true;
      } finally {
        if (!established && !connections.clearIfOwned(handle) && active()) setError('cleanup');
      }
    });
  };
  const openVideos = (page:SearchPage = 1) => run(async active => {
    const s = session.current;
    if (!s||!mayBrowseVideos(s.demo)) return;
    const result = await s.client.libraryVideos(page);
    if (!active()) return;
    setVideos(result.videos.slice(0,12)); setVideoPage(page); setVideoNext(result.nextPage); setVideoBlocked(false); setLibraryFocus('open-videos'); setScreen('videos');
  });
  const previousVideoPage = () => {
    const previous=session.current?.client.previousSearchPage(videoPage);
    if(previous!==null&&previous!==undefined)openVideos(previous);
  };
  const openVideo = (video: VideoAsset) => {
    if (!demoVideoSource(session.current?.demo === true, video.id, DEMO_VIDEO_ID)) {setVideoBlocked(true);return;}
    setVideoBlocked(false); setScreen('video');
  };
  const openPeople = (page = 1) => run(async active => {
    const s = session.current;
    if (!s) return;
    const result = await s.client.people(page);
    if (!active()) return;
    setPeople(result.people.slice(0,12)); setPeoplePage(page); setPeopleNext(result.nextPage); setPersonFocus(null); setLibraryFocus('open-people'); setScreen('people');
  });
  const fetchGallery = (s: Session, source: GallerySource, page:SearchPage = 1) => source.kind === 'album'
    ? s.client.albumPhotos(source.album.id, s.major, page)
    : source.kind === 'person' ? s.client.personPhotos(source.person.id, page)
    : s.client.libraryPhotos(source.kind === 'favorites', page);
  const openGallery = (source: GallerySource) => run(async active => {
    const s = session.current;
    if (!s) return;
    const result = await fetchGallery(s, source);
    if (!active()) return;
    const initial = mergePhotoPage([], result);
    if (source.kind === 'person') setPersonFocus(source.person.id);
    else setLibraryFocus(source.kind === 'album' ? {albumId: source.album.id} : source.kind === 'favorites' ? 'open-favorites' : 'open-timeline');
    setSelected(source); setPhotos(initial.photos); setNextPage(initial.nextPage); setPage(0); setIndex(0); setScreen('photos');
  });
  const loadMore = () => run(async active => {
    const s = session.current;
    if (!s || !selected || nextPage === null) return;
    const result = await fetchGallery(s, selected, nextPage);
    if (!active()) return;
    const merged = mergePhotoPage(photos, result);
    setPhotos(merged.photos);
    // Prefer the first genuinely new photo, including when it starts another page.
    if (merged.firstNewIndex !== null) {
      setIndex(merged.firstNewIndex);
      setPage(galleryPage(merged.firstNewIndex, merged.photos.length));
    }
    setNextPage(merged.nextPage);
  });
  const openPhoto = (i: number, auto = false) => {
    if (!photos[i]) return;
    const play = auto && foreground.current && photos.length > 1;
    clearSlideSession();
    slideOrder.current = play && shuffle ? shuffledSlides(photos.length, i) : null;
    pendingFullscreen.current = play && startFullscreen;
    setFullscreen(false); setIndex(i); setReady(false); setPlaying(play); setScreen('preview');
  };
  const move = (delta: number) => {
    const next = stepPhoto(index, photos.length, delta);
    if (next >= 0 && next !== index) {
      // Manual previous/next always follows the library order. A deliberate
      // seek starts a fresh shuffled cycle if automatic playback is active.
      pendingFullscreen.current = false;
      slideOrder.current = playing && shuffle ? shuffledSlides(photos.length, next) : null;
      setSlideshowFinished(false); setReady(false); setIndex(next);
    }
  };
  const toggleSlideshow = () => {
    if (playing) {
      pendingFullscreen.current = false;
      setPlaying(false);
      return;
    }
    if (!foreground.current || !ready || photos.length < 2) return;
    const restart = slideshowFinished ? (slideOrder.current?.[0] ?? 0) : index;
    if (shuffle && (slideOrder.current === null || slideshowFinished)) {
      slideOrder.current = shuffledSlides(photos.length, restart);
    }
    if (restart !== index) {setReady(false); setIndex(restart);}
    setSlideshowFinished(false); setPlaying(true);
  };
  const viewerReady = () => {
    setReady(true);
    if (pendingFullscreen.current) {
      pendingFullscreen.current = false;
      if (foreground.current) setFullscreen(true);
    }
  };
  const albumName = (a: Album) => session.current?.extendedDemo ? extendedAlbumName(a.id,language) ?? a.albumName : session.current?.demo ? copy.demoAlbum : a.albumName;
  const personName = (person: Person) => person.name.trim() || copy.unnamed;
  const galleryTitle = selected?.kind === 'album' ? albumName(selected.album) : selected?.kind === 'person' ? personName(selected.person) : selected?.kind === 'favorites' ? copy.favorites : copy.timeline;
  const dateLabel = (p: Photo) => p.takenAt ? p.takenAt.slice(0,10) : copy.dateUnknown;

  const setupCheck = screen === 'server-setup'
    ? checkServer(liveEnabled ? server : setupExamples[setupExample]) : {kind:'empty' as const};
  const setupFeedback = setupCheck.kind === 'ready' ? copy.setupFormatOk
    : setupCheck.kind === 'https' ? copy.setupHttpsOnly
    : setupCheck.kind === 'path' ? copy.setupInvalidPath
    : setupCheck.kind === 'empty' ? copy.setupEnterAddress : copy.setupInvalidAddress;
  const full = screen === "preview" && fullscreen;
  const coverUri=(a:Album)=>session.current?.demo?covers[a.id]:a.coverId?managedTiles.images[a.coverId]:null;
  const failCover=(a:Album,uri:string)=>{
    if(session.current?.demo)setCovers(previous=>previous[a.id]===uri?{...previous,[a.id]:null}:previous);
    else if(a.coverId)managedTiles.loadFailed(a.coverId,uri);
  };
  return <View style={[styles.root, {paddingHorizontal: layout.gutter}, layout.compact && styles.compactRoot, full && styles.fullscreenRoot]}>
    {!full && <View style={styles.header}>
      <View style={styles.brand}>
        <View accessible={false} style={styles.brandMark}><View style={styles.brandInset}/></View>
        <View style={styles.brandText}>
          <Text style={styles.title}>Immich Vega TV</Text>
          {session.current?.demo && <Text style={styles.statusLabel}>{copy.offline}</Text>}
        </View>
      </View>
      <View style={styles.controls}>
        {screen !== 'settings' && screen !== 'preview' && screen !== 'video' && <Action testID="open-settings" label={copy.settings} disabled={busy || !preferencesReady}
          onPress={() => {setResetPending(false); if(screen==='server-setup'){clearSetupDraft();setSetupStep(1);} setSettingsFrom(screen); setScreen('settings');}}/>}
        {screen !== 'setup' && screen !== 'video' && <Action testID={screen === 'albums' ? 'disconnect' : 'back'} label={screen === 'albums' ? copy.disconnect : copy.back}
          first={(screen === 'photos' && !photos.length) || (screen === 'people' && !people.length) || (screen === 'videos' && !videos.length)} onPress={back}/>}
      </View>
    </View>}
    {busy && <ActivityIndicator accessibilityLabel={copy.loading} color="#93c5fd"/>}
    {!!error && <Text accessibilityRole="alert" style={styles.error}>{copy[error]}</Text>}
    {storageError && <Text accessibilityRole="alert" style={styles.error}>{copy.storageError}</Text>}
    {screen === 'settings' && !resetPending && <ScrollView style={styles.scroll} contentContainerStyle={styles.scrollContent}>
      <Text style={styles.heading}>{copy.settings}</Text>
      <Text style={styles.body}>{copy.language}</Text>
      <View style={styles.controls}>
        <Action label={(language === 'de' ? '✓ ' : '') + 'Deutsch'} selected={language === 'de'} first onPress={() => setLanguage('de')}/>
        <Action label={(language === 'en' ? '✓ ' : '') + 'English'} selected={language === 'en'} onPress={() => setLanguage('en')}/>
      </View>
      <Text style={styles.body}>{copy.interval}</Text>
      <View style={styles.controls}>{SLIDE_SECONDS.map(s => <Action key={s} label={(seconds === s ? '✓ ' : '') + s + ' ' + copy.seconds} selected={seconds === s}
        onPress={() => persist({...preferenceRef.current, seconds: s})}/>)}</View>
      <Text style={styles.body}>{copy.slideshowOptions}</Text>
      <View style={styles.controls}>
        <Action testID={`shuffle-${shuffle ? 'on' : 'off'}`} selected={shuffle}
          label={copy.shuffle + ': ' + (shuffle ? copy.on : copy.off)}
          onPress={() => persist({...preferenceRef.current, shuffle: !preferenceRef.current.shuffle})}/>
        <Action testID={`repeat-${repeat ? 'on' : 'off'}`} selected={repeat}
          label={copy.repeat + ': ' + (repeat ? copy.on : copy.off)}
          onPress={() => persist({...preferenceRef.current, repeat: !preferenceRef.current.repeat})}/>
        <Action testID={`auto-fullscreen-${startFullscreen ? 'on' : 'off'}`} selected={startFullscreen}
          label={copy.startFullscreen + ': ' + (startFullscreen ? copy.on : copy.off)}
          onPress={() => persist({...preferenceRef.current, startFullscreen: !preferenceRef.current.startFullscreen})}/>
        <Action testID={`fullscreen-hint-${showFullscreenHint ? 'on' : 'off'}`} selected={showFullscreenHint}
          label={copy.fullscreenHintSetting + ': ' + (showFullscreenHint ? copy.on : copy.off)}
          onPress={() => persist({...preferenceRef.current, showFullscreenHint: !preferenceRef.current.showFullscreenHint})}/>
      </View>
      <Text style={styles.muted}>{copy.slideshowOptionsHelp}</Text>
      <Text style={styles.body}>{copy.viewerQuality}</Text>
      <View style={styles.controls}>
        <Action testID="quality-preview" selected={viewerQuality === 'preview'} label={(viewerQuality === 'preview' ? '✓ ' : '') + copy.qualityPreview}
          onPress={() => persist({...preferenceRef.current, viewerQuality:'preview'})}/>
        <Action testID="quality-thumbnail" selected={viewerQuality === 'thumbnail'} label={(viewerQuality === 'thumbnail' ? '✓ ' : '') + copy.qualityThumbnail}
          onPress={() => persist({...preferenceRef.current, viewerQuality:'thumbnail'})}/>
      </View>
      <Text style={styles.muted}>{copy.qualityHelp}</Text>
      <Text style={styles.muted}>{copy.privacy}</Text>
      <Action testID="reset-preferences" label={copy.reset} disabled={!preferencesReady || !isForeground}
        onPress={() => {if (foreground.current && preferencesReady) setResetPending(true);}}/>
    </ScrollView>}
    {screen === 'settings' && resetPending && <ScrollView style={styles.scroll} contentContainerStyle={styles.scrollContent}>
      <Text testID="reset-confirm-heading" style={styles.heading}>{copy.reset}</Text>
      <View style={styles.setupCard}>
        <Text style={styles.body}>{copy.resetQuestion}</Text>
        <Text style={styles.muted}>{copy.resetScope}</Text>
        <View style={styles.controls}>
          <Action testID="reset-cancel" variant="primary" first label={copy.cancel} onPress={() => setResetPending(false)}/>
          <Action testID="reset-confirm" label={copy.resetConfirm} disabled={!isForeground || !preferencesReady}
            onPress={() => {
              if (!mayResetPreferences(resetPendingRef.current, foreground.current, preferencesReady)) return;
              setResetPending(false);
              persist({...DEFAULT_PREFERENCES}, true);
            }}/>
        </View>
      </View>
    </ScrollView>}
    {screen === 'setup' && <ScrollView style={styles.scroll} contentContainerStyle={styles.setupContent}>
      <View style={[styles.welcomePanel, layout.compact && styles.welcomeCompact]}>
        <View style={styles.welcomeCopy}>
          <Text style={styles.eyebrow}>{copy.welcomeTag}</Text>
          <Text testID="welcome-title" style={[styles.welcomeTitle, layout.compact && styles.welcomeTitleCompact]}>{copy.welcome}</Text>
          <Text style={styles.welcomeIntro}>{copy.intro}</Text>
          <View style={styles.welcomeActions}>
            <Action testID="open-demo" variant="primary" label={copy.demo} first onPress={() => connect(true)} disabled={busy}/>
            <Action testID="open-extended-demo" label={copy.extendedDemo} onPress={() => connect(true,true)} disabled={busy}/>
          </View>
          <View style={styles.welcomeActions}>
            <Action testID="open-server-setup" label={copy.setupOpen} onPress={() => {
              clearSetupDraft(); setSetupStep(1); setSetupExample('secure'); setError(null); setScreen('server-setup');
            }} disabled={busy}/>
          </View>
          {!liveEnabled && <Text testID="login-disabled-note" style={styles.muted}>{copy.disabled}</Text>}
        </View>
        {layout.showArtwork && <WelcomeArtwork compact={layout.compact}/>}
      </View>
    </ScrollView>}
    {screen === 'server-setup' && <BrowsePane pinned={layout.pinSetupHeader} pageStart={setupStep} toolbarID="setup-toolbar" toolbar={<>
      <Text testID="server-setup-heading" style={styles.heading}>{copy.setupTitle}</Text>
      <Text testID={`setup-step-${setupStep}`} style={styles.eyebrow}>{copy.setupStep} {setupStep}/2 · {setupStep === 1 ? copy.server : copy.key}</Text>
    </>}>
      {!liveEnabled && <Text testID="setup-offline-note" style={styles.muted}>{copy.setupOffline}</Text>}
      <View style={styles.setupCard}>
        {setupStep === 1 ? <>
          <Text style={styles.body}>{copy.setupAddressHelp}</Text>
          {liveEnabled ? <TextInput key={"server-"+setupEditEpoch} testID="setup-server-input" accessibilityLabel={copy.server}
            autoCapitalize="none" autoCorrect={false} keyboardType="url" maxLength={SERVER_INPUT_LIMIT}
            placeholder="https://photos.example.com" placeholderTextColor={colors.muted}
            value={server} onChangeText={value => {if(mayEditDraft()){setServer(value); setError(null);}}} editable={!busy&&isForeground} style={styles.input}/>
            : <>
              <Text style={styles.muted}>{copy.setupChooseExample}</Text>
              <View style={styles.controls}>
                {(['secure','insecure','extra'] as const).map((example,i) =>
                  <Action key={example} testID={`setup-example-${example}`} selected={setupExample===example}
                    label={copy[example==='secure'?'setupExampleSecure':example==='insecure'?'setupExampleInsecure':'setupExampleExtra']}
                    first={i===0} onPress={() => setSetupExample(example)}/>)}
              </View>
              <Text testID="setup-example-address" style={styles.body}>{setupExamples[setupExample]}</Text>
            </>}
          <Text testID={`setup-address-${setupCheck.kind}`} style={setupCheck.kind==='ready' ? styles.statusLabel : styles.error}>{setupFeedback}</Text>
          {setupCheck.kind==='ready' && <Text testID="setup-api-root" style={styles.muted}>{copy.setupApiRoot}: {setupCheck.api}</Text>}
          <Text style={styles.muted}>{copy.setupNotVerified}</Text>
          <View style={styles.controls}>
            <Action testID="setup-next" variant="primary" label={copy.setupNext} disabled={busy || setupCheck.kind!=='ready'} onPress={() => {if(liveEnabled&&!mayEditDraft())return; clearSetupDraft(true); setSetupStep(2); setError(null);}}/>
            <Action testID="setup-cancel" label={copy.back} onPress={back}/>
          </View>
        </> : <>
          <Text style={styles.body}>{copy.setupKeyHelp}</Text>
          <Text style={styles.muted}>{copy.setupPermissions}</Text>
          <View testID="setup-permissions" style={styles.permissionList}>
            {SETUP_READ_PERMISSIONS.map(permission => <Text key={permission} testID={`setup-permission-${permission}`}
              style={styles.permissionLabel}>{permission}</Text>)}
          </View>
          <Text style={styles.muted}>{copy.setupKeyPrivacy}</Text>
          {liveEnabled ? <>
            <TextInput key={"key-"+setupEditEpoch} testID="setup-key-input" accessibilityLabel={copy.key} autoCapitalize="none" autoCorrect={false}
              secureTextEntry autoComplete="off" textContentType="none" maxLength={KEY_INPUT_LIMIT} placeholder={copy.key} placeholderTextColor={colors.muted}
              value={key} onChangeText={value => {if(mayEditDraft()){setKey(value); setError(null);}}} editable={!busy&&isForeground} style={styles.input}/>
            {!!key && !validSetupKey(key) && <Text testID="setup-key-invalid" style={styles.error}>{copy.setupInvalidKey}</Text>}
            <Action testID="setup-connect" variant="primary" label={copy.connect} disabled={!mayConnect(liveEnabled,isForeground,busy,server,key)} onPress={() => connect()}/>
          </> : <>
            <Text testID="setup-login-locked" style={styles.statusLabel}>{copy.setupLocked}</Text>
            <Text style={styles.muted}>{copy.setupLockedHelp}</Text>
            <Action testID="setup-demo" variant="primary" label={copy.demo} first onPress={() => {clearSetupDraft(); connect(true);}} disabled={busy}/>
          </>}
          <View style={styles.controls}>
            <Action testID="setup-previous" label={copy.setupPrevious} onPress={back}/>
          </View>
        </>}
      </View>
    </BrowsePane>}
    {screen === 'albums' && <BrowsePane pinned={layout.pinBrowseControls} pageStart={albumRange.start} toolbarID="album-toolbar" toolbar={<>
      <Text testID="library-heading" style={styles.heading}>{copy.library}</Text>
      <View style={gridLayout}>
        <Action testID="open-timeline" variant="category" width={layout.tileWidth} detail={copy.timelineDetail} label={copy.timeline} first={libraryTarget === "open-timeline"} onPress={() => openGallery({kind: 'timeline'})} disabled={busy}/>
        <Action testID="open-favorites" variant="category" width={layout.tileWidth} detail={copy.favoritesDetail} label={copy.favorites} first={libraryTarget === "open-favorites"} onPress={() => openGallery({kind: 'favorites'})} disabled={busy}/>
        <Action testID="open-people" variant="category" width={layout.tileWidth} detail={copy.peopleDetail} label={copy.people} first={libraryTarget === "open-people"} onPress={() => openPeople()} disabled={busy}/>
        {mayBrowseVideos(session.current?.demo===true)&&<Action testID="open-videos" variant="category" width={layout.tileWidth} detail={copy.videosDetail} label={copy.videos} first={libraryTarget === "open-videos"} onPress={() => openVideos()} disabled={busy}/>}
      </View>
      <View style={styles.sectionBar}>
        <View style={styles.controls}>
          <Text style={styles.heading}>{copy.albums}</Text>
          {albumPosition.total > 0 && <Text testID="album-page-position" style={styles.muted}>{albums.length} · {copy.page} {albumPosition.current}/{albumPosition.total}</Text>}
        </View>
        <View style={styles.controls}>
          {albumRange.start > 0 && <Action testID="album-previous-page" label={copy.previousPage} onPress={() => changeAlbumPage(-1)} disabled={busy}/>}
          {albumRange.end < albums.length && <Action testID="album-next-page" label={copy.nextPage} onPress={() => changeAlbumPage(1)} disabled={busy}/>}
        </View>
      </View>
    </>}>
      {!albums.length && <Text style={styles.body}>{copy.noAlbums}</Text>}
      <View style={gridLayout}>
        {coverPage.map((a,i) => {
          const uri=coverUri(a);
          return <Action key={a.id} testID={`album-card-${albumRange.start+i}`} first={libraryTarget === `album-card-${albumRange.start+i}`} tile width={layout.tileWidth} label={albumName(a)}
          onPress={() => openGallery({kind: 'album', album: a})} disabled={busy}>
          <View style={styles.thumbnail}>
            {uri ? <Image key={uri} source={{uri}} resizeMode="cover" style={styles.thumbImage}
              onError={()=>failCover(a,uri)}/> :
              a.coverId && uri === undefined ? <ActivityIndicator color="#93c5fd"/> :
              <Text style={styles.hero}>{a.assetCount}</Text>}
          </View>
          <Text style={styles.muted}>{a.assetCount} · {copy.mediaCount}</Text>
        </Action>;})}
      </View>
    </BrowsePane>}
    {screen === 'videos' && <ScrollView style={styles.scroll} contentContainerStyle={styles.scrollContent}>
      <Text testID="videos-heading" style={styles.heading}>{copy.videos}</Text>
      <Text style={styles.muted}>{copy.page} {searchPageNumber(videoPage)}</Text>
      {videoBlocked && <Text accessibilityRole="alert" style={styles.error}>{copy.videoBlocked}</Text>}
      {!videos.length && <Text style={styles.body}>{copy.noVideos}</Text>}
      <View style={gridLayout}>{videos.map((v,i)=><Action key={v.id} testID={`video-card-${i}`} tile width={layout.tileWidth} label={v.originalFileName}
        onPress={()=>openVideo(v)} first={i===0} disabled={busy}>
        <View style={styles.thumbnail}><Text style={styles.hero}>▶</Text>
          <Text style={styles.muted}>{v.duration ?? '—'}</Text></View>
      </Action>)}</View>
      <View style={styles.controls}>
        {searchPageNumber(videoPage)>1&&<Action label={copy.previousPage} onPress={previousVideoPage} disabled={busy}/>}
        {videoNext!==null&&<Action label={copy.nextPage} onPress={()=>openVideos(videoNext)} disabled={busy}/>}
      </View>
    </ScrollView>}
    {screen === 'video' && session.current?.demo && <VideoScreen copy={copy} onBack={back}/>}
    {screen === 'people' && <ScrollView style={styles.scroll} contentContainerStyle={styles.scrollContent}>
      <Text testID="people-heading" style={styles.heading}>{copy.people}</Text>
      <Text style={styles.muted}>{copy.page} {peoplePage}</Text>
      {!people.length && <Text style={styles.body}>{copy.noPeople}</Text>}
      <View style={gridLayout}>{people.map((p, i) => <Action key={p.id} testID={`person-card-${i}`} tile width={layout.tileWidth} label={personName(p)} first={i === peopleTarget}
        onPress={() => openGallery({kind:'person', person:p})} disabled={busy}>
        <View style={styles.thumbnail}>{session.current?.demo&&portraits[p.id] ? <Image source={{uri:portraits[p.id]!}} resizeMode="contain" style={styles.thumbImage}
          onError={() => setPortraits(previous => ({...previous,[p.id]:null}))}/> :
          session.current?.demo&&portraits[p.id] === undefined ? <ActivityIndicator color="#93c5fd"/> :
          <Text style={styles.hero}>{personName(p).slice(0,1).toUpperCase()}</Text>}</View>
      </Action>)}</View>
      <View style={styles.controls}>
        {peoplePage > 1 && <Action label={copy.previousPage} onPress={() => openPeople(peoplePage-1)} disabled={busy}/>}
        {peopleNext !== null && <Action label={copy.nextPage} onPress={() => openPeople(peopleNext)} disabled={busy}/>}
      </View>
    </ScrollView>}
    {screen === 'photos' && <BrowsePane pinned={layout.pinBrowseControls} pageStart={range.start} toolbarID="photo-toolbar" toolbar={<>
      <View style={styles.sectionBar}>
        <Text testID="gallery-heading" style={[styles.heading, styles.sectionTitle]} numberOfLines={1}>{galleryTitle}</Text>
        <Text testID="photo-page-position" style={styles.muted}>{copy.photoCount}: {photos.length}{photoPosition.total > 0 ? ' · ' + (nextPage !== null ? copy.loadedPage : copy.page) + ' ' + photoPosition.current + '/' + photoPosition.total : ''}</Text>
      </View>
      {photos.length > 0 && <View style={styles.controls}>
        <Action testID="start-slideshow" variant="primary" label={copy.slideshow} onPress={() => openPhoto(range.start, true)} disabled={busy || !isForeground || photos.length < 2}/>
        <Action testID={`slide-duration-${seconds}`} label={copy.interval + ': ' + seconds + ' ' + copy.seconds}
          onPress={cycleSeconds} disabled={!preferencesReady}/>
      </View>}
      {nextPage !== null && photos.length > 0 && <Text style={styles.muted}>{copy.slideshowLoadedOnly}</Text>}
      {/* On a TV the toolbar remains visible while only the tiles scroll. */}
      {(range.start > 0 || range.end < photos.length || nextPage !== null) && <View style={styles.controls}>
        {range.start > 0 && <Action testID="photo-previous-page" label={copy.previousPage} onPress={() => changePhotoPage(-1)} disabled={busy}/>}
        {range.end < photos.length && <Action testID="photo-next-page" label={copy.nextPage} onPress={() => changePhotoPage(1)} disabled={busy}/>}
        {nextPage !== null && <Action testID="load-more-photos" label={copy.loadMore} onPress={loadMore} disabled={busy}/>}
      </View>}
    </>}>
      {!photos.length && <Text style={styles.body}>{copy.empty}</Text>}
      <View style={gridLayout}>
        {photos.slice(range.start, range.end).map((p, i) => <PhotoCard key={p.id} testID={`photo-card-${range.start+i}`} photo={p} uri={session.current?.demo?thumbs[p.id]:managedTiles.images[p.id]} width={layout.tileWidth}
          onImageError={uri=>managedTiles.loadFailed(p.id,uri)}
          label={copy.unavailable} disabled={busy} date={dateLabel(p)} first={range.start + i === index || (i === 0 && (index < range.start || index >= range.end))}
          onPress={() => openPhoto(range.start + i)}/>)}
      </View>
    </BrowsePane>}
    {screen === 'preview' && photo && session.current && <View testID={ready ? "viewer-image-ready" : "viewer-image-pending"} style={styles.viewer}>
      <View style={[styles.photoStage, full && styles.fullscreenStage]}>
        {viewerSource?<PhotoViewer key={photo.id+":"+viewerQuality} source={viewerSource} photoId={photo.id} copy={copy} quality={viewerQuality}
          hideQualityLabel={full} onReady={viewerReady} onCleanupFailed={cleanupScoped}
          onFailed={() => {pendingFullscreen.current = false; setFullscreen(previous => viewerPresentation(previous, 'failed')); setReady(false); setPlaying(false);}}/>:
          <ActivityIndicator accessibilityLabel={copy.loading} color="#93c5fd"/>}
        {full && <Pressable testID="fullscreen-reveal" accessibilityRole="button" accessibilityLabel={copy.showControls + ' · ' + (index+1) + '/' + photos.length}
          hasTVPreferredFocus onPress={() => setFullscreen(previous => viewerPresentation(previous, 'reveal'))}
          style={styles.fullscreenTarget}>
          {showFullscreenHint && <View pointerEvents="none" style={styles.fullscreenHint}>
            <Text testID={`fullscreen-position-${index+1}`} style={styles.fullscreenHintText}>{index+1}/{photos.length} · {copy.fullscreenHint}</Text>
          </View>}
        </Pressable>}
      </View>
      {!full && <View style={styles.viewerInfo}>
        <View style={styles.viewerText}>
          <Text testID={`viewer-position-${index+1}`} style={styles.viewerPosition} numberOfLines={1}>{copy.photoPosition} {index + 1}/{photos.length} · {photo.originalFileName}</Text>
          <Text numberOfLines={1} style={styles.muted}>{galleryTitle} · {dateLabel(photo)}</Text>
        </View>
        <View style={[styles.stateBadge, playing && styles.stateBadgePlaying]}>
          <Text testID={playing ? "slideshow-playing" : slideshowFinished ? "slideshow-finished" : "slideshow-paused"} style={styles.stateText}>
            {playing ? copy.slideshowRunning : slideshowFinished ? copy.slideshowFinished : copy.slideshowStopped} · {seconds} {copy.seconds}
          </Text>
        </View>
      </View>}
      {!full && <View style={styles.controls}>
        <Action testID="previous-photo" label={copy.previous} onPress={() => move(-1)} disabled={photos.length < 2}/>
        <Action testID="slideshow-toggle" variant="primary" label={playing ? copy.pause : slideshowFinished ? copy.replay : copy.resume}
          onPress={toggleSlideshow} disabled={!isForeground || photos.length < 2 || (!playing && !ready)}/>
        {/* Prefer a control that is enabled even while the viewer image loads. */}
        <Action testID="next-photo" label={copy.next} first={photos.length > 1} onPress={() => move(1)} disabled={photos.length < 2}/>
        <Action testID="return-gallery" label={copy.returnGallery} first={photos.length < 2} onPress={back}/>
        <Action testID="enter-fullscreen" label={copy.fullscreen} disabled={!ready || !isForeground}
          onPress={() => setFullscreen(previous => viewerPresentation(previous, 'enter', ready && foreground.current))}/>
      </View>}
    </View>}
  </View>;
}

const styles = StyleSheet.create({
  root: {flex: 1, backgroundColor: colors.background, paddingVertical: 22},
  compactRoot: {paddingVertical: 16},
  fullscreenRoot: {paddingVertical: 0, paddingHorizontal: 0, backgroundColor: colors.imageWell},
  header: {flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: 10,
    borderBottomWidth: 1, borderBottomColor: colors.border, paddingBottom: 8},
  brand: {flexDirection: 'row', alignItems: 'center', gap: 12, flexShrink: 1},
  brandText: {flexShrink: 1},
  brandMark: {width: 34, height: 34, borderRadius: 9, backgroundColor: colors.accentSurface,
    borderWidth: 2, borderColor: colors.accent, justifyContent: 'center', alignItems: 'center'},
  brandInset: {width: 16, height: 16, borderRadius: 4, borderWidth: 2, borderColor: colors.accent,
    transform: [{rotate: '-12deg'}]},
  title: {fontSize: 26, color: colors.text, fontWeight: '700'},
  statusLabel: {color: colors.accent, fontSize: 15, fontWeight: '600'},
  hero: {fontSize: 34, fontWeight: '700', color: colors.text, marginBottom: 8},
  heading: {fontSize: 27, color: colors.text, fontWeight: '700', marginVertical: 7},
  body: {fontSize: 18, color: colors.text, marginVertical: 4},
  muted: {fontSize: 16, color: colors.muted, marginVertical: 3},
  error: {fontSize: 18, color: colors.error, marginVertical: 8},
  setupContent: {flexGrow: 1, justifyContent: 'center', paddingVertical: 14},
  welcomePanel: {flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 28,
    backgroundColor: colors.surface, borderRadius: 20, borderWidth: 1, borderColor: colors.border, padding: 34},
  welcomeCompact: {padding: 22, gap: 18},
  welcomeCopy: {flex: 1, minWidth: 0, gap: 9},
  eyebrow: {fontSize: 16, letterSpacing: 1.4, color: colors.accent, fontWeight: '700'},
  welcomeTitle: {fontSize: 48, lineHeight: 55, color: colors.text, fontWeight: '700'},
  welcomeTitleCompact: {fontSize: 36, lineHeight: 43},
  welcomeIntro: {fontSize: 19, lineHeight: 26, color: colors.muted},
  welcomeActions: {flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginTop: 6},
  setupCard: {backgroundColor: colors.surface, borderRadius: 16, borderWidth: 1, borderColor: colors.border, padding: 18, marginVertical: 8, gap: 8},
  permissionList: {flexDirection: 'row', flexWrap: 'wrap', gap: 8},
  permissionLabel: {color: colors.accent, fontSize: 16, fontWeight: '600',
    backgroundColor: colors.accentSurface, borderRadius: 6, paddingHorizontal: 10, paddingVertical: 5},
  input: {color: colors.text, fontSize: 22, backgroundColor: colors.elevated, padding: 16, marginBottom: 12, borderRadius: 8},
  button: {backgroundColor: colors.surface, borderColor: colors.border, borderWidth: 3, borderRadius: 12,
    paddingHorizontal: 12, paddingVertical: 9, minHeight: 42, justifyContent: 'center'},
  primaryButton: {backgroundColor: colors.accentSurface, borderColor: '#507D77'},
  selectedButton: {borderColor: colors.accent},
  categoryButton: {minHeight: 78, justifyContent: 'center', padding: 12},
  categoryTitle: {fontSize: 20},
  categoryDetail: {fontSize: 15, color: colors.muted, marginTop: 4},
  focus: {borderColor: colors.focus, backgroundColor: colors.focusSurface},
  disabled: {opacity: 0.5},
  buttonText: {color: colors.text, fontSize: 18, fontWeight: '600'},
  tileText: {fontSize: 18},
  controls: {flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 10, marginVertical: 4},
  grid: {flexDirection: 'row', flexWrap: 'wrap', marginVertical: 8},
  tile: {padding: 6, justifyContent: 'flex-start'},
  thumbnail: {aspectRatio: 16 / 9, backgroundColor: colors.imageWell, borderRadius: 8, overflow: 'hidden',
    alignItems: 'center', justifyContent: 'center', marginBottom: 5},
  thumbImage: {width: '100%', height: '100%'},
  browsePane: {flex: 1, minHeight: 0},
  browseToolbar: {flexShrink: 0, borderBottomWidth: 1, borderBottomColor: colors.border, paddingBottom: 4},
  scroll: {flex: 1},
  scrollContent: {paddingBottom: 14},
  sectionBar: {flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: 8},
  sectionTitle: {flexShrink: 1},
  viewer: {flex: 1, alignItems: 'center'},
  photoStage: {flex: 1, minHeight: 100, width: '100%', backgroundColor: colors.imageWell, borderRadius: 10},
  fullscreenStage: {borderRadius: 0, position: 'relative'},
  fullscreenTarget: {...StyleSheet.absoluteFillObject, alignItems: 'center', justifyContent: 'flex-end'},
  fullscreenHint: {marginBottom: 12, paddingVertical: 6, paddingHorizontal: 14, borderRadius: 8,
    backgroundColor: colors.background, borderColor: colors.focus, borderWidth: 1},
  fullscreenHintText: {fontSize: 16, color: colors.text},
  viewerInfo: {width: '100%', flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12, paddingVertical: 6},
  viewerText: {flex: 1, minWidth: 0},
  viewerPosition: {fontSize: 19, fontWeight: '600', color: colors.text},
  stateBadge: {backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 10, paddingVertical: 6, borderRadius: 8},
  stateBadgePlaying: {backgroundColor: colors.accentSurface, borderColor: '#507D77'},
  stateText: {fontSize: 16, color: colors.text},
});
