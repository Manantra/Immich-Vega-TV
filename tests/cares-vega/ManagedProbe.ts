// SPDX-License-Identifier: GPL-3.0-only
// Test-only synchronous methods; the owned worker never calls into JS.
import type {KeplerTurboModule} from '@amazon-devices/keplerscript-turbomodule-api';
import {TurboModuleRegistry} from '@amazon-devices/keplerscript-turbomodule-api';
export interface ImmichTransportProbe extends KeplerTurboModule {
  resolverVersion: () => string;
  startProbe: (id: string) => boolean;
  takeProbe: (id: string) => string;
  destroyProbe: (id: string) => string;
}
export default TurboModuleRegistry.getEnforcing<ImmichTransportProbe>('ImmichTransportProbe');
