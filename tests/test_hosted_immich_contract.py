#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import contextlib
import copy
import http.client
import json
import os
from pathlib import Path
import struct
import tempfile
import sys
import unittest
from unittest.mock import patch, Mock
import uuid
import zlib

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"immich-hosted"))
import contract as c
import review_upstream as upstream
import validate_config as cfg
import startup_diagnostics as diag


class ContractTests(unittest.TestCase):
    def test_video_range_is_bounded_and_never_follows_redirects(self):
        asset=str(uuid.uuid4())
        def fixture(status=206,**changes):
            connection=Mock(); response=connection.getresponse.return_value
            response.status=status; response.read.return_value=b"x"*128
            headers={"Content-Type":"video/mp4","Content-Range":"bytes 0-127/1024","Content-Length":"128",**changes}
            response.getheader.side_effect=lambda name,default="":headers.get(name,default)
            return connection,response
        connection,response=fixture()
        with patch.object(http.client,"HTTPConnection",return_value=connection) as opener:
            self.assertEqual(c.video_range(asset,0,key="synthetic"),(1024,b"x"*128))
            opener.assert_called_once_with("127.0.0.1",18283,timeout=15)
            connection.request.assert_called_once_with("GET","/api/assets/"+asset+"/video/playback",headers={"Accept":"video/mp4","Accept-Encoding":"identity","Range":"bytes=0-127","x-api-key":"synthetic"})
            response.read.assert_called_once_with(129);connection.close.assert_called_once()
        for status,headers in [(200,{}),(302,{}),(206,{"Content-Range":"bytes 1-128/1024"}),(206,{"Content-Range":"bytes 0-127/127"}),(206,{"Content-Length":"129"}),(206,{"Content-Type":"text/html"}),(206,{"Content-Encoding":"gzip"})]:
            connection,response=fixture(status,**headers)
            with patch.object(http.client,"HTTPConnection",return_value=connection):
                with self.assertRaises(c.ContractError):c.video_range(asset,0,key="synthetic")
                response.read.assert_not_called();connection.close.assert_called_once()
        for size in (127,129):
            connection,response=fixture();response.read.return_value=b"x"*size
            with patch.object(http.client,"HTTPConnection",return_value=connection):
                with self.assertRaises(c.ContractError):c.video_range(asset,0)
        for status in (401,403):
            connection,response=fixture(status)
            with patch.object(http.client,"HTTPConnection",return_value=connection):
                self.assertIsNone(c.video_range(asset,0,denied_access=True));response.read.assert_not_called()
        connection,response=fixture(400,**{"Content-Type":"application/json"});response.read.return_value=b'{"message":"Not found or no asset.view access"}'
        with patch.object(http.client,"HTTPConnection",return_value=connection):
            self.assertIsNone(c.video_range(asset,0,key="synthetic",foreign=True));response.read.assert_called_once_with(4097)
            response.read.return_value=b'{"message":"other"}'
            with self.assertRaises(c.ContractError):c.video_range(asset,0,key="synthetic",foreign=True)
        for status in (200,206,302):
            connection,response=fixture(status)
            with patch.object(http.client,"HTTPConnection",return_value=connection):
                with self.assertRaises(c.ContractError):c.video_range(asset,0,denied_access=True)
                response.read.assert_not_called()
        with patch.object(http.client,"HTTPConnection") as opener:
            for start in (-1,True,256):
                with self.assertRaises(c.ContractError):c.video_range(asset,start)
            with self.assertRaises(c.ContractError):c.video_range(asset,0,key="bad\nkey")
            opener.assert_not_called()

    def test_video_range_replay_and_account_check_sequence(self):
        asset=str(uuid.uuid4()); first=(1024,b"a"*128); second=(1024,b"b"*128)
        with patch.object(c,"video_range",side_effect=[first,second,first,None,None,None,None]) as probe:
            c.check_video_ranges(asset,"own","limited","wrong","foreign")
            self.assertEqual([(x.args,x.kwargs) for x in probe.call_args_list],[
                ((asset,0),{"key":"own"}),((asset,128),{"key":"own"}),((asset,0),{"key":"own"}),
                ((asset,0),{"key":None,"denied_access":True}),((asset,0),{"key":"wrong","denied_access":True}),
                ((asset,0),{"key":"limited","denied_access":True}),((asset,0),{"key":"foreign","foreign":True})])
        for responses in ([first,second,(1024,b"c"*128)],[first,(2048,b"b"*128),first]):
            with patch.object(c,"video_range",side_effect=responses) as probe:
                with self.assertRaisesRegex(c.ContractError,"replay or length mismatch"):
                    c.check_video_ranges(asset,"own","limited","wrong","foreign")
                self.assertEqual(probe.call_count,3)

    def test_shared_album_grant_and_revocation_sequence(self):
        photos=[str(uuid.uuid4()) for _ in range(55)]
        shared,private,own,viewer,other_photo=[str(uuid.uuid4()) for _ in range(5)]
        second={"key":"second-key","album":own,"photo":other_photo}
        members=[photos[0],photos[1],photos[53]]
        route="/albums/"+shared
        results=[{"id":viewer,"isAdmin":False},{"id":shared},
                 [{"id":own}],{"id":shared,"shared":True,"albumUsers":[{"user":{"id":viewer},"role":"viewer"}]},
                 [{"id":own},{"id":shared}],{"id":shared,"assetCount":3,"shared":True},[{"id":own}]]
        with patch.object(c,"json_call",side_effect=results) as api, patch.object(c,"foreign_read_denied") as denied, patch.object(c,"foreign_filter_denied") as filters, patch.object(c,"search") as search, patch.object(c,"image_ready") as ready, patch.object(c,"denied") as mutation, patch.object(c,"request",return_value=(204,"",b"")) as revoke, patch.object(c,"shared_client_contract") as client:
            c.check_shared_album("owner-token","owner-key","viewer-token",second,private,photos)
            self.assertEqual(api.call_args_list[0].kwargs,{"token":"viewer-token"})
            self.assertEqual(api.call_args_list[1].kwargs["data"]["assetIds"],members)
            self.assertEqual(api.call_args_list[3].args,("PUT",route+"/users"))
            self.assertEqual(api.call_args_list[3].kwargs,{"token":"owner-token","data":{"albumUsers":[{"userId":viewer,"role":"viewer"}]}})
            self.assertEqual(denied.call_count,17)
            self.assertEqual(filters.call_count,3)
            self.assertEqual(ready.call_count,6)
            self.assertEqual([x.args[2] for x in search.call_args_list],[list(reversed(members)),[other_photo],[other_photo],list(reversed(members))])
            mutation.assert_called_once_with("PUT",route+"/user/"+viewer,key="second-key",data={"role":"editor"})
            revoke.assert_called_once_with("DELETE",route+"/user/"+viewer,token="owner-token")
            self.assertEqual([x.args for x in client.call_args_list],
                [(phase,second,shared,members,private,photos[3]) for phase in ("before","granted","revoked")])
        # A leaked album before authorization is not an acceptable baseline.
        with patch.object(c,"json_call",side_effect=results[:2]+[[{"id":own},{"id":shared}]]), patch.object(c,"request") as revoke:
            with self.assertRaisesRegex(c.ContractError,"shared album list mismatch"):
                c.check_shared_album("owner-token","owner-key","viewer-token",second,private,photos)
            revoke.assert_not_called()

    def test_shared_client_subprocess_admission_and_redaction(self):
        import subprocess
        key="synthetic-key-not-in-arguments"
        ids=[str(uuid.uuid4()) for _ in range(7)]
        second={"key":key,"album":ids[0],"photo":ids[1]}
        with patch.object(c.subprocess,"run",return_value=subprocess.CompletedProcess([],0,"PASS client shared album granted\n","not-for-output")) as child:
            c.shared_client_contract("granted",second,ids[2],ids[3:6],ids[6],"unshared")
            args,kwargs=child.call_args
            self.assertNotIn(key," ".join(args[0]))
            self.assertEqual(json.loads(kwargs["input"])["key"],key)
            self.assertTrue(kwargs["capture_output"])
            self.assertNotIn("env",kwargs)
        with patch.object(c.subprocess,"run",return_value=subprocess.CompletedProcess([],1,key,"FAIL shared client stage shared\n"+key)):
            with self.assertRaisesRegex(c.ContractError,"shared client integration failed at revoked/shared") as error:
                c.shared_client_contract("revoked",second,ids[2],ids[3:6],ids[6],"unshared")
            self.assertNotIn(key,str(error.exception))
        with patch.object(c.subprocess,"run") as child:
            with self.assertRaises(c.ContractError):
                c.shared_client_contract("other",second,ids[2],ids[3:6],ids[6],"unshared")
            child.assert_not_called()

    def test_partner_sharing_direction_timeline_and_revocation(self):
        photos=[str(uuid.uuid4()) for _ in range(55)]
        videos=[(str(uuid.uuid4()),1000) for _ in range(14)]
        private,owner,viewer,own,other_photo=[str(uuid.uuid4()) for _ in range(5)]
        second={"key":"second-key","album":own,"photo":other_photo}
        route="/partners/"+owner
        results=[{"id":owner,"isAdmin":False},{"id":viewer,"isAdmin":False},
                 {"id":viewer,"inTimeline":False},{"id":owner,"inTimeline":True},
                 {"id":owner,"inTimeline":False}]
        payload=(1024,b"x"*128)
        with patch.object(c,"json_call",side_effect=results) as api, patch.object(c,"search") as search, patch.object(c,"foreign_read_denied") as denied, patch.object(c,"foreign_filter_denied") as filters, patch.object(c,"image_ready") as ready, patch.object(c,"video_range",side_effect=[None,payload,payload,payload,payload,payload,payload,None,payload]) as ranges, patch.object(c,"denied") as mutation, patch.object(c,"request",return_value=(204,"",b"")) as revoke, patch.object(c,"partner_client_contract") as client:
            c.check_partner_sharing("owner-token","owner-key","viewer-token",second,private,photos,videos)
            self.assertEqual(api.call_args_list[2].kwargs,{"expected":201,"token":"owner-token","data":{"sharedWithId":viewer}})
            self.assertEqual(api.call_args_list[3].args,("PUT",route))
            self.assertEqual(api.call_args_list[3].kwargs,{"token":"viewer-token","data":{"inTimeline":True}})
            self.assertEqual(api.call_args_list[4].kwargs,{"token":"viewer-token","data":{"inTimeline":False}})
            all_photos=[other_photo,*reversed(photos[:53])]
            all_videos=[v[0] for v in reversed(videos[:13])]
            self.assertEqual([x.args[2] for x in search.call_args_list],
                [[other_photo],[],[other_photo],[],all_photos,all_videos,[other_photo],[],[other_photo],[]])
            self.assertEqual(denied.call_count,10)
            filters.assert_called_once_with("second-key","albumIds",private)
            self.assertEqual(ready.call_count,7)
            self.assertEqual(ranges.call_count,9)
            self.assertEqual(ranges.call_args_list[0].kwargs,{"key":"second-key","foreign":True})
            self.assertEqual(ranges.call_args_list[-2].kwargs,{"key":"second-key","foreign":True})
            mutation.assert_called_once_with("PUT",route,key="second-key",data={"inTimeline":False})
            revoke.assert_called_once_with("DELETE","/partners/"+viewer,token="owner-token")
            self.assertEqual([x.args for x in client.call_args_list],
                [(phase,second,private,photos,videos) for phase in ("before","granted","visible","hidden","revoked")])
        with patch.object(c,"json_call",side_effect=results[:2]+[{"id":viewer,"inTimeline":True}]), patch.object(c,"search"), patch.object(c,"foreign_read_denied"), patch.object(c,"video_range"), patch.object(c,"request") as revoke, patch.object(c,"partner_client_contract") as client:
            with self.assertRaisesRegex(c.ContractError,"partner creation mismatch"):
                c.check_partner_sharing("owner-token","owner-key","viewer-token",second,private,photos,videos)
            revoke.assert_not_called()
            client.assert_called_once_with("before",second,private,photos,videos)

    def test_partner_client_subprocess_admission_and_redaction(self):
        import subprocess
        key="synthetic-key-not-in-arguments"
        private,own,photo=[str(uuid.uuid4()) for _ in range(3)]
        photos=[str(uuid.uuid4()) for _ in range(55)]
        videos=[(str(uuid.uuid4()),1000) for _ in range(14)]
        second={"key":key,"album":own,"photo":photo}
        with patch.object(c.subprocess,"run",return_value=subprocess.CompletedProcess([],0,"PASS client partner visible\n","not-for-output")) as child:
            c.partner_client_contract("visible",second,private,photos,videos)
            args,kwargs=child.call_args
            self.assertNotIn(key," ".join(args[0]))
            data=json.loads(kwargs["input"])
            self.assertEqual(data,{"phase":"visible","key":key,"ownAlbum":own,"ownPhoto":photo,
                "privateAlbum":private,"archive":photos[53],"photos":photos[:53],
                "videos":[v[0] for v in videos[:13]]})
            self.assertTrue(kwargs["capture_output"])
            self.assertNotIn("env",kwargs)
        with patch.object(c.subprocess,"run",return_value=subprocess.CompletedProcess([],1,key,"FAIL partner client stage direct\n"+key)):
            with self.assertRaisesRegex(c.ContractError,"partner client integration failed at revoked/direct") as error:
                c.partner_client_contract("revoked",second,private,photos,videos)
            self.assertNotIn(key,str(error.exception))
        with patch.object(c.subprocess,"run") as child:
            with self.assertRaises(c.ContractError):
                c.partner_client_contract("other",second,private,photos,videos)
            child.assert_not_called()

    def test_session_exchange_uses_bounded_fixed_markers_and_private_pipe(self):
        import subprocess
        import time
        secret="synthetic-key-not-in-arguments"
        program=("import sys,json; "
                 "assert len(json.loads(sys.stdin.readline())['key'])==30; "
                 "print('PASS session baseline',flush=True); "
                 "assert sys.stdin.readline().strip()=='album-granted'; "
                 "print('PASS session album-granted',flush=True)")
        # Use a harmless local Python child, never the hosted Node harness.
        with subprocess.Popen([sys.executable,"-c",program],
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0) as child:
            deadline=time.monotonic()+5
            c.session_exchange(child,"baseline",deadline,{"key":secret})
            c.session_exchange(child,"album-granted",deadline)
            child.stdin.close()
            self.assertEqual(child.wait(timeout=5),0)
            self.assertEqual(child.stdout.read(1),b"")
        for program,expected in [
            ("import sys; sys.stdin.readline(); print('unexpected-secret',flush=True)","session marker mismatch"),
            ("import sys; sys.stdin.readline()","session exited"),
            ("import sys,time; sys.stdin.readline(); time.sleep(10)","session timeout"),
        ]:
            with subprocess.Popen([sys.executable,"-c",program],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL,bufsize=0) as child:
                try:
                    with self.assertRaisesRegex(c.ContractError,expected) as error:
                        c.session_exchange(child,"baseline",time.monotonic()+0.5,{"key":secret})
                    self.assertNotIn(secret,str(error.exception))
                    self.assertNotIn("unexpected-secret",str(error.exception))
                finally:
                    if child.poll() is None: child.kill()
                    child.wait(timeout=5)
        child=Mock()
        for phase,payload in [("invalid",None),("baseline",None),("baseline",{"key":"x"*8192}),("album-granted",{})]:
            with self.assertRaises(c.ContractError):
                c.session_exchange(child,phase,time.monotonic()+5,payload)
        child.stdin.write.assert_not_called()

    def test_same_client_session_mutations_and_failure_cleanup(self):
        owner,viewer,own,own_photo,album=[str(uuid.uuid4()) for _ in range(5)]
        photos=[str(uuid.uuid4()) for _ in range(55)]
        videos=[(str(uuid.uuid4()),1000) for _ in range(14)]
        second={"key":"synthetic-read-key","album":own,"photo":own_photo}
        rows=[{"id":owner},{"id":viewer},
              {"id":album,"albumUsers":[{"user":{"id":viewer},"role":"viewer"}]},
              {"id":viewer,"inTimeline":False},{"id":owner,"inTimeline":True},
              {"id":owner,"inTimeline":False}]
        child=Mock();child.wait.return_value=0;child.poll.return_value=0;child.stdout.read.return_value=b""
        with patch.object(c,"admitted",return_value=True), patch.object(c,"json_call",side_effect=rows) as api, patch.object(c,"request",return_value=(204,"",b"")) as revoke, patch.object(c.subprocess,"Popen",return_value=child) as start, patch.object(c,"session_exchange") as exchange:
            c.check_session_changes("owner-token","viewer-token",second,album,photos,videos)
            self.assertEqual([x.args[1] for x in exchange.call_args_list],list(c.SESSION_PHASES))
            self.assertEqual(exchange.call_args_list[0].args[3],{"key":second["key"],"album":album,
                "ownAlbum":own,"ownPhoto":own_photo,"photos":photos[:54],"videos":[v[0] for v in videos[:13]]})
            self.assertNotIn(second["key"]," ".join(start.call_args.args[0]))
            self.assertEqual(api.call_args_list[2].kwargs,{"token":"owner-token","data":{"albumUsers":[{"userId":viewer,"role":"viewer"}]}})
            self.assertEqual(api.call_args_list[3].kwargs,{"expected":201,"token":"owner-token","data":{"sharedWithId":viewer}})
            self.assertEqual([x.kwargs for x in api.call_args_list[4:]],[{"token":"viewer-token","data":{"inTimeline":True}},{"token":"viewer-token","data":{"inTimeline":False}}])
            self.assertEqual([x.args for x in revoke.call_args_list],[("DELETE","/albums/"+album+"/user/"+viewer),("DELETE","/partners/"+viewer)])
            self.assertTrue(all(x.kwargs=={"token":"owner-token"} for x in revoke.call_args_list))
            child.kill.assert_not_called()
        child=Mock();child.poll.return_value=None
        with patch.object(c,"admitted",return_value=True), patch.object(c,"json_call",side_effect=rows[:2]), patch.object(c.subprocess,"Popen",return_value=child), patch.object(c,"session_exchange",side_effect=c.ContractError("fixed failure")):
            with self.assertRaisesRegex(c.ContractError,"fixed failure"):
                c.check_session_changes("owner-token","viewer-token",second,album,photos,videos)
            child.kill.assert_called_once_with();child.wait.assert_called_once_with(timeout=5)
            child.stdin.close.assert_called_once_with();child.stdout.close.assert_called_once_with()
        with patch.object(c,"admitted",return_value=False), patch.object(c,"json_call") as api, patch.object(c.subprocess,"Popen") as start:
            with self.assertRaises(c.ContractError):
                c.check_session_changes("owner-token","viewer-token",second,album,photos,videos)
            api.assert_not_called();start.assert_not_called()

    def test_synthetic_png_and_multipart(self):
        images=[c.png(n) for n in range(1,56)]
        self.assertEqual(len(set(images)),55)
        for image in images:
            self.assertEqual(image[:8],b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II",image[16:24]),(96,64))
            size=struct.unpack(">I",image[33:37])[0]
            self.assertEqual(image[37:41],b"IDAT")
            self.assertEqual(len(zlib.decompress(image[41:41+size])),64*(1+96*3))
        body,kind=c.fixture_upload(1,"archive",True)
        self.assertIn(b'name="visibility"\r\n\r\narchive',body)
        self.assertIn(b'name="isFavorite"\r\n\r\ntrue',body)
        self.assertIn(images[0],body)
        self.assertIn(b"2025-02-24T12:00:00.000Z",c.fixture_upload(55)[0])
        self.assertTrue(body.endswith(("--"+kind.split("boundary=")[1]+"--\r\n").encode()))

    def test_synthetic_video_generation_and_metadata_contract(self):
        import subprocess
        calls=[]
        def fake_encoder(args,**kwargs):
            calls.append(args)
            if args[0]=="ffmpeg":
                Path(args[-1]).write_bytes(b"synthetic-video-unit-fixture")
                return subprocess.CompletedProcess(args,0,b"",b"")
            info={"streams":[{"codec_name":"h264","codec_type":"video","width":96,"height":64}],
                  "format":{"duration":"4.500000"}}
            return subprocess.CompletedProcess(args,0,json.dumps(info).encode(),b"")
        with patch.object(c.subprocess,"run",side_effect=fake_encoder):
            (body,mime),duration=c.video_fixture(14)
            self.assertEqual(duration,4500)
            self.assertIn(b'name="visibility"\r\n\r\nhidden',body)
            self.assertIn(b'name="duration"\r\n\r\n4500',body)
            self.assertIn(b'filename="synthetic-video-14.mp4"',body)
            self.assertIn(b"synthetic-video-unit-fixture",body)
            self.assertEqual(calls[0][calls[0].index("-frames:v")+1],"18")
            self.assertEqual(calls[0][calls[0].index("-threads")+1],"1")
            with self.assertRaises(c.ContractError):c.video_fixture(15)
            self.assertEqual(len(calls),2)
        asset=str(uuid.uuid4())
        responses=[{"id":asset,"type":"VIDEO","hasMetadata":False,"duration":None},
                   {"id":asset,"type":"VIDEO","hasMetadata":True,"duration":4500}]
        with patch.object(c,"json_call",side_effect=responses) as get, patch.object(c.time,"sleep"):
            c.video_metadata_ready("dummy",[(asset,4500)])
            self.assertEqual(get.call_count,2)
            self.assertEqual(get.call_args.args,("GET","/assets/"+asset))
        with patch.object(c,"json_call",return_value={**responses[1],"duration":1000}):
            with self.assertRaisesRegex(c.ContractError,"unexpected video duration"):
                c.video_metadata_ready("dummy",[(asset,4500)])

    @unittest.skipUnless(os.environ.get("IMMICH_TEST_REAL_FFMPEG")=="1","real encoder test runs on hosted Core CI")
    def test_real_synthetic_video_generation(self):
        for seed in (1,14):
            (body,mime),duration=c.video_fixture(seed)
            self.assertEqual(duration,1000+seed*250)
            self.assertIn(b"video/mp4",body)
            self.assertLess(len(body),270000)
            self.assertEqual(b'name="visibility"\r\n\r\nhidden' in body,seed==14)

    def test_manual_people_fixture_and_read_contract(self):
        photos=[str(uuid.uuid4()) for _ in range(55)]
        people=[str(uuid.uuid4()) for _ in range(3)]
        writes=[]
        def person_write(method,path,**kwargs):
            writes.append((method,path,kwargs))
            index=len([call for call in writes if call[0]=="POST"])-1
            if method=="PUT":
                index=people.index(path.rsplit("/",1)[1])
            return {"id":people[index],"name":"Synthetic person "+chr(65+index),"isHidden":index==2}
        with patch.object(c,"json_call",side_effect=person_write) as json_call, patch.object(c,"request",return_value=(201,"",b"")) as request:
            self.assertEqual(c.create_people("session",photos),people)
            self.assertEqual(json_call.call_count,6)
            self.assertEqual(request.call_count,8)
            self.assertEqual([x.kwargs["data"]["assetId"] for x in request.call_args_list],
                             [photos[i] for i in (0,1,2,53,54,3,4,5)])
            for call in request.call_args_list:
                self.assertEqual(call.args,("POST","/faces"))
                self.assertEqual(call.kwargs["token"],"session")
                self.assertNotIn("key",call.kwargs)
            self.assertEqual([x[2]["data"]["featureFaceAssetId"] for x in writes if x[0]=="PUT"],
                             [photos[i] for i in (0,3,5)])
        page={"hasNextPage":False,"people":[{"id":people[i],"name":"Synthetic person "+chr(65+i),"isHidden":False} for i in (1,0)]}
        with patch.object(c,"json_call",return_value=page), patch.object(c,"search") as search, patch.object(c,"image_route_ready") as image:
            c.check_people("read-key",people,photos)
            self.assertEqual(search.call_count,2)
            self.assertEqual(search.call_args_list[0].args[2],[photos[2],photos[1],photos[0]])
            self.assertEqual(search.call_args_list[1].args[2],[photos[4],photos[3]])
            self.assertEqual(image.call_count,2)
            self.assertEqual(image.call_args_list[0].args,("read-key","/people/"+people[0]+"/thumbnail"))
        with patch.object(c,"json_call",return_value={**page,"hasNextPage":True}):
            with self.assertRaisesRegex(c.ContractError,"unexpected people page"):
                c.check_people("read-key",people,photos)

    def test_foreign_read_bad_request_requires_exact_access_error(self):
        for permission in ("album.read","asset.view","person.read"):
            exact=json.dumps({"message":"Not found or no "+permission+" access"}).encode()
            with patch.object(c,"request",return_value=(400,"application/json; charset=utf-8",exact)) as request:
                c.foreign_read_denied("/fixture","dummy",permission)
                request.assert_called_once_with("GET","/fixture",key="dummy")
            for status in (403,404):
                with patch.object(c,"request",return_value=(status,"",b"ignored")):
                    c.foreign_read_denied("/fixture","dummy",permission)
            for status,mime,body in ((400,"application/json",b'{"message":"Validation failed"}'),
                (400,"application/json",b'{"message":"Not found or no asset.update access"}'),
                (400,"application/json",b'{"message":"Not found or no '+permission.encode()+b' access","data":"private"}'),
                (400,"text/html",exact),(400,"application/json",b"invalid-private"),
                (200,"application/json",exact),(500,"application/json",exact),(401,"application/json",exact)):
                with patch.object(c,"request",return_value=(status,mime,body)):
                    with self.assertRaises(c.ContractError) as error:
                        c.foreign_read_denied("/fixture","dummy",permission)
                    self.assertNotIn("private",str(error.exception))
        # General missing-scope and authentication checks stay unchanged.
        with patch.object(c,"request",return_value=(400,"application/json",exact)):
            with self.assertRaises(c.ContractError):c.denied("GET","/fixture",key="dummy")

    def test_foreign_search_only_admits_reviewed_album_access_error(self):
        target=str(uuid.uuid4())
        exact=b'{"message":"Not found or no album.read access"}'
        with patch.object(c,"request",return_value=(400,"application/json",exact)) as request:
            c.foreign_filter_denied("dummy","albumIds",target)
            self.assertEqual(request.call_args.args,("POST","/search/metadata"))
            self.assertEqual(request.call_args.kwargs["data"]["filter"]["albumIds"],{"any":[target]})
            with self.assertRaisesRegex(c.ContractError,"personIds filter HTTP 400"):
                c.foreign_filter_denied("dummy","personIds",target)
        for field in ("albumIds","personIds"):
            for status,body in ((200,b'{"assets":{"items":[],"nextCursor":null}}'),(403,b""),(404,b"")):
                with patch.object(c,"request",return_value=(status,"application/json",body)):
                    c.foreign_filter_denied("dummy",field,target)
            for status,body in ((400,b'{"message":"Validation failed"}'),
                                (400,b'{"message":"Not found or no person.read access"}'),
                                (400,b'{"message":"Not found or no album.read access","data":"private"}'),
                                (200,b'{"assets":{"items":[],"nextCursor":"extra"}}'),
                                (200,b'{"assets":{"items":[{"id":"private"}],"nextCursor":null}}'),
                                (401,b""),(500,b"")):
                with patch.object(c,"request",return_value=(status,"application/json",body)):
                    with self.assertRaises(c.ContractError) as error:
                        c.foreign_filter_denied("dummy",field,target)
                    self.assertNotIn("private",str(error.exception))

    def test_independent_account_fixture_and_foreign_filters(self):
        photo, album, other_photo, other_album, person, key_id = [str(uuid.uuid4()) for _ in range(6)]
        results=[{"isAdmin":False},{"id":other_photo},{"id":other_album},
                 [{"id":other_album}],{"people":[],"hasNextPage":False}]
        empty=json.dumps({"assets":{"items":[],"nextCursor":None}}).encode()
        with patch.object(c,"json_call",side_effect=results), patch.object(c,"login",return_value="second-session"), patch.object(c,"create_key",return_value=(key_id,"second-key")), patch.object(c,"image_ready") as ready, patch.object(c,"search") as search, patch.object(c,"foreign_read_denied") as denied, patch.object(c,"request",side_effect=[(200,"application/json",empty),(403,"",b"ignored")]):
            token,created,fixture=c.isolated_account("admin","first-key",album,[photo],[person])
            self.assertEqual((token,created,fixture),("second-session",key_id,{"key":"second-key","album":other_album,"photo":other_photo}))
            self.assertEqual(ready.call_count,2)
            self.assertEqual(search.call_count,3)
            self.assertEqual(denied.call_count,7)
            self.assertEqual([call.args[2] for call in denied.call_args_list],
                             ["album.read","asset.view","asset.view","album.read","asset.view","asset.view","person.read"])
            self.assertEqual(denied.call_args_list[-1].args,("/people/"+person+"/thumbnail","second-key","person.read"))
        leaked=json.dumps({"assets":{"items":[{"id":photo}],"nextCursor":None}}).encode()
        with patch.object(c,"json_call",side_effect=results), patch.object(c,"login",return_value="second-session"), patch.object(c,"create_key",return_value=(key_id,"second-key")), patch.object(c,"image_ready"), patch.object(c,"search"), patch.object(c,"foreign_read_denied"), patch.object(c,"request",return_value=(200,"application/json",leaked)):
            with self.assertRaisesRegex(c.ContractError,"foreign filter leaked assets"):
                c.isolated_account("admin","first-key",album,[photo],[person])

    def test_scoped_startup_state_diagnostics(self):
        project="immich-contract-123-1"
        row={"project":project,"service":"immich-server","status":"exited","oom":True,"exit":137,"health":"none"}
        with patch.object(diag,"command",side_effect=["a"*12,json.dumps(row),"","b"*12+"\n"+"c"*12]) as call:
            self.assertEqual(diag.snapshot(project),[
                "immich-server: state=exited health=none oom=true exit=137",
                "database: absent","redis: state unavailable"])
            self.assertEqual(call.call_args_list[0].args,("ps","-aq","--filter","label=com.docker.compose.project="+project,
                "--filter","label=com.docker.compose.service=immich-server"))
            self.assertEqual(call.call_args_list[1].args,("inspect","--format",diag.FORMAT,"a"*12))
        for bad in ({**row,"project":"foreign"},{**row,"status":"private-data"},{**row,"oom":"true"},{**row,"exit":-1}):
            with patch.object(diag,"command",side_effect=["a"*12,json.dumps(bad),"",""]):
                self.assertEqual(diag.snapshot(project)[0],"immich-server: state unavailable")
        with patch.object(diag,"command") as call:
            with self.assertRaises(ValueError):diag.snapshot("existing-project")
            call.assert_not_called()

    def test_readiness_diagnostics_stay_bounded_and_secret_free(self):
        with patch.object(c.time,"monotonic",side_effect=[0,0,3,181]), patch.object(c.time,"sleep"), patch.object(c,"request",side_effect=[OSError("private"),(503,"",b"private")]):
            with self.assertRaisesRegex(c.ContractError,r"attempts=2, last=HTTP 503") as err:
                c.ready()
            self.assertNotIn("private",str(err.exception))
        with patch.object(c.time,"monotonic",side_effect=[0,0]), patch.object(c,"request",return_value=(200,"",b'{"major":3,"minor":4,"patch":2}')):
            c.ready()
        with patch.object(c.time,"monotonic",side_effect=[0,0]), patch.object(c,"request",return_value=(200,"",b'{"major":3,"minor":4,"patch":3}')):
            with self.assertRaisesRegex(c.ContractError,"server version mismatch"):c.ready()

    def test_fixed_http_target_and_no_redirect(self):
        connection=Mock()
        response=connection.getresponse.return_value
        response.read.return_value=b'{}'
        response.getheader.return_value="application/json"
        response.status=302
        with patch.object(http.client,"HTTPConnection",return_value=connection) as opener:
            with self.assertRaises(c.ContractError):
                c.request("GET","/albums",key="dummy")
            opener.assert_called_once_with("127.0.0.1",18283,timeout=15)
            self.assertEqual(connection.request.call_args.args,("GET","/api/albums"))
            self.assertEqual(connection.request.call_args.kwargs["headers"]["x-api-key"],"dummy")
            self.assertEqual(connection.request.call_count,1)
            connection.close.assert_called_once()
            with self.assertRaises(c.ContractError): c.request("GET","//foreign.invalid")
            with self.assertRaises(c.ContractError): c.request("GET","/albums",token="a",key="b")
        self.assertEqual(connection.request.call_count,1)

    def test_auth_failure_and_secret_free_error(self):
        with patch.object(c,"request",return_value=(403,"application/json",b"do-not-log")):
            c.denied("GET","/albums")
            with self.assertRaisesRegex(c.ContractError,"unexpected HTTP status 403"):
                c.json_call("GET","/albums")
        with patch.object(c,"request",return_value=(200,"application/json",b"do-not-log")):
            with self.assertRaisesRegex(c.ContractError,"expected authorization rejection"):
                c.denied("GET","/albums")

    def test_cursor_order_and_fail_closed(self):
        ids=[str(uuid.uuid4()) for _ in range(3)]
        def item(i):return {"id":ids[i],"visibility":"timeline","type":"IMAGE","isTrashed":False}
        def page(items,cursor):return {"assets":{"items":items,"nextCursor":cursor}}
        valid=[page([item(0),item(1)],"abc"),page([item(2)],None)]
        observed=[]
        def answer(method,path,**kwargs):
            observed.append(copy.deepcopy(kwargs["data"]))
            return valid[len(observed)-1]
        filters={"visibility":{"eq":"timeline"}}
        with patch.object(c,"json_call",side_effect=answer):
            c.search("dummy",filters,ids)
        self.assertNotIn("cursor",observed[0])
        self.assertEqual(observed[1]["cursor"],"abc")
        self.assertEqual(observed[1]["orderBy"],{"field":"fileCreatedAt","direction":"desc"})
        bad=copy.deepcopy(valid)
        bad[1]["assets"]["items"][0]["visibility"]="hidden"
        for pages in (bad,[valid[0],page([item(0)],None)], [valid[0],page([item(2)],"abc")]):
            with patch.object(c,"json_call",side_effect=pages):
                with self.assertRaises(c.ContractError):
                    c.search("dummy",filters,ids)

    def test_guard_requires_hosted_dispatch(self):
        env={"GITHUB_ACTIONS":"true","RUNNER_ENVIRONMENT":"github-hosted",
             "GITHUB_EVENT_NAME":"workflow_dispatch","GITHUB_REPOSITORY":"Manantra/Immich-Vega-TV",
             "GITHUB_REF":"refs/heads/feature/immich-photo-mvp","IMMICH_HOSTED_CONTRACT_APPROVED":"1"}
        with patch.dict(os.environ,env,clear=True):self.assertTrue(c.admitted())
        for field in env:
            with patch.dict(os.environ,{k:v for k,v in env.items() if k!=field},clear=True):
                self.assertFalse(c.admitted())

    def test_rendered_configuration_rejects_exposure_and_mounts(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            (directory/"immich.json").write_text('{"machineLearning":{"enabled":false}}')
            (directory/".env").write_text("DB_PASSWORD=synthetic-test-only\n")
            project="immich-contract-unit"
            conf={"name":project,"networks":{"default":{"name":project+"_default"}},
                  "volumes":{n:{"name":project+"_"+n} for n in ("fixture-library","fixture-postgres")},
                  "services":{}}
            for name,image in cfg.IMAGES.items():
                ram=268435456 if name=="redis" else 2147483648
                conf["services"][name]={"image":image,"platform":"linux/amd64","restart":"no",
                    "mem_limit":ram,"memswap_limit":ram,
                    "cpus":{"immich-server":2,"redis":.5,"database":1.5}[name],
                    "networks":{"default":None}}
            server=conf["services"]["immich-server"]
            server["depends_on"]={name:{"condition":"service_healthy","required":True}
                                  for name in ("redis","database")}
            server["ports"]=[{"host_ip":"127.0.0.1","published":"18283","target":2283,"protocol":"tcp"}]
            server["environment"]={"IMMICH_CONFIG_FILE":"/config/immich.json",
                 "DB_PASSWORD":"synthetic-test-only","DB_USERNAME":"fixture","DB_DATABASE_NAME":"fixture",
                 "DB_HOSTNAME":"database","REDIS_HOSTNAME":"redis","IMMICH_VERSION":"v3.4.2"}
            server["volumes"]=[{"type":"volume","source":"fixture-library","target":"/data"},
                {"type":"bind","source":str(directory/"immich.json"),"target":"/config/immich.json","read_only":True}]
            db=conf["services"]["database"]
            db["volumes"]=[{"type":"volume","source":"fixture-postgres","target":"/var/lib/postgresql/data"}]
            db["environment"]={"POSTGRES_PASSWORD":"synthetic-test-only","POSTGRES_USER":"fixture","POSTGRES_DB":"fixture"}
            cfg.validate(conf,project,tmp)
            def reject(change):
                bad=copy.deepcopy(conf)
                change(bad)
                with self.assertRaises((AssertionError,KeyError,ValueError)):
                    cfg.validate(bad,project,tmp)
            reject(lambda x:x["services"]["immich-server"]["ports"][0].update(host_ip="0.0.0.0"))
            reject(lambda x:x["services"]["immich-server"]["volumes"][1].update(source="/"))
            reject(lambda x:x["services"]["immich-server"].update(privileged=True))
            reject(lambda x:x["services"]["database"].update(image="postgres:latest"))
            reject(lambda x:x["services"]["database"].update(cpus=8))
            reject(lambda x:x["volumes"]["fixture-library"].update(external=True))
            reject(lambda x:x["volumes"]["fixture-library"].update(name="other-project"))
            reject(lambda x:x["services"]["immich-server"]["environment"].update(DB_HOSTNAME="foreign"))
            reject(lambda x:x["services"]["database"]["environment"].update(POSTGRES_PASSWORD="foreign"))
            reject(lambda x:x["services"].update(unexpected={}))
            reject(lambda x:x["networks"]["default"].update(external=True))
            reject(lambda x:x["services"]["immich-server"]["depends_on"]["database"].update(condition="service_started"))
            reject(lambda x:x["services"]["immich-server"]["depends_on"]["redis"].update(required=False))
            reject(lambda x:x["services"]["immich-server"]["depends_on"]["redis"].update(restart=True))
            reject(lambda x:x["services"]["immich-server"]["depends_on"].pop("database"))
            reject(lambda x:x["services"]["database"].update(depends_on={"redis":{"condition":"service_healthy"}}))

    def test_client_subprocess_uses_private_stdin_and_fixed_output(self):
        import subprocess
        key="dummy-secret-not-in-arguments"
        photos=[str(uuid.uuid4()) for _ in range(5)]
        album=str(uuid.uuid4())
        with patch.object(c.subprocess,"run",return_value=subprocess.CompletedProcess(
                [],0,"PASS client active contract\n","not-for-output")) as child:
            c.client_contract(key,"limited","wrong",album,photos,"active")
            args, kwargs=child.call_args
            self.assertNotIn(key," ".join(args[0]))
            self.assertEqual(json.loads(kwargs["input"])["key"],key)
            self.assertTrue(kwargs["capture_output"])
            self.assertNotIn("env",kwargs)
        with patch.object(c.subprocess,"run",return_value=subprocess.CompletedProcess(
                [],1,key,"FAIL client stage images\n"+key)):
            with self.assertRaisesRegex(c.ContractError,"app client integration failed at images") as error:
                c.client_contract(key,"limited","wrong",album,photos,"active")
            self.assertNotIn(key,str(error.exception))

    def test_metadata_fetch_retries_only_transient_failure(self):
        import subprocess
        def result(status, body=b"{}", link=b"", code=0):
            return subprocess.CompletedProcess([],code,body+b"\n"+str(status).encode()+b"\n"+link,b"not-for-output")
        endpoint="/releases/latest"
        with patch.object(upstream.subprocess,"run",side_effect=[result(503),result(200)]) as child, patch.object(upstream.time,"sleep") as pause:
            self.assertEqual(upstream.fetch(endpoint),{})
            self.assertEqual(child.call_count,2)
            pause.assert_called_once_with(2)
            self.assertNotIn("--insecure",child.call_args.args[0])
            self.assertNotIn("--location",child.call_args.args[0])
        for response, diagnostic in [(result(403,b"private-body"),"HTTP 403"),
                (result(302),"HTTP 302"),(result(200,link=b'rel="next"'),"pagination"),
                (result(200,b"private-body"),"invalid JSON"),(result(0,code=60),"curl exit 60")]:
            with patch.object(upstream.subprocess,"run",return_value=response) as child:
                with self.assertRaisesRegex(upstream.ReviewError,diagnostic) as error:
                    upstream.fetch(endpoint)
                self.assertEqual(child.call_count,1)
                self.assertNotIn("private-body",str(error.exception))
        with patch.object(upstream.subprocess,"run",return_value=result(429)) as child, patch.object(upstream.time,"sleep"):
            with self.assertRaisesRegex(upstream.ReviewError,"HTTP 429"):
                upstream.fetch(endpoint)
            self.assertEqual(child.call_count,2)

    def test_metadata_token_is_confined_to_fixed_https_endpoints(self):
        import subprocess
        token="ghs_synthetic_token_for_testing_only"
        response=subprocess.CompletedProcess([],0,b"{}\n200\n",b"ignored")
        with patch.dict(os.environ,{"IMMICH_METADATA_TOKEN":token,"GH_TOKEN":"other-secret"}), patch.object(upstream.subprocess,"run",return_value=response) as child:
            for endpoint in upstream.ENDPOINTS:
                self.assertEqual(upstream.fetch(endpoint,token),{})
                args,kwargs=child.call_args
                self.assertEqual(args[0][-1],upstream.BASE+endpoint)
                self.assertNotIn(token," ".join(args[0]))
                self.assertEqual(kwargs["input"],("Authorization: Bearer "+token+"\n").encode())
                self.assertNotIn("IMMICH_METADATA_TOKEN",kwargs["env"])
                self.assertNotIn("GH_TOKEN",kwargs["env"])
                self.assertNotIn("--location",args[0])
            self.assertEqual(child.call_count,2)
            for endpoint in ("/other","https://foreign.invalid"):
                with self.assertRaises(upstream.ReviewError):upstream.fetch(endpoint,token)
            with self.assertRaises(upstream.ReviewError):upstream.fetch("/releases/latest",token+"\nInjected: true")
            self.assertEqual(child.call_count,2)
        with patch.object(upstream.subprocess,"run",return_value=response) as child:
            upstream.fetch("/releases/latest")
            self.assertIsNone(child.call_args.kwargs["input"])
            self.assertNotIn("@-",child.call_args.args[0])

    def test_opaque_metadata_token_accepts_new_long_jwt_format(self):
        import subprocess
        response=subprocess.CompletedProcess([],0,b"{}\n200\n",b"ignored")
        # Invented strings only; neither a real token nor a signed JWT.
        modern="ghs_12345_"+"a"*64+"."+"b_-9"*400+"."+"c"*96
        legacy="ghs_"+"x"*36
        with patch.object(upstream.subprocess,"run",return_value=response) as child:
            for token in (legacy,modern,"abc~+/=="):
                self.assertEqual(upstream.fetch("/releases/latest",token),{})
                args,kwargs=child.call_args
                self.assertNotIn(token," ".join(args[0]))
                self.assertEqual(kwargs["input"],("Authorization: Bearer "+token+"\n").encode())
            self.assertEqual(child.call_count,3)
            for invalid in ("","x"*8193,"a b","a\rInjected: yes","a\nb","a\tb","a\x00b","aé","a=b","a:b"):
                with self.assertRaisesRegex(upstream.ReviewError,"invalid metadata token format"):
                    upstream.fetch("/releases/latest",invalid)
            self.assertEqual(child.call_count,3)

    def test_upstream_review_drift(self):
        review={"tag":"v3.4.2","compose_sha256":"a"*64,"advisories":[]}
        release={"tag_name":"v3.4.2","draft":False,"prerelease":False,
                 "assets":[{"name":"docker-compose.yml","digest":"sha256:"+"a"*64}]}
        upstream.check(review,release,[])
        changed=copy.deepcopy(release)
        changed["tag_name"]="v3.4.3"
        with self.assertRaises(ValueError):upstream.check(review,changed,[])
        changed=copy.deepcopy(release)
        changed["assets"][0]["digest"]="sha256:"+"b"*64
        with self.assertRaises(ValueError):upstream.check(review,changed,[])
        with self.assertRaises(ValueError):
            upstream.check(review,release,[{"ghsa_id":"synthetic","published_at":None,"updated_at":None,"vulnerabilities":[]}])

if __name__=="__main__":
    unittest.main()
