// SPDX-License-Identifier: GPL-3.0-only
import React, {useRef, useState} from 'react';
import {ActivityIndicator, BackHandler, Image, Pressable, ScrollView, StyleSheet, Text, TextInput, View} from 'react-native';
import {ImmichClient, ImmichError} from './immich/client';
import {demoFetch} from './immich/demo';
// Keep real credentials out of the unverified native transport.
const LIVE_CONNECTIONS_ENABLED = false;
import type {Album, Photo} from './immich/client';

type Screen = 'setup' | 'albums' | 'photos' | 'preview';
const messages: Record<string, string> = {
  config: 'Enter an HTTPS server URL and a valid API key.',
  auth: 'Authentication failed. Check your API key.',
  permission: 'The API key is missing a required read permission.',
  network: 'Could not connect securely to the server.',
  server: 'The server returned an error.',
  response: 'The server returned an unexpected response.',
  unsupported: 'This prototype targets Immich 2.x and 3.x.',
};
function Action({label, onPress, disabled = false, first = false}: {
  label: string; onPress: () => void; disabled?: boolean; first?: boolean;
}) {
  const [focused, setFocused] = useState(false);
  return <Pressable accessibilityRole="button" disabled={disabled} onPress={onPress}
    onFocus={() => setFocused(true)} onBlur={() => setFocused(false)}
    hasTVPreferredFocus={first} style={[styles.button, focused && styles.focus, disabled && styles.disabled]}>
    <Text style={styles.buttonText}>{label}</Text>
  </Pressable>;
}

export default function ImmichApp() {
  const [server, setServer] = useState('');
  const [key, setKey] = useState('');
  const [screen, setScreen] = useState<Screen>('setup');
  const [albums, setAlbums] = useState<Album[]>([]);
  const [selected, setSelected] = useState<Album | null>(null);
  const [photos, setPhotos] = useState<Photo[]>([]);
  const [nextPage, setNextPage] = useState<number | null>(null);
  const [image, setImage] = useState<string | null>(null);
  const [photoName, setPhotoName] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const session = useRef<{client: ImmichClient; major: number} | null>(null);
  const generation = useRef(0);

  const run = async (work: (active: () => boolean) => Promise<void>) => {
    const current = ++generation.current;
    const active = () => current === generation.current;
    setBusy(true); setError('');
    try { await work(active); }
    catch (e) { if (active()) setError(e instanceof ImmichError ? messages[e.kind] : 'Unexpected error.'); }
    finally { if (active()) setBusy(false); }
  };
  const disconnect = () => {
    generation.current++; session.current = null;
    setKey(''); setAlbums([]); setPhotos([]); setSelected(null); setImage(null);
    setNextPage(null); setBusy(false); setError(''); setPhotoName(''); setScreen('setup');
  };
  const back = () => {
    generation.current++; setBusy(false); setError('');
    if (screen === 'preview') {setImage(null); setPhotoName(''); setScreen('photos');}
    else if (screen === 'photos') {setPhotos([]); setSelected(null); setNextPage(null); setScreen('albums');}
    else if (screen === 'albums') disconnect();
    else {setKey(''); return false;}
    return true;
  };
  React.useEffect(() => {
    const subscription = BackHandler.addEventListener('hardwareBackPress', back);
    return () => subscription.remove();
  }, [screen]);
  const connect = (demo = false) => run(async active => {
    if (!demo && !LIVE_CONNECTIONS_ENABLED) throw new ImmichError('unsupported');
    const client = demo ? new ImmichClient('https://demo.invalid', 'demo-only', demoFetch) : new ImmichClient(server, key);
    const major = await client.version();
    const items = await client.albums();
    if (!active()) return;
    session.current = {client, major}; setKey(''); setAlbums(items); setScreen('albums');
  });
  const openAlbum = (a: Album) => run(async active => {
    const s = session.current;
    if (!s) return;
    const result = await s.client.albumPhotos(a.id, s.major);
    if (!active()) return;
    setSelected(a); setPhotos(result.photos); setNextPage(result.nextPage); setScreen('photos');
  });
  const loadMore = () => run(async active => {
    const s = session.current;
    if (!s || !selected || nextPage === null) return;
    const result = await s.client.albumPhotos(selected.id, s.major, nextPage);
    if (!active()) return;
    setPhotos(previous => [...new Map([...previous, ...result.photos].map(p => [p.id, p])).values()]);
    setNextPage(result.nextPage);
  });
  const openPhoto = (p: Photo) => run(async active => {
    const s = session.current;
    if (!s) return;
    const uri = await s.client.preview(p.id);
    if (!active()) return;
    setImage(uri); setPhotoName(p.originalFileName); setScreen('preview');
  });

  return <View style={styles.root}>
    <View style={styles.header}>
      <Text style={styles.title}>Immich Vega TV</Text>
      {screen !== 'setup' && <Action label="Back" onPress={back}/>}
    </View>
    {busy && <ActivityIndicator accessibilityLabel="Loading" color="#93c5fd"/>}
    {!!error && <Text accessibilityRole="alert" style={styles.error}>{error}</Text>}
    {screen === 'setup' && <View style={styles.setup}>
      <Text style={styles.heading}>Welcome to Immich Vega TV</Text>
      <Text style={styles.body}>Try the offline demo with three synthetic images. No account or network is needed.</Text>
      <Action label="Open offline demo" first onPress={() => connect(true)} disabled={busy}/>
      {!LIVE_CONNECTIONS_ENABLED && <Text style={styles.body}>Live server login is disabled until Vega networking security has been verified.</Text>}
      {LIVE_CONNECTIONS_ENABLED && <>
      <Text style={styles.body}>HTTPS only in this prototype. Your API key stays in memory until you disconnect.</Text>
      <TextInput accessibilityLabel="Server URL" autoCapitalize="none" autoCorrect={false}
        keyboardType="url" placeholder="https://photos.example.com" placeholderTextColor="#a0a9ba"
        value={server} onChangeText={setServer} editable={!busy} style={styles.input}/>
      <TextInput accessibilityLabel="API key" autoCapitalize="none" autoCorrect={false}
        secureTextEntry placeholder="Read-only API key" placeholderTextColor="#a0a9ba"
        value={key} onChangeText={setKey} editable={!busy} style={styles.input}/>
      <Action label="Connect" onPress={() => connect()} disabled={busy || !server.trim() || !key.trim()}/>
      </>}
    </View>}
    {screen === 'albums' && <ScrollView>
      <Text style={styles.heading}>Albums</Text>
      {!albums.length && <Text style={styles.body}>No albums found.</Text>}
      {albums.map((a, i) => <Action key={a.id} label={a.albumName + ' · ' + a.assetCount}
        onPress={() => openAlbum(a)} first={i === 0} disabled={busy}/>)}
      <Action label="Disconnect" onPress={disconnect}/>
    </ScrollView>}
    {screen === 'photos' && <ScrollView>
      <Text style={styles.heading}>{selected?.albumName}</Text>
      {!photos.length && <Text style={styles.body}>No photos on this page.</Text>}
      {photos.map((p, i) => <Action key={p.id} label={p.originalFileName}
        onPress={() => openPhoto(p)} first={i === 0} disabled={busy}/>)}
      {nextPage !== null && <Action label="Load more" onPress={loadMore} disabled={busy}/>}
    </ScrollView>}
    {screen === 'preview' && <View style={styles.viewer}>
      {!!image && <Image accessibilityLabel="Photo preview" source={{uri: image}} resizeMode="contain"
        onError={() => setError('Could not render the photo preview.')} style={styles.image}/>}
      <Text style={styles.body}>{photoName} · thumbnail preview</Text>
      <Action label="Return to album" first onPress={back}/>
    </View>}
  </View>;
}
const styles = StyleSheet.create({
  root: {flex: 1, backgroundColor: '#0d1320', padding: 48},
  header: {flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16},
  title: {fontSize: 32, color: '#ffffff', fontWeight: '700'},
  heading: {fontSize: 26, color: '#ffffff', marginVertical: 12},
  body: {fontSize: 18, color: '#d1d9e8', marginBottom: 12},
  error: {fontSize: 18, color: '#fca5a5', marginVertical: 8},
  setup: {maxWidth: 760},
  input: {color: '#ffffff', fontSize: 22, backgroundColor: '#202c40', padding: 16, marginBottom: 12, borderRadius: 8},
  button: {backgroundColor: '#233249', borderColor: 'transparent', borderWidth: 3, borderRadius: 8, padding: 12, marginBottom: 8},
  focus: {borderColor: '#93c5fd', backgroundColor: '#334d70'},
  disabled: {opacity: 0.5},
  buttonText: {color: '#ffffff', fontSize: 21},
  viewer: {flex: 1, alignItems: 'center'},
  image: {flex: 1, width: '100%', minHeight: 180},
});
