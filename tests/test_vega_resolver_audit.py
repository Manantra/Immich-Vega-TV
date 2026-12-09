# SPDX-License-Identifier: GPL-3.0-only
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "resolver_audit", Path(__file__).resolve().parents[1] / "scripts/audit-vega-resolver.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def evidence(threaded, ares):
    cache = f"ENABLE_THREADED_RESOLVER:BOOL={'ON' if threaded else 'OFF'}\nENABLE_ARES:BOOL={'ON' if ares else 'OFF'}\n"
    config = "\n".join(f"#define {name} 1" if flag else f"/* #undef {name} */"
                       for name, flag in (("USE_RESOLV_THREADED", threaded), ("USE_RESOLV_ARES", ares)))
    return cache, config

class AuditTest(unittest.TestCase):
    def test_three_backends(self):
        for threaded, ares, name in ((True,False,"threaded"), (False,True,"c-ares"), (False,False,"synchronous")):
            self.assertEqual(module.resolver(*evidence(threaded, ares)), name)

    def test_conflicting_backends_rejected(self):
        with self.assertRaises(ValueError):
            module.resolver(*evidence(True, True))

    def test_cache_header_mismatch_rejected(self):
        cache, _ = evidence(True, False)
        _, config = evidence(False, True)
        with self.assertRaises(ValueError):
            module.resolver(cache, config)

    def test_missing_duplicate_evidence_rejected(self):
        cache, config = evidence(True, False)
        for args in (("", config), (cache, ""), (cache+cache, config), (cache, config+"\n"+config)):
            with self.assertRaises(ValueError):
                module.resolver(*args)

    def test_versioned_elf_and_archive_symbols(self):
        self.assertEqual(module.symbols("                 U getaddrinfo@GLIBC_2.17\n00000000 T Curl_thrdpool_destroy\nmember.o:\n"),
                         {"getaddrinfo", "Curl_thrdpool_destroy"})

if __name__ == "__main__":
    unittest.main()
