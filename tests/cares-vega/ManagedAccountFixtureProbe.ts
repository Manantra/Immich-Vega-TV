// SPDX-License-Identifier: GPL-3.0-only
// Offline fixture only: no caller-supplied keys, origins or file paths.
import type {KeplerTurboModule} from '@amazon-devices/keplerscript-turbomodule-api';
import {TurboModuleRegistry} from '@amazon-devices/keplerscript-turbomodule-api';
export interface ImmichTransportProbe extends KeplerTurboModule {
  accountReplacementFixture: () => string;
}
export default TurboModuleRegistry.getEnforcing<ImmichTransportProbe>('ImmichTransportProbe');
