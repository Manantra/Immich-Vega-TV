// SPDX-License-Identifier: GPL-3.0-only
import type {KeplerTurboModule} from '@amazon-devices/keplerscript-turbomodule-api';
import {TurboModuleRegistry} from '@amazon-devices/keplerscript-turbomodule-api';

// Diagnostic-only: fixed synthetic endpoints, no production URLs or keys.
export interface ImmichTransportProbe extends KeplerTurboModule {
  runProbe: (id: string, scenario: string) => Promise<string>;
  requestFixture: (id: string, origin: string, path: string, method: string,
    key: string, body: string, maxBytes: number) => Promise<string>;
  cancelProbe: (id: string) => boolean;
}
export default TurboModuleRegistry.getEnforcing<ImmichTransportProbe>('ImmichTransportProbe');
