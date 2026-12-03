// SPDX-License-Identifier: GPL-3.0-only
// Evaluation only. The native implementation permits only the synthetic fixture.
import type {KeplerTurboModule} from '@amazon-devices/keplerscript-turbomodule-api';
import {TurboModuleRegistry} from '@amazon-devices/keplerscript-turbomodule-api';
export interface ImmichTransportProbe extends KeplerTurboModule {
  resolverVersion: () => string;
  syntheticEnvelope: () => string;
  openSession: (origin:string,apiPrefix:string,key:string) => string;
  startRequest: (token:string,id:string,path:string,method:string,body:string,maxBytes:number) => string;
  takeRequest: (token:string,id:string) => string;
  takeImageBody: (token:string,id:string) => string;
  cancel: (token:string,id:string) => boolean;
  closeSession: (token:string) => boolean;
}
export default TurboModuleRegistry.getEnforcing<ImmichTransportProbe>('ImmichTransportProbe');
