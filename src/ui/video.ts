// SPDX-License-Identifier: GPL-3.0-only
export const DEMO_VIDEO_URI = 'file:///pkg/assets/immich-demo.mp4';
export function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return '--:--';
  const n = Math.floor(seconds);
  const two = (x:number) => String(x).padStart(2,'0');
  return n >= 3600 ? Math.floor(n/3600)+':'+two(Math.floor(n/60)%60)+':'+two(n%60)
    : two(Math.floor(n/60))+':'+two(n%60);
}
export function seekTarget(current: number, duration: number, delta: number): number | null {
  if (![current,duration,delta].every(Number.isFinite) || duration <= 0 || current < 0) return null;
  return Math.max(0, Math.min(duration,current+delta));
}
export function demoVideoSource(demoSession: boolean, videoId: string, demoId: string): string | null {
  // Do not hand a private URL or credentials to an unverified native player.
  return demoSession && videoId === demoId ? DEMO_VIDEO_URI : null;
}

// The private playback gate is closed. Even metadata browsing stays demo-only
// until the shipped product scope and native playback are approved.
export function mayBrowseVideos(demoSession:boolean):boolean {
  return demoSession===true;
}
