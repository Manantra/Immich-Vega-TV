// SPDX-License-Identifier: GPL-3.0-only
// A deliberately small design system. No renderer or transport settings.
export const tvColors = {
  background: '#0B1018',
  surface: '#161F2C',
  elevated: '#202D3E',
  border: '#35465A',
  text: '#F3F7FC',
  muted: '#BBC9D9',
  accent: '#99E6D8',
  accentSurface: '#173A39',
  focus: '#B9F7E9',
  focusSurface: '#284B50',
  error: '#FFB7B7',
  imageWell: '#080D13',
} as const;

export function tvLayout(width: number, height: number) {
  const w = Number.isFinite(width) && width > 0 ? Math.max(320, Math.floor(width)) : 960;
  const h = Number.isFinite(height) && height > 0 ? Math.floor(height) : 540;
  const compact = w < 1100 || h < 620;
  const gutter = w >= 1500 ? 52 : w >= 1000 ? 40 : w >= 720 ? 32 : 20;
  const gap = compact ? 10 : 14;
  const columns = w < 720 ? 2 : 4;
  const tileWidth = Math.floor((w - 2*gutter - (columns-1)*gap) / columns);
  // Keep the toolbar outside the scrolling region at normal TV sizes.
  // Very small windows retain the fully scrolling layout so controls cannot
  // consume the entire viewport.
  const pinBrowseControls = w >= 900 && h >= 480;
  // The setup title and step stay visible while the form scrolls. Leave
  // the entire form scrollable on unusually small screens.
  const pinSetupHeader = w >= 900 && h >= 480;
  return {compact, gutter, gap, columns, tileWidth, showArtwork: w >= 900 && h >= 450, pinBrowseControls, pinSetupHeader};
}
