"""Require a new deliberate review if upstream release/advisory metadata changes."""
import json
import os
import re
import sys
import subprocess
import time
from pathlib import Path

BASE = "https://api.github.com/repos/immich-app/immich"
MAX_BYTES = 4 * 1024 * 1024
ENDPOINTS = {"/releases/latest":"release", "/security-advisories?per_page=100":"advisories"}
# Only transient DNS, connect, partial transfer, timeout and receive failures.
RETRY_CURL = {5, 6, 7, 18, 28, 52, 55, 56}
RETRY_HTTP = {429, 500, 502, 503, 504}


class ReviewError(ValueError):
    """Fixed, non-sensitive diagnostic."""


def fetch(path, token=None):
    if path not in ENDPOINTS:
        raise ReviewError("unapproved metadata endpoint")
    label = ENDPOINTS[path]
    options = []
    header_input = None
    if token is not None:
        # Treat GitHub installation tokens as opaque credentials. New
        # ghs_APPID_JWT tokens contain dots and can exceed 512 bytes.
        # Validate only bounded Bearer header syntax, not JWT claims or
        # a legacy token length. The remote API validates authenticity.
        if (not isinstance(token,str) or not 1<=len(token)<=8192 or
                not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*",token)):
            raise ReviewError("invalid metadata token format")
        options = ["--header","@-"]
        header_input = ("Authorization: Bearer "+token+"\n").encode()
    child_env = {k:v for k,v in os.environ.items()
                 if k not in ("IMMICH_METADATA_TOKEN","GITHUB_TOKEN","GH_TOKEN")}
    for attempt in range(1, 3):
        # Optional scoped auth only via stdin; no curlrc, proxy, redirects or trust exceptions.
        # Inspect the status even for HTTP errors; never print response bodies.
        result = subprocess.run(
            ["curl", "-q", "--silent", "--proto", "=https",
             "--noproxy", "*", "--connect-timeout", "5", "--max-time", "10",
             "--max-filesize", str(MAX_BYTES), "--header", "Accept: application/vnd.github+json",
             "--user-agent", "Immich-Vega-disposable-contract",
             "--write-out", "\n%{http_code}\n%header{link}", *options, BASE + path],
            input=header_input, env=child_env, capture_output=True, timeout=12, check=False,
        )
        retry = False
        if result.returncode:
            reason = f"{label}: curl exit {result.returncode}"
            retry = result.returncode in RETRY_CURL
        else:
            try:
                body, status, link = result.stdout.rsplit(b"\n", 2)
                if len(status)!=3 or not status.isdigit():
                    raise ValueError()
                code = int(status)
            except ValueError:
                raise ReviewError(label+": invalid HTTP metadata") from None
            if code != 200:
                reason = f"{label}: HTTP {code}"
                retry = code in RETRY_HTTP
            elif b'rel="next"' in link or len(body) > MAX_BYTES:
                raise ReviewError(label+": unexpected pagination or size")
            else:
                try:
                    return json.loads(body)
                except (ValueError, UnicodeError):
                    raise ReviewError(label+": invalid JSON") from None
        if retry and attempt == 1:
            print("Metadata retry: "+reason,flush=True)
            time.sleep(2)
            continue
        raise ReviewError(reason)
    raise ReviewError(label+": retry exhausted")


def normalized_advisories(rows):
    return sorted([{
        "id":row["ghsa_id"], "published":row["published_at"], "updated":row["updated_at"],
        "affected":[{"range":v["vulnerable_version_range"],
                     "patched":(v.get("first_patched_version") or {}).get("identifier")}
                    for v in row["vulnerabilities"]]
    } for row in rows], key=lambda row:row["id"])


def check(review, release, rows):
    if (release["tag_name"]!=review["tag"] or release["draft"] or release["prerelease"]):
        raise ReviewError("upstream release changed")
    digests=[a["digest"] for a in release["assets"] if a["name"]=="docker-compose.yml"]
    if digests!=["sha256:"+review["compose_sha256"]]:
        raise ReviewError("upstream compose changed")
    if normalized_advisories(rows)!=review["advisories"]:
        raise ReviewError("upstream advisory review changed")


if __name__=="__main__":
    try:
        review=json.loads(Path(__file__).with_name("upstream-review.json").read_text())
        token=os.environ.pop("IMMICH_METADATA_TOKEN",None)
        if os.environ.get("GITHUB_ACTIONS")=="true":
            if not token:
                raise ReviewError("hosted metadata token missing")
        elif token is not None:
            raise ReviewError("metadata token only allowed in hosted workflow")
        check(review,fetch("/releases/latest",token),fetch("/security-advisories?per_page=100",token))
    except ReviewError as exc:
        sys.exit("Upstream verification failed: "+str(exc)+"; manual review required.")
    except Exception as exc:
        sys.exit("Upstream verification failed: "+type(exc).__name__+"; manual review required.")
    print("PASS pinned release and reviewed advisory metadata unchanged.")
