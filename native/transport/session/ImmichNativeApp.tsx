// SPDX-License-Identifier: GPL-3.0-only
// Staged legacy native library remains available for isolated diagnostics.
// The main UI now requires scoped file ownership; the old response-body
// factory cannot satisfy that contract. No live factory until the reviewed
// production scoped module is available and the release gate is cleared.
import React from 'react';
import ImmichApp from './ImmichApp';

export default function ImmichNativeApp() {
  return <ImmichApp/>;
}
