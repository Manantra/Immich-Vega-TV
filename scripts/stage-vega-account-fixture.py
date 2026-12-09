#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Stage a new offline-only diagnostic module; do not build, install or run it."""
import json
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
LOCAL=ROOT/'.vega-local'
SOURCE=LOCAL/'CaresManagedScopedTransportProbe'
TARGET=LOCAL/'CaresManagedAccountFixtureTransportProbe'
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
    codegen=SOURCE/'node_modules/.bin/keplerscript-turbomodule-api'
    if not codegen.is_file():
        raise ValueError('Existing SDK codegen not available')
    shutil.copytree(SOURCE,TARGET,ignore=shutil.ignore_patterns(
        'build','dist','node_modules','CMakeUserPresets.json','buildinfo.json',
        '*.tgz','test','generated'))
    pkg['version']='0.0.24'
    (TARGET/'package.json').write_text(json.dumps(pkg,indent=2)+'\n')
    lock=json.loads((TARGET/'package-lock.json').read_text())
    lock['version']=pkg['version']
    lock['packages']['']['version']=pkg['version']
    (TARGET/'package-lock.json').write_text(json.dumps(lock,indent=2)+'\n')
    shutil.copyfile(CANDIDATE/'ManagedAccountFixtureProbe.ts',TARGET/'src/turbo-modules/ImmichTransportProbe.ts')
    subprocess.run([str(codegen),'codegen','src/turbo-modules/ImmichTransportProbe.ts',
                    '-o','kepler/turbo-modules/','--new','-s','ImmichTransportProbeTurboModule'],
                   cwd=TARGET,check=True,timeout=60)
    native=TARGET/'kepler/turbo-modules'
    for name in ('AccountReplacementFixture.h','RecoveryFixture.h'):
        shutil.copyfile(CANDIDATE/name,native/name)
    for suffix in ('.h','.cpp'):
        shutil.copyfile(CANDIDATE/('ManagedAccountFixtureProbe'+suffix),native/('ImmichTransportProbe'+suffix))
        backup=native/('ImmichTransportProbe'+suffix+'.bak')
        if backup.exists():
            backup.unlink()
    spec=(native/'generated/ImmichTransportProbeSpec.h').read_text()
    if 'virtual std::string accountReplacementFixture() = 0;' not in spec or 'openSession(' in spec:
        raise ValueError('Unexpected generated interface')
    print('Staged offline-only module; SDK codegen passed:',TARGET.name)


if __name__=='__main__':
    main()
