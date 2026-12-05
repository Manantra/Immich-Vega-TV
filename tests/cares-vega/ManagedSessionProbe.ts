// SPDX-License-Identifier: GPL-3.0-only
// Disposable synthetic-session interface, not the production bridge.
import type {KeplerTurboModule} from '@amazon-devices/keplerscript-turbomodule-api';
import {TurboModuleRegistry} from '@amazon-devices/keplerscript-turbomodule-api';
export interface ImmichTransportProbe extends KeplerTurboModule {
  resolverVersion: () => string;
  openProbe: () => string;
  startProbe: (token:string,id:string,path:string) => string;
  takeProbe: (token:string,id:string) => string;
  cancelProbe: (token:string,id:string) => boolean;
  closeProbe: (token:string) => string;
}
export default TurboModuleRegistry.getEnforcing<ImmichTransportProbe>('ImmichTransportProbe');
