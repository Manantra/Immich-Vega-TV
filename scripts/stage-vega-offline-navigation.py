#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Stage sources for an isolated offline native diagnostic; no build/install/run."""
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]
LOCAL=ROOT/'.vega-local'
SOURCE=LOCAL/'CaresManagedScopedTransportProbe'
TARGET=LOCAL/'CaresOfflineNavigationAuditTransportProbe'
CANDIDATE=ROOT/'tests/cares-vega'


def main():
    if TARGET.exists():
        raise ValueError('Require a fresh diagnostic directory')
    pkg=json.loads((SOURCE/'package.json').read_text())
    if (pkg['name'],pkg['version'])!=('@amazon-devices/immichtransportprobe','0.0.23'):
        raise ValueError('Unexpected scoped diagnostic base')
    native=SOURCE/'kepler/turbo-modules'
    for name in ('ScopedImageSession.h','GalleryPageBudget.h','GalleryPrivatePage.h',
                 'RecoverablePrivateImages.h','ImageRecoveryRoot.h','PrivateImages.h',
                 'ManagedSession.h','ManagedWorker.h'):
        if (native/name).read_bytes()!=(CANDIDATE/name).read_bytes():
            raise ValueError('Candidate source mismatch: '+name)
    for name in ('Session.cpp','Session.h'):
        if (SOURCE/'diagnostic-transport'/name).read_bytes()!=(ROOT/'native/transport/session'/name).read_bytes():
            raise ValueError('Session source mismatch: '+name)
    if (SOURCE/'src/turbo-modules/ImmichTransportProbe.ts').read_bytes()!=(CANDIDATE/'ManagedScopedProbe.ts').read_bytes():
        raise ValueError('Unexpected scoped interface')
    for suffix in ('.h','.cpp'):
        if (native/('ImmichTransportProbe'+suffix)).read_bytes()!=(CANDIDATE/('ManagedScopedProbe'+suffix)).read_bytes():
            raise ValueError('Unexpected scoped adapter source')
    spec=(native/'generated/ImmichTransportProbeSpec.h').read_text()
    for name in ('resolverVersion','openSession','switchScope','startRequest','takeRequest','releaseImage','cancel','closeSession'):
        if name+'(' not in spec:
            raise ValueError('Generated interface mismatch: '+name)
    shutil.copytree(SOURCE,TARGET,ignore=shutil.ignore_patterns(
        'build','dist','node_modules','CMakeUserPresets.json','buildinfo.json','*.tgz','*.bak'))
    pkg['version']='0.0.26'
    (TARGET/'package.json').write_text(json.dumps(pkg,indent=2)+'\n')
    lock=json.loads((TARGET/'package-lock.json').read_text())
    lock['version']=pkg['version']
    lock['packages']['']['version']=pkg['version']
    (TARGET/'package-lock.json').write_text(json.dumps(lock,indent=2)+'\n')
    native=TARGET/'kepler/turbo-modules'
    for name in ('OfflineNavigationFixture.h','IssuedImageAudit.h'):
        shutil.copyfile(CANDIDATE/name,native/name)
    for suffix in ('.h','.cpp'):
        shutil.copyfile(CANDIDATE/('ManagedOfflineNavigationProbe'+suffix),native/('ImmichTransportProbe'+suffix))
    print('Staged offline navigation sources:',TARGET.name)


if __name__=='__main__':
    main()
