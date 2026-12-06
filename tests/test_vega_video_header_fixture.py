#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import http.client
from pathlib import Path
import ssl
import subprocess
import tempfile
import threading
import unittest
from vega_video_header_fixture import make_server, KEYS
from verify_vega_video_header_fixture import verify


class FixtureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        d = Path(cls.directory.name)
        cls.cert, key = d/'cert.pem', d/'key.pem'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                        '-subj','/CN=fixture.invalid','-addext','subjectAltName=IP:127.0.0.1',
                        '-keyout',str(key),'-out',str(cls.cert)],check=True,capture_output=True)
        cls.events = []
        cls.media = bytes(range(256))*4
        cls.server = make_server(0,'primary',cls.media,cls.events.append,cls.cert,key)
        cls.addClassCleanup(cls.server.server_close)
        thread = threading.Thread(target=cls.server.serve_forever,daemon=True); thread.start()
        cls.addClassCleanup(cls.server.shutdown)
        cls.port = cls.server.server_port
        cls.context = ssl.create_default_context(cafile=str(cls.cert))

    def call(self,path,headers=None,method='GET',context=None,host='127.0.0.1'):
        con=http.client.HTTPSConnection(host,self.port,timeout=3,context=context or self.context)
        try:
            con.request(method,path,headers=headers or {})
            r=con.getresponse(); return r.status,dict(r.getheaders()),r.read()
        finally:
            con.close()

    def test_ranges_and_head(self):
        h={'x-api-key':KEYS['a']}
        for request, expected, content_range in [('bytes=128-255',self.media[128:256],'bytes 128-255/1024'),
                  ('bytes=1000-',self.media[1000:],'bytes 1000-1023/1024'),('bytes=-16',self.media[-16:],'bytes 1008-1023/1024')]:
            code,headers,data=self.call('/a.mp4',{**h,'Range':request})
            self.assertEqual((code,data,headers['Content-Range']),(206,expected,content_range))
        for invalid in ['bytes=1024-', 'bytes=10-2','bytes=0-1,5-8','bytes=-0']:
            self.assertEqual(self.call('/a.mp4',{**h,'Range':invalid})[0],416)
        code,headers,data=self.call('/a.mp4',h,'HEAD')
        self.assertEqual((code,headers['Content-Length'],data),(200,'1024',b''))
        self.assertEqual(self.call('/a.mp4',h)[2],self.media)

    def test_auth_and_redacted_logging(self):
        for h in [{},{'x-api-key':'do-not-log-this'},{'x-api-key':KEYS['b']},
                  {'x-api-key':KEYS['a'],'Cookie':'private'},{'x-api-key':KEYS['a'],'Authorization':'private'}]:
            self.assertEqual(self.call('/a.mp4',h)[0],403)
        self.assertEqual(self.call('/b.mp4',{'x-api-key':KEYS['b']})[0],200)
        self.assertEqual(self.call('/sink',{'x-api-key':KEYS['a']})[0],403)
        self.assertEqual(self.call('/unexpected?secret=private')[0],403)
        log=str(self.events)
        for secret in [*KEYS.values(),'do-not-log-this','secret=private']:
            self.assertNotIn(secret,log)

    def test_redirect_targets_and_tls(self):
        for path,loc in [('/same','https://127.0.0.1:18786/sink'),('/cross','https://127.0.0.1:18787/sink'),('/downgrade','http://127.0.0.1:18788/sink')]:
            code,headers,body=self.call(path,{'x-api-key':KEYS['a']})
            self.assertEqual((code,headers['Location'],body),(302,loc,b''))
        count=len(self.events)
        with self.assertRaises(ssl.SSLCertVerificationError):
            self.call('/a.mp4',context=ssl.create_default_context())
        with self.assertRaises(ssl.SSLCertVerificationError):
            self.call('/a.mp4',host='localhost')
        self.assertEqual(len(self.events),count)


class ObservationGateTest(unittest.TestCase):
    def test_strict_controls(self):
        positive = ['START','METADATA','PROGRESSED','SEEKED','CLOSED','OBSERVATION_COMPLETE']
        negative = ['START','PLAYER_ERROR','CLOSED','OBSERVATION_COMPLETE']
        event = dict(origin='primary',route='/a.mp4',method='GET',key_class='a',range_class='bounded',
                     cookie_present=False,authorization_present=False,status=206)
        self.assertEqual(verify('a',[event],positive),1)
        for change in (dict(origin='secondary'),dict(route='/sink'),dict(key_class='b'),dict(status=200),
                       dict(cookie_present=True),dict(authorization_present=True),dict(range_class='none'),
                       dict(method='HEAD')):
            with self.assertRaises(ValueError):
                verify('a',[dict(event,**change)],positive)
        for markers in (positive[:-1],positive+['CLEANUP_FAILED'],positive[:4]+['CLOSED_SYNC']+positive[5:]):
            with self.assertRaises(ValueError):verify('a',[event],markers)
        for case in ('same','cross','downgrade'):
            redirect=dict(event,route='/'+case,status=302)
            self.assertEqual(verify(case,[redirect],negative),1)
            for origin in ('primary','secondary','plain'):
                for key in ('missing','a'):
                    with self.assertRaises(ValueError):verify(case,[redirect,dict(event,origin=origin,route='/sink',key_class=key,status=403)],negative)
            with self.assertRaises(ValueError):verify(case,[],negative)


if __name__ == '__main__':
    unittest.main()
