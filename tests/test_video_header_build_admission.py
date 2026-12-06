#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import copy
import importlib.util
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('identity', ROOT/'scripts/check-video-header-manifest.py')
identity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(identity)


class BuildAdmissionTest(unittest.TestCase):
    def test_exact_package_and_single_component(self):
        valid = {'package': {'id': identity.PACKAGE_ID}, 'components': {'interactive': [{'id': identity.PACKAGE_ID+'.main'}]}}
        self.assertEqual(identity.verify(valid), identity.PACKAGE_ID+'.main')
        for package in ('com.manantra.immichvegatv','com.manantra.immichvegatv.videoheaderfixture'):
            bad=copy.deepcopy(valid); bad['package']['id']=package
            with self.assertRaises(ValueError): identity.verify(bad)
        for components in ([], [{'id':'com.manantra.immichvegatv.main'}], valid['components']['interactive']*2):
            bad=copy.deepcopy(valid); bad['components']['interactive']=components
            with self.assertRaises(ValueError): identity.verify(bad)

    def test_local_execution_refused_before_build(self):
        env = {k:v for k,v in os.environ.items() if not k.startswith(('GITHUB_', 'RUNNER_', 'VIDEO_HEADER_','VEGA_SDK_','SKIP_VVD_'))}
        p=subprocess.run(['bash', str(ROOT/'scripts/build-video-header-diagnostic.sh')],env=env,capture_output=True,text=True,timeout=5)
        self.assertNotEqual(p.returncode,0)
        self.assertIn('Refusing: requires approved disposable diagnostic build.',p.stderr)


if __name__ == '__main__':
    unittest.main()
