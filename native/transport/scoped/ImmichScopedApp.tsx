// SPDX-License-Identifier: GPL-3.0-only
// Only staged into the independently identified scoped candidate app.
// ImmichApp's explicit live gate remains closed.
import React from 'react';
import ImmichApp from './ImmichApp';
import type {OpenNativeConnection} from './ImmichApp';
import {createProductionScopedFileSession} from './immich/managedFileSession';

const openNative:OpenNativeConnection=(server,key)=>{
  const {ImmichScopedTransport}=require('@amazon-devices/immichscopedtransport') as typeof import('@amazon-devices/immichscopedtransport');
  return createProductionScopedFileSession(server,key,ImmichScopedTransport);
};
export default function ImmichScopedApp(){return <ImmichApp openNative={openNative}/>;}
