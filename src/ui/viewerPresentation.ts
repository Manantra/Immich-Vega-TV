// SPDX-License-Identifier: GPL-3.0-only
// Presentation-only state. It does not own images or control slide timing.
export type ViewerPresentationEvent = 'enter' | 'reveal' | 'leave' | 'background' | 'failed';
export function viewerPresentation(fullscreen: boolean, event: ViewerPresentationEvent,
  canEnter = false): boolean {
  if (event === 'enter') return fullscreen || canEnter;
  return false;
}
