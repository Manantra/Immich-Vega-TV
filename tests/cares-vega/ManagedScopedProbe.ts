// SPDX-License-Identifier: GPL-3.0-only
// Synthetic diagnostic only; not the production JS session adapter.
import type {KeplerTurboModule} from '@amazon-devices/keplerscript-turbomodule-api';
import {TurboModuleRegistry} from '@amazon-devices/keplerscript-turbomodule-api';
export interface ImmichTransportProbe extends KeplerTurboModule {
  resolverVersion: () => string;
  openSession: (origin:string,apiPrefix:string,key:string,scope:string) => string;
  switchScope: (token:string,scope:string) => boolean;
  startRequest: (token:string,id:string,path:string,method:string,body:string,maxBytes:number) => string;
  takeRequest: (token:string,id:string) => string;
  releaseImage: (token:string,id:string) => boolean;
  cancel: (token:string,id:string) => boolean;
  closeSession: (token:string) => boolean;
}
export default TurboModuleRegistry.getEnforcing<ImmichTransportProbe>('ImmichTransportProbe');
