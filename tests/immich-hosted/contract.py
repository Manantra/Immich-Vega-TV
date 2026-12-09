#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Actual v3.4.2 API contract; synthetic disposable localhost server only."""
import http.client
import json
import os
import re
import secrets
import select
import struct
from datetime import datetime, timedelta, timezone
import subprocess
from pathlib import Path
import sys
import tempfile
import time
import uuid
import zlib

HOST, PORT = "127.0.0.1", 18283
PERMISSIONS = ["album.read", "asset.read", "asset.view", "person.read"]
MAX_BODY = 8 * 1024 * 1024


class ContractError(Exception):
    pass


def require(condition, label):
    if not condition:
        raise ContractError(label)


def request(method, path, *, token=None, key=None, data=None, multipart=None):
    # No URL input, proxy environment, cookies, redirect following or output
    # of headers, credentials, response bodies, or server error messages.
    require(path.startswith("/") and not path.startswith("//") and
            "\r" not in path and "\n" not in path, "invalid route")
    require(not (token and key), "ambiguous authentication")
    headers = {"Accept": "application/json, image/*"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if key:
        headers["x-api-key"] = key
    body = None
    if data is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(data).encode()
    if multipart:
        require(data is None, "ambiguous body")
        body, headers["Content-Type"] = multipart
    connection = http.client.HTTPConnection(HOST, PORT, timeout=15)
    try:
        connection.request(method, "/api" + path, body=body, headers=headers)
        response = connection.getresponse()
        payload = response.read(MAX_BODY + 1)
        require(len(payload) <= MAX_BODY, "response exceeded size limit")
        require(not 300 <= response.status < 400, "unexpected HTTP redirect")
        return response.status, response.getheader("Content-Type", ""), payload
    finally:
        connection.close()


def json_call(method, path, *, expected=200, **kwargs):
    status, _, body = request(method, path, **kwargs)
    require(status == expected, "unexpected HTTP status " + str(status))
    return json.loads(body)


def denied(method, path, *, statuses=(401, 403), **kwargs):
    status, _, _ = request(method, path, **kwargs)
    require(status in statuses, "expected authorization rejection; got " + str(status))


def valid_id(value):
    require(isinstance(value, str) and str(uuid.UUID(value)) == value, "invalid fixture ID")
    return value


def png(seed):
    # Distinct original synthetic 96x64 RGB images, no external file inputs.
    w, h = 96, 64
    pixels = b"".join(b"\0" + bytes((x * 3 + y * 5 + seed * 31 + c * 71) % 256
                       for x in range(w) for c in range(3)) for y in range(h))
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w,h,8,2,0,0,0)) + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")


def fixture_date(seed):
    return (datetime(2025, 1, 1, 12, tzinfo=timezone.utc) + timedelta(days=seed-1)).isoformat(timespec="milliseconds").replace("+00:00","Z")


def multipart_upload(filename, mime, content, fields):
    boundary = "immichfixture" + secrets.token_hex(16)
    parts = []
    for name,value in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="assetData"; filename="{filename}"\r\nContent-Type: {mime}\r\n\r\n'.encode() + content + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), "multipart/form-data; boundary=" + boundary


def fixture_upload(seed, visibility="timeline", favorite=False):
    date = fixture_date(seed)
    return multipart_upload(f"synthetic-{seed}.png", "image/png", png(seed),
        {"fileCreatedAt":date,"fileModifiedAt":date,
         "visibility":visibility,"isFavorite":str(favorite).lower()})


def video_fixture(seed):
    # A tiny original constant-color MP4 per seed. No external media or URLs.
    require(type(seed) is int and 1<=seed<=14,"invalid video seed")
    duration_ms = 1000 + seed*250
    date = fixture_date(60+seed)
    color = f"0x{(seed*17)%256:02x}{(seed*31)%256:02x}{(seed*47)%256:02x}"
    with tempfile.TemporaryDirectory(prefix="immich-synthetic-video-") as directory:
        path = Path(directory)/"fixture.mp4"
        result = subprocess.run(
            ["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-n",
             "-f","lavfi","-i",f"color=c={color}:s=96x64:r=4",
             "-frames:v",str(4+seed),"-an","-c:v","libx264","-threads","1",
             "-preset","ultrafast","-pix_fmt","yuv420p","-movflags","+faststart",
             "-metadata","creation_time="+date,str(path)],
            capture_output=True,timeout=15,check=False)
        require(result.returncode==0 and path.is_file() and 0<path.stat().st_size<=262144,
                "synthetic video generation failed")
        result = subprocess.run(
            ["ffprobe","-v","error","-show_entries",
             "format=duration:stream=codec_name,codec_type,width,height",
             "-of","json",str(path)],capture_output=True,timeout=10,check=False)
        require(result.returncode==0,"synthetic video probe failed")
        info=json.loads(result.stdout)
        streams=info["streams"]
        require(len(streams)==1 and streams[0]=={"codec_name":"h264","codec_type":"video","width":96,"height":64},
                "unexpected synthetic video format")
        require(abs(float(info["format"]["duration"])*1000-duration_ms)<1,"unexpected synthetic video duration")
        content=path.read_bytes()
    return multipart_upload(f"synthetic-video-{seed}.mp4","video/mp4",content,
        {"fileCreatedAt":date,"fileModifiedAt":date,"duration":str(duration_ms),
         "visibility":"hidden" if seed==14 else "timeline"}), duration_ms


def video_metadata_ready(key, videos):
    deadline=time.monotonic()+90
    pending=dict(videos)
    while pending and time.monotonic()<deadline:
        for asset, expected in list(pending.items()):
            require(time.monotonic()<deadline,"video metadata readiness timeout")
            result=json_call("GET","/assets/"+asset,key=key)
            require(result["id"]==asset and result["type"]=="VIDEO","unexpected video metadata identity")
            if result["hasMetadata"] is True:
                require(type(result["duration"]) is int and abs(result["duration"]-expected)<=1,
                        "unexpected video duration")
                del pending[asset]
        if pending:
            time.sleep(2)
    require(not pending,"video metadata readiness timeout")


def video_range(asset, start, *, key=None, foreign=False, denied_access=False):
    # Dedicated loopback-only diagnostic, not an app transport capability.
    # Never accept arbitrary URLs/ranges or follow redirects. No whole-file read.
    require(type(start) is int and start in (0,128), "invalid diagnostic video range")
    asset=valid_id(asset)
    end=start+127
    headers={"Accept":"video/mp4", "Accept-Encoding":"identity", "Range":f"bytes={start}-{end}"}
    if key is not None:
        require(isinstance(key,str) and re.fullmatch(r"[!-~]{1,512}",key),"invalid diagnostic key")
        headers["x-api-key"]=key
    connection=http.client.HTTPConnection(HOST,PORT,timeout=15)
    try:
        connection.request("GET","/api/assets/"+asset+"/video/playback",headers=headers)
        response=connection.getresponse()
        status=response.status
        if foreign or denied_access:
            if foreign and status==400:
                body=response.read(4097)
                require(len(body)<=4096,"oversized access error")
                require_object_access_error(response.getheader("Content-Type",""),body,"asset.view")
            else:
                require(status in ((403,404) if foreign else (401,403)),"video authorization rejection failed: HTTP "+str(status))
            return None
        require(status==206,"video range expected HTTP 206; got "+str(status))
        require(response.getheader("Content-Type","").split(";",1)[0].strip().lower()=="video/mp4","unexpected video MIME")
        require(response.getheader("Content-Encoding","").lower() in ("","identity"),"unexpected video encoding")
        match=re.fullmatch(r"bytes ([0-9]+)-([0-9]+)/([0-9]{1,12})",response.getheader("Content-Range",""))
        require(match is not None and match[1]==str(start) and match[2]==str(end) and int(match[3])>end,"unexpected video content range")
        require(response.getheader("Content-Length","")=="128","unexpected video range length")
        payload=response.read(129)
        require(len(payload)==128,"unexpected video payload length")
        return int(match[3]),payload
    finally:
        connection.close()


def check_video_ranges(asset,key,limited,wrong,foreign_key):
    first=video_range(asset,0,key=key)
    second=video_range(asset,128,key=key)
    replay=video_range(asset,0,key=key)
    require(first==replay and first[0]==second[0],"video range replay or length mismatch")
    for secret in (None,wrong,limited):
        video_range(asset,0,key=secret,denied_access=True)
    video_range(asset,0,key=foreign_key,foreign=True)
    print("PASS bounded video ranges and authorization checks",flush=True)


def ready():
    deadline = time.monotonic() + 180
    attempts = 0
    last = "no response"
    while time.monotonic() < deadline:
        attempts += 1
        try:
            status, _, body = request("GET", "/server/version")
        except OSError:
            last = "transport error"
        except http.client.HTTPException:
            last = "HTTP protocol error"
        else:
            if status == 200:
                version = json.loads(body)
                require(tuple(version.get(k) for k in ("major","minor","patch")) == (3,4,2),
                        "server version mismatch")
                return
            last = "HTTP "+str(status)
        time.sleep(3)
    raise ContractError(f"server readiness timeout (attempts={attempts}, last={last})")


def login(email, password, admin):
    result = json_call("POST", "/auth/login", expected=201, data={"email":email,"password":password})
    require(result["isAdmin"] is admin and isinstance(result["accessToken"], str) and result["accessToken"], "unexpected login identity")
    return result["accessToken"]


def create_key(token, permissions):
    result = json_call("POST", "/api-keys", expected=201, token=token,
                       data={"name":"Synthetic contract key","permissions":permissions})
    require(set(result["permissions"]) == set(permissions), "API key scopes differ")
    require(isinstance(result["secret"], str) and result["secret"], "missing key secret")
    return valid_id(result["id"]), result["secret"]


def search(key, filters, expected_ids, *, media_type="IMAGE", size=2):
    # Same modern filter/order fields as the app; smaller page size forces a
    # real cursor traversal with just a handful of generated photos.
    body = {"filter":{"type":{"eq":media_type}, **filters},
            "orderBy":{"field":"fileCreatedAt","direction":"desc"}, "size":size}
    seen, cursors = [], set()
    for _ in range(10):
        page = json_call("POST", "/search/metadata", key=key, data=body)["assets"]
        items = page["items"]
        require(isinstance(items,list) and len(items)<=size,"unexpected page size")
        for item in items:
            require(item["type"]==media_type and item["isTrashed"] is False, "invalid asset type or trash state")
            visibility = filters["visibility"]
            require(item["visibility"] in visibility.get("in",[visibility.get("eq")]), "unexpected asset visibility")
            if "isFavorite" in filters:
                require(item["isFavorite"] is True,"unexpected favorite state")
            asset = valid_id(item["id"])
            require(asset not in seen,"duplicate cursor asset")
            seen.append(asset)
        cursor = page["nextCursor"]
        if cursor is None:
            require(seen == expected_ids,"unexpected search identities or order")
            if len(expected_ids)>size:
                require(bool(cursors),"missing cursor traversal")
            return
        require(isinstance(cursor,str) and 0<len(cursor)<=4096 and
                all(33<=ord(c)<=126 for c in cursor) and cursor not in cursors and items,
                "invalid or repeated cursor")
        cursors.add(cursor)
        body["cursor"] = cursor
    raise ContractError("cursor traversal limit")


def image_route_ready(key, route):
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        status, content_type, body = request("GET", route, key=key)
        if status == 200:
            require(content_type.startswith("image/") and
                    (body.startswith(b"\xff\xd8\xff") or body.startswith(b"\x89PNG\r\n\x1a\n") or
                     (body.startswith(b"RIFF") and body[8:12]==b"WEBP")), "unexpected image response")
            return
        require(status in (404, 500, 503), "unexpected image status " + str(status))
        time.sleep(2)
    raise ContractError("generated image readiness timeout")


def image_ready(key, asset, size):
    image_route_ready(key,f"/assets/{asset}/thumbnail?size={size}")


def create_people(token, photos):
    # Manual synthetic bounding boxes, no face recognition or real faces.
    people=[]
    for name, hidden, positions in (
        ("Synthetic person A",False,(0,1,2,53,54)),
        ("Synthetic person B",False,(3,4)),
        ("Synthetic person C",True,(5,))):
        row=json_call("POST","/people",expected=201,token=token,
                      data={"name":name,"isHidden":hidden})
        person=valid_id(row["id"])
        require(row["name"]==name and row["isHidden"] is hidden,"unexpected created person")
        for position in positions:
            status,_,_=request("POST","/faces",token=token,data={
                "personId":person,"assetId":photos[position],
                "imageWidth":96,"imageHeight":64,"x":24,"y":12,"width":40,"height":40})
            require(status==201,"manual synthetic face creation failed: HTTP "+str(status))
        row=json_call("PUT","/people/"+person,token=token,
                      data={"featureFaceAssetId":photos[positions[0]]})
        require(row["id"]==person and row["isHidden"] is hidden,"unexpected feature face person")
        people.append(person)
    require(len(set(people))==3,"duplicate synthetic person IDs")
    return people


def check_people(key, people, photos):
    result=json_call("GET","/people?withHidden=false&size=12&page=1",key=key)
    require(result["hasNextPage"] is False and len(result["people"])==2,"unexpected people page")
    require({(p["id"],p["name"],p["isHidden"]) for p in result["people"]}==
            {(people[0],"Synthetic person A",False),(people[1],"Synthetic person B",False)},
            "unexpected visible people")
    timeline={"visibility":{"eq":"timeline"}}
    search(key,{**timeline,"personIds":{"any":[people[0]]}},[photos[2],photos[1],photos[0]])
    search(key,{**timeline,"personIds":{"any":[people[1]]}},[photos[4],photos[3]])
    for person in people[:2]:
        image_route_ready(key,"/people/"+person+"/thumbnail")


def require_object_access_error(mime, body, permission):
    # v3.4.2 requireAccess/requirePersonAccess intentionally throw
    # BadRequestException for missing object-level access; the global
    # exception filter removes Nest's statusCode/error fields.
    require(permission in ("album.read","asset.view","person.read"),"invalid foreign read permission")
    require(mime.split(";",1)[0].strip().lower()=="application/json",
            "foreign "+permission+" rejection was not JSON")
    try:
        error=json.loads(body)
    except (ValueError,UnicodeError):
        raise ContractError("invalid foreign "+permission+" rejection") from None
    require(error=={"message":"Not found or no "+permission+" access"},
            "unexpected foreign "+permission+" HTTP 400 response")


def foreign_read_denied(path, key, permission):
    require(permission in ("album.read","asset.view","person.read"),"invalid foreign read permission")
    status,mime,body=request("GET",path,key=key)
    if status==400:
        require_object_access_error(mime,body,permission)
    else:
        require(status in (403,404),"expected foreign "+permission+" rejection; got "+str(status))


def foreign_filter_denied(key, field, target):
    require(field in ("albumIds","personIds"),"invalid foreign filter")
    status,mime,body=request("POST","/search/metadata",key=key,
        data={"filter":{"type":{"eq":"IMAGE"},"visibility":{"eq":"timeline"},field:{"any":[target]}},
              "size":50,"orderBy":{"field":"fileCreatedAt","direction":"desc"}})
    if status==200:
        assets=json.loads(body)["assets"]
        require(assets["items"]==[] and assets["nextCursor"] is None,"foreign filter leaked assets")
    elif status==400 and field=="albumIds":
        # resolveSearchScopeV3 explicitly checks AlbumRead on every album ID.
        require_object_access_error(mime,body,"album.read")
    else:
        require(status in (403,404),"unexpected foreign "+field+" filter HTTP "+str(status))


def isolated_account(admin, key, album, photos, people):
    # Independent non-admin account, no partner sharing or shared albums.
    password=secrets.token_urlsafe(32)
    user=json_call("POST","/admin/users",expected=201,token=admin,
                   data={"name":"Second fixture viewer","email":"second@example.invalid",
                         "password":password,"isAdmin":False,"notify":False,"shouldChangePassword":False})
    require(user["isAdmin"] is False,"second fixture account unexpectedly admin")
    token=login("second@example.invalid",password,False)
    photo=valid_id(json_call("POST","/assets",expected=201,token=token,
                            multipart=fixture_upload(56,favorite=True))["id"])
    own_album=valid_id(json_call("POST","/albums",expected=201,token=token,
                                 data={"albumName":"Second synthetic album","assetIds":[photo]})["id"])
    require(photo not in photos and own_album!=album,"second fixture identity collision")
    key_id, second=create_key(token,PERMISSIONS)
    require(second!=key,"second fixture key collision")
    image_ready(second,photo,"thumbnail")
    image_ready(second,photo,"preview")
    albums=json_call("GET","/albums",key=second)
    require([a["id"] for a in albums]==[own_album],"second account album isolation failed")
    timeline={"visibility":{"eq":"timeline"}}
    search(second,timeline,[photo])
    search(second,{**timeline,"isFavorite":{"eq":True}},[photo])
    search(second,timeline,[],media_type="VIDEO",size=12)
    result=json_call("GET","/people?withHidden=false&size=12&page=1",key=second)
    require(result["people"]==[] and result["hasNextPage"] is False,"second account people isolation failed")
    for secret, foreign_album, foreign_photo in ((second,album,photos[0]),(key,own_album,photo)):
        foreign_read_denied("/albums/"+foreign_album,secret,"album.read")
        for size in ("thumbnail","preview"):
            foreign_read_denied(f"/assets/{foreign_photo}/thumbnail?size={size}",secret,"asset.view")
    foreign_read_denied("/people/"+people[0]+"/thumbnail",second,"person.read")
    print("PASS direct foreign object read rejection",flush=True)
    # Album filters are access-checked explicitly; person filters remain
    # confined to the viewer's search scope. Do not admit generic HTTP 400.
    foreign_filter_denied(second,"albumIds",album)
    print("PASS foreign album filter rejection",flush=True)
    foreign_filter_denied(second,"personIds",people[0])
    print("PASS foreign person filter rejection",flush=True)
    return token,key_id,{"key":second,"album":own_album,"photo":photo}


def shared_client_contract(phase, second, shared, members, private_album, outsider):
    require(phase in ("before","granted","revoked"),"invalid shared client phase")
    result=subprocess.run(
        ["node","--experimental-transform-types",str(Path(__file__).with_name("shared-client-contract.ts"))],
        input=json.dumps({"phase":phase,"key":second["key"],"album":shared,
                          "members":members,"ownAlbum":second["album"],"ownPhoto":second["photo"],
                          "privateAlbum":private_album,"unsharedPhoto":outsider}),
        capture_output=True,text=True,timeout=90,check=False)
    marker="PASS client shared album "+phase
    if result.returncode!=0 or result.stdout.strip()!=marker:
        stages=("admission","input","version","albums","own","shared","unshared")
        stage=next((name for name in stages
                    if "FAIL shared client stage "+name in result.stderr.splitlines()),"unknown")
        raise ContractError("shared client integration failed at "+phase+"/"+stage)
    print(marker,flush=True)


def check_shared_album(token, key, second_token, second, private_album, photos):
    # Mutations are fixture setup/teardown on the admitted disposable server.
    # Both application API keys remain exactly the four read scopes.
    viewer=json_call("GET","/users/me",token=second_token)
    require(viewer["isAdmin"] is False,"shared viewer unexpectedly admin")
    viewer_id=valid_id(viewer["id"])
    members=[photos[0],photos[1],photos[53]]
    outsider=photos[3]
    require(len(set(members+[outsider,second["photo"]]))==5,"shared fixture identity collision")
    shared=valid_id(json_call("POST","/albums",expected=201,token=token,
                  data={"albumName":"Synthetic shared album","assetIds":members})["id"])
    require(shared not in (private_album,second["album"]),"shared album identity collision")
    route="/albums/"+shared
    timeline={"visibility":{"eq":"timeline"}}
    album_filter={"visibility":{"in":["timeline","archive"]},"albumIds":{"any":[shared]}}
    other=second["key"]
    def check_albums(expected):
        rows=json_call("GET","/albums",key=other)
        require(len(rows)==len(expected) and {a["id"] for a in rows}==set(expected),
                "shared album list mismatch")
    def check_denied():
        check_albums([second["album"]])
        foreign_read_denied(route,other,"album.read")
        foreign_filter_denied(other,"albumIds",shared)
        for asset in members:
            for size in ("thumbnail","preview"):
                foreign_read_denied(f"/assets/{asset}/thumbnail?size={size}",other,"asset.view")
    check_denied()
    shared_client_contract("before",second,shared,members,private_album,outsider)
    granted=json_call("PUT",route+"/users",token=token,
                      data={"albumUsers":[{"userId":viewer_id,"role":"viewer"}]})
    require(granted["id"]==shared and granted["shared"] is True and
            any(row["user"]["id"]==viewer_id and row["role"]=="viewer"
                for row in granted["albumUsers"]),"unexpected shared viewer grant")
    check_albums([shared,second["album"]])
    detail=json_call("GET",route,key=other)
    require(detail["id"]==shared and detail["assetCount"]==3 and detail["shared"] is True,
            "shared album detail mismatch")
    search(other,album_filter,list(reversed(members)),size=2)
    search(other,timeline,[second["photo"]])
    for asset in members:
        for size in ("thumbnail","preview"):
            image_ready(other,asset,size)
    foreign_read_denied("/albums/"+private_album,other,"album.read")
    foreign_filter_denied(other,"albumIds",private_album)
    for size in ("thumbnail","preview"):
        foreign_read_denied(f"/assets/{outsider}/thumbnail?size={size}",other,"asset.view")
    shared_client_contract("granted",second,shared,members,private_album,outsider)
    denied("PUT",route+"/user/"+viewer_id,key=other,data={"role":"editor"})
    status,_,_=request("DELETE",route+"/user/"+viewer_id,token=token)
    require(status==204,"shared album revocation failed")
    check_denied()
    search(other,timeline,[second["photo"]])
    search(key,album_filter,list(reversed(members)),size=2)
    shared_client_contract("revoked",second,shared,members,private_album,outsider)
    print("PASS shared album grant, scoped access and revocation",flush=True)


def partner_client_contract(phase, second, private_album, photos, videos):
    require(phase in ("before","granted","visible","hidden","revoked"),"invalid partner client phase")
    result=subprocess.run(
        ["node","--experimental-transform-types",str(Path(__file__).with_name("partner-client-contract.ts"))],
        input=json.dumps({"phase":phase,"key":second["key"],"ownAlbum":second["album"],
                          "ownPhoto":second["photo"],"privateAlbum":private_album,
                          "archive":photos[53],"photos":photos[:53],
                          "videos":[asset for asset,_ in videos[:13]]}),
        capture_output=True,text=True,timeout=90,check=False)
    marker="PASS client partner "+phase
    if result.returncode!=0 or result.stdout.strip()!=marker:
        stages=("admission","input","version","own","timeline","videos","direct","unshared")
        stage=next((name for name in stages
                    if "FAIL partner client stage "+name in result.stderr.splitlines()),"unknown")
        raise ContractError("partner client integration failed at "+phase+"/"+stage)
    print(marker,flush=True)


def check_partner_sharing(token, key, second_token, second, private_album, photos, videos):
    # Separate from revoked shared-album membership. Mutations use only
    # fixture account sessions, never the existing read-scoped app keys.
    def account_id(session):
        row=json_call("GET","/users/me",token=session)
        require(row["isAdmin"] is False,"partner fixture unexpectedly admin")
        return valid_id(row["id"])
    owner,viewer=account_id(token),account_id(second_token)
    require(owner!=viewer,"partner fixture account collision")
    other=second["key"]
    route="/partners/"+owner
    timeline={"visibility":{"eq":"timeline"}}
    photo,archive=photos[0],photos[53]
    video=videos[0][0]
    expected_photos=[second["photo"],*reversed(photos[:53])]
    expected_videos=[asset for asset,_ in reversed(videos[:13])]
    def timeline_check(enabled):
        search(other,timeline,expected_photos if enabled else [second["photo"]],size=12)
        search(other,timeline,expected_videos if enabled else [],media_type="VIDEO",size=12)
    def image_denied(asset):
        for size in ("thumbnail","preview"):
            foreign_read_denied(f"/assets/{asset}/thumbnail?size={size}",other,"asset.view")
    def direct_denied():
        image_denied(photo)
        video_range(video,0,key=other,foreign=True)
    def direct_allowed():
        for size in ("thumbnail","preview"):
            image_ready(other,photo,size)
        received=video_range(video,0,key=other)
        require(received is not None and received==video_range(video,0,key=key),
                "partner video range mismatch")
    def change_timeline(enabled):
        row=json_call("PUT",route,token=second_token,data={"inTimeline":enabled})
        require(row["id"]==owner and row["inTimeline"] is enabled,"partner timeline update mismatch")
    timeline_check(False)
    direct_denied()
    partner_client_contract("before",second,private_album,photos,videos)
    created=json_call("POST","/partners",expected=201,token=token,data={"sharedWithId":viewer})
    require(created["id"]==viewer and created["inTimeline"] is False,"partner creation mismatch")
    # Timeline inclusion is not the direct object access boundary.
    timeline_check(False)
    direct_allowed()
    partner_client_contract("granted",second,private_album,photos,videos)
    change_timeline(True)
    timeline_check(True)
    direct_allowed()
    image_denied(archive)
    foreign_read_denied("/albums/"+private_album,other,"album.read")
    foreign_filter_denied(other,"albumIds",private_album)
    # Sharing is directional, and app keys cannot administer partners.
    foreign_read_denied(f"/assets/{second['photo']}/thumbnail?size=thumbnail",key,"asset.view")
    denied("PUT",route,key=other,data={"inTimeline":False})
    partner_client_contract("visible",second,private_album,photos,videos)
    change_timeline(False)
    timeline_check(False)
    direct_allowed()
    partner_client_contract("hidden",second,private_album,photos,videos)
    status,_,_=request("DELETE","/partners/"+viewer,token=token)
    require(status==204,"partner revocation failed")
    timeline_check(False)
    direct_denied()
    image_denied(archive)
    image_ready(key,photo,"thumbnail")
    require(video_range(video,0,key=key) is not None,"owner lost video access")
    partner_client_contract("revoked",second,private_album,photos,videos)
    print("PASS partner direction, timeline inclusion, direct access and revocation",flush=True)


SESSION_PHASES=("baseline","album-granted","album-revoked","partner-visible","partner-hidden","partner-revoked")


def session_exchange(child, phase, deadline, payload=None):
    require(phase in SESSION_PHASES,"invalid session phase")
    require(time.monotonic()<deadline,"session deadline exceeded")
    if phase=="baseline":
        require(payload is not None,"missing session input")
        message=json.dumps(payload).encode()+b"\n"
        require(len(message)<=8192,"session input exceeded limit")
    else:
        require(payload is None,"unexpected session input")
        message=phase.encode()+b"\n"
    child.stdin.write(message)
    child.stdin.flush()
    expected=("PASS session "+phase+"\n").encode()
    received=b""
    while len(received)<len(expected):
        remaining=deadline-time.monotonic()
        require(remaining>0,"session timeout at "+phase)
        ready,_,_=select.select([child.stdout],[],[],remaining)
        require(bool(ready),"session timeout at "+phase)
        part=os.read(child.stdout.fileno(),1)
        require(bool(part),"session exited at "+phase)
        received+=part
        require(expected.startswith(received),"session marker mismatch at "+phase)
    print(expected.decode().strip(),flush=True)


def check_session_changes(token,second_token,second,album,photos,videos):
    require(admitted(),"session contract requires disposable hosted runner")
    owner=valid_id(json_call("GET","/users/me",token=token)["id"])
    viewer=valid_id(json_call("GET","/users/me",token=second_token)["id"])
    require(owner!=viewer,"session accounts must differ")
    route="/albums/"+album
    payload={"key":second["key"],"album":album,"ownAlbum":second["album"],
             "ownPhoto":second["photo"],"photos":photos[:54],
             "videos":[asset for asset,_ in videos[:13]]}
    child=subprocess.Popen(
        ["node","--experimental-transform-types",str(Path(__file__).with_name("session-client-contract.ts"))],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
    deadline=time.monotonic()+180
    try:
        session_exchange(child,"baseline",deadline,payload)
        grant=json_call("PUT",route+"/users",token=token,
                        data={"albumUsers":[{"userId":viewer,"role":"viewer"}]})
        require(grant["id"]==album and any(row["user"]["id"]==viewer and
                row["role"]=="viewer" for row in grant["albumUsers"]),"session album grant mismatch")
        session_exchange(child,"album-granted",deadline)
        status,_,_=request("DELETE",route+"/user/"+viewer,token=token)
        require(status==204,"session album revoke failed")
        session_exchange(child,"album-revoked",deadline)
        grant=json_call("POST","/partners",expected=201,token=token,data={"sharedWithId":viewer})
        require(grant["id"]==viewer and grant["inTimeline"] is False,"session partner grant mismatch")
        def set_timeline(enabled):
            row=json_call("PUT","/partners/"+owner,token=second_token,data={"inTimeline":enabled})
            require(row["id"]==owner and row["inTimeline"] is enabled,"session timeline mismatch")
        set_timeline(True)
        session_exchange(child,"partner-visible",deadline)
        set_timeline(False)
        session_exchange(child,"partner-hidden",deadline)
        status,_,_=request("DELETE","/partners/"+viewer,token=token)
        require(status==204,"session partner revoke failed")
        session_exchange(child,"partner-revoked",deadline)
        child.stdin.close()
        require(child.wait(timeout=max(0.1,deadline-time.monotonic()))==0,"session child failed")
        require(child.stdout.read(1)==b"","unexpected session output")
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=5)
        child.stdin.close()
        child.stdout.close()
    print("PASS same client across album and partner permission changes",flush=True)


def client_contract(key, limited, wrong, album, photos, phase, videos=None, people=None, second=None):
    # Credentials travel only through a private stdin pipe, never argv,
    # environment, files or raw child output. Report only fixed stage names.
    result = subprocess.run(
        ["node", "--experimental-transform-types",
         str(Path(__file__).with_name("client-contract.ts"))],
        input=json.dumps({"key":key,"limited":limited,"wrong":wrong,
                          "album":album,"photos":photos,"phase":phase,"videos":videos or [],"people":people or [],"second":second}),
        capture_output=True,text=True,timeout=90,check=False)
    marker = "PASS client " + ("active contract" if phase == "active" else "revoked key")
    if result.returncode != 0 or result.stdout.strip() != marker:
        stages = ("admission","fixture-input","version","albums","timeline",
                  "favorites","album-photos","people-video","person-photos","person-images","video-pages","images",
                  "permission-errors","account-isolation","revoked")
        stage = next((name for name in stages
                      if "FAIL client stage "+name in result.stderr.splitlines()),"unknown")
        raise ContractError("app client integration failed at "+stage)
    print(marker,flush=True)


def run():
    ready()
    print("PASS exact server version 3.4.2",flush=True)
    admin_password, user_password = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    json_call("POST", "/auth/admin-sign-up", expected=201,
              data={"name":"Fixture administrator","email":"admin@example.invalid","password":admin_password})
    admin = login("admin@example.invalid", admin_password, True)
    user = json_call("POST", "/admin/users", expected=201, token=admin,
              data={"name":"Fixture viewer","email":"viewer@example.invalid","password":user_password,
                    "isAdmin":False,"notify":False,"shouldChangePassword":False})
    require(user["isAdmin"] is False,"fixture viewer unexpectedly admin")
    token = login("viewer@example.invalid", user_password, False)
    print("PASS disposable non-admin account",flush=True)
    photos = []
    # 53 timeline photos (52 favorites), one archive and one hidden.
    for seed in range(1,56):
        visibility = "archive" if seed==54 else "hidden" if seed==55 else "timeline"
        favorite = seed<=53 and seed!=2
        result = json_call("POST","/assets",expected=201,token=token,
                           multipart=fixture_upload(seed,visibility,favorite))
        photos.append(valid_id(result["id"]))
    # Album includes archived asset; hidden asset must never appear in app-shaped search.
    album = json_call("POST","/albums",expected=201,token=token,
                      data={"albumName":"Synthetic album","assetIds":photos[:54]})
    album_id = valid_id(album["id"])
    require(len(set(photos))==55,"duplicate uploaded asset IDs")
    videos=[]
    for seed in range(1,15):
        multipart, duration=video_fixture(seed)
        result=json_call("POST","/assets",expected=201,token=token,multipart=multipart)
        videos.append((valid_id(result["id"]),duration))
    require(len({asset for asset,_ in videos})==14 and not set(photos).intersection(asset for asset,_ in videos),
            "duplicate uploaded video IDs")
    key_id, key = create_key(token,PERMISSIONS)
    limited_id, limited = create_key(token,["album.read"])
    require(key!=limited,"key collision")
    print("PASS synthetic fixtures and exact scoped keys",flush=True)
    albums = json_call("GET","/albums",key=key)
    require(len(albums)==1 and albums[0]["id"]==album_id,"unexpected albums")
    detail = json_call("GET","/albums/"+album_id,key=key)
    require(detail["id"]==album_id and detail["assetCount"]==54,"unexpected album detail")
    timeline = {"visibility":{"eq":"timeline"}}
    search(key,timeline,list(reversed(photos[:53])),size=12)
    search(key,{**timeline,"isFavorite":{"eq":True}},list(reversed([photos[0]]+photos[2:53])),size=12)
    search(key,{"visibility":{"in":["timeline","archive"]},"albumIds":{"any":[album_id]}},
           list(reversed(photos[:54])),size=12)
    video_metadata_ready(key,videos[:13])
    search(key,timeline,[asset for asset,_ in reversed(videos[:13])],media_type="VIDEO",size=12)
    people = json_call("GET","/people",key=key)
    require(isinstance(people["people"],list) and people["people"]==[],"unexpected people fixture")
    print("PASS album, timeline cursor, favorite, visibility, video cursor and empty people reads",flush=True)
    for position in (0,3,5):
        image_ready(key,photos[position],"preview")
    people=create_people(token,photos)
    print("PASS synthetic manual person and face fixtures",flush=True)
    check_people(key,people,photos)
    print("PASS visible people, timeline person filters and generated person thumbnails",flush=True)
    image_ready(key,photos[0],"thumbnail")
    image_ready(key,photos[0],"preview")
    print("PASS generated thumbnail and preview",flush=True)
    wrong = secrets.token_urlsafe(32)
    second_token,second_key_id,second=isolated_account(admin,key,album_id,photos,people)
    print("PASS independent account API isolation",flush=True)
    check_video_ranges(videos[0][0],key,limited,wrong,second["key"])
    client_contract(key, limited, wrong, album_id, photos, "active", videos, people, second)
    check_shared_album(token,key,second_token,second,album_id,photos)
    check_partner_sharing(token,key,second_token,second,album_id,photos,videos)
    check_session_changes(token,second_token,second,album_id,photos,videos)
    status,_,_=request("DELETE","/api-keys/"+second_key_id,token=second_token)
    require(status==204,"second key revocation failed")
    denied("GET","/albums",key=second["key"])
    denied("GET","/albums")
    denied("GET","/albums",key=secrets.token_urlsafe(32))
    denied("POST","/search/metadata",key=limited,
           data={"filter":{"type":{"eq":"IMAGE"},**timeline},"size":2})
    denied("GET",f"/assets/{photos[0]}/thumbnail?size=thumbnail",key=limited)
    denied("GET","/people",key=limited)
    denied("GET","/people/"+people[0]+"/thumbnail",key=limited)
    denied("PUT","/people/"+people[0],key=key,data={"name":"Not permitted"})
    denied("GET","/admin/users",key=key)
    denied("GET",f"/assets/{photos[0]}/original",key=key)
    # Attempt only a harmless change to a known synthetic asset, expected denied.
    denied("PUT","/assets/"+photos[0],key=key,data={"isFavorite":False})
    for target in (key_id,limited_id):
        status,_,_=request("DELETE","/api-keys/"+target,token=token)
        require(status==204,"key revocation failed")
    denied("GET","/albums",key=key)
    denied("GET","/albums",key=limited)
    video_range(videos[0][0],0,key=key,denied_access=True)
    client_contract(key, limited, wrong, album_id, photos, "revoked", videos, people)
    print("PASS missing permissions, wrong key, write/admin rejection and revocation",flush=True)


def admitted():
    return (os.environ.get("GITHUB_ACTIONS")=="true" and
            os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted" and
            os.environ.get("GITHUB_EVENT_NAME")=="workflow_dispatch" and
            os.environ.get("GITHUB_REPOSITORY")=="Manantra/Immich-Vega-TV" and
            os.environ.get("GITHUB_REF")=="refs/heads/feature/immich-photo-mvp" and
            os.environ.get("IMMICH_HOSTED_CONTRACT_APPROVED")=="1")


if __name__=="__main__":
    if not admitted():
        sys.exit("Refusing non-disposable contract execution.")
    try:
        run()
    except ContractError as error:
        sys.exit("FAIL: "+str(error))
    except Exception as error:
        # Never include arbitrary server responses or exception repr/tracebacks.
        sys.exit("FAIL unexpected contract error: "+type(error).__name__)
