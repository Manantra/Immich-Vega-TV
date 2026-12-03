// SPDX-License-Identifier: GPL-3.0-only
import type {KeplerTurboModule} from '@amazon-devices/keplerscript-turbomodule-api';
import {TurboModuleRegistry} from '@amazon-devices/keplerscript-turbomodule-api';

export interface ImmichTransport extends KeplerTurboModule {
  openSession: (origin: string, apiPrefix: string, key: string) => string;
  request: (session: string, id: string, relative: string, method: string,
    body: string, maxBytes: number) => Promise<string>;
  cancel: (session: string, id: string) => boolean;
  closeSession: (session: string) => boolean;
}
export default TurboModuleRegistry.getEnforcing<ImmichTransport>('ImmichTransport');
