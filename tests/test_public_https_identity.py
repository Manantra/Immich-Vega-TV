# SPDX-License-Identifier: GPL-3.0-only
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location("identity",Path(__file__).resolve().parents[1]/"scripts/check-public-https-identity.py")
identity=importlib.util.module_from_spec(spec);spec.loader.exec_module(identity)
OPENSSL=os.environ.get("IMMICH_TEST_OPENSSL","openssl")

class IdentityTest(unittest.TestCase):
    def test_hostname(self):
        self.assertEqual(identity.hostname("photos.valid-domain.de"),"photos.valid-domain.de")
        for value in ("localhost","127.0.0.1","[::1]","*.valid-domain.de","photos.example.com",
                      "a.test","a.local","a.internal","a.invalid","a.onion","a.123",
                      "https://a.de","a.de:443","a.de.","a..de","A.de","-a.de","a-.de","a_de.de"):
            with self.subTest(value=value),self.assertRaises(ValueError):identity.hostname(value)

    def test_pem_and_file_admission(self):
        data=b"-----BEGIN CERTIFICATE-----\nYWJj\n-----END CERTIFICATE-----\n"
        self.assertEqual(identity.certificate_only(data,True),data)
        for bad in (b"",data+b"PRIVATE KEY",data*2,b"garbage"+data):
            with self.assertRaises(ValueError):identity.certificate_only(bad,True)
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);file=tmp/"cert.pem";file.write_bytes(data)
            self.assertEqual(identity.read_regular(file,1024),data)
            with self.assertRaises(ValueError):identity.read_regular(file,4)
            link=tmp/"link";link.symlink_to(file)
            with self.assertRaises(OSError):identity.read_regular(link,1024)
            fifo=tmp/"fifo";os.mkfifo(fifo)
            with self.assertRaises(ValueError):identity.read_regular(fifo,1024)

    def test_pin_mismatch_stops_before_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"ca.pem";file.write_bytes(b"not the pinned bundle")
            with patch.object(identity,"verify_chain") as verify:
                with self.assertRaisesRegex(ValueError,"SHA256"):
                    identity.check("photos.valid-domain.de",file,file)
                verify.assert_not_called()

    def test_real_chain_and_hostname(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp)
            def run(*args):
                subprocess.run([OPENSSL,*args],cwd=tmp,check=True,capture_output=True,timeout=15)
            run("req","-x509","-newkey","rsa:2048","-nodes","-days","3","-subj","/CN=Temporary Root",
                "-addext","basicConstraints=critical,CA:TRUE","-addext","keyUsage=critical,keyCertSign,cRLSign",
                "-keyout","root.key","-out","root.pem")
            run("req","-new","-newkey","rsa:2048","-nodes","-subj","/CN=photos.fixture.invalid",
                "-keyout","leaf.key","-out","leaf.csr")
            (tmp/"leaf.ext").write_text("basicConstraints=critical,CA:FALSE\nkeyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:photos.fixture.invalid\n")
            run("x509","-req","-in","leaf.csr","-CA","root.pem","-CAkey","root.key","-CAcreateserial",
                "-days","2","-extfile","leaf.ext","-out","leaf.pem")
            ca=(tmp/"root.pem").read_bytes();leaf=(tmp/"leaf.pem").read_bytes()
            # Test only the chain function using a temporary local trust anchor.
            # The public CLI has no trust-anchor bypass.
            identity.verify_chain(OPENSSL,"photos.fixture.invalid",ca,leaf)
            for host,trust,now in (("other.fixture.invalid",ca,None),
                                   ("photos.fixture.invalid",leaf,None),
                                   ("photos.fixture.invalid",ca,int(time.time())+3*86400)):
                with self.assertRaises(ValueError):
                    identity.verify_chain(OPENSSL,host,trust,leaf,now=now)

if __name__=="__main__":unittest.main()
