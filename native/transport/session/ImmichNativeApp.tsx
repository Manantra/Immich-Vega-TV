// SPDX-License-Identifier: GPL-3.0-only
// Copied only into explicitly staged native-session builds.
import React from 'react';
import ImmichApp from './ImmichApp';
import {createNativeSession} from './immich/nativeSession';
import type {OpenNativeConnection} from './ImmichApp';

const openNative: OpenNativeConnection = (server, key) => {
  // Avoid loading the module during startup. The main app still gates live login.
  const {ImmichTransport} = require('@amazon-devices/immichtransport') as typeof import('@amazon-devices/immichtransport');
  return createNativeSession(server, key, ImmichTransport);
};
export default function ImmichNativeApp() {
  return <ImmichApp openNative={openNative}/>;
}
