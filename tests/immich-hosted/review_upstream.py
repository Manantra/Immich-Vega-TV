"""Require a new deliberate review if upstream release/advisory metadata changes."""
import json
import sys
import subprocess
from pathlib import Path

BASE = "https://api.github.com/repos/immich-app/immich"
MAX_BYTES = 4 * 1024 * 1024


def fetch(path):
    # Use the platform curl trust backend; no curlrc, proxy, redirects,
    # credentials, or certificate-verification overrides.
    result = subprocess.run(
        ["curl", "-q", "--fail", "--silent", "--proto", "=https",
         "--noproxy", "*", "--connect-timeout", "10", "--max-time", "20",
         "--max-filesize", str(MAX_BYTES), "--header", "Accept: application/vnd.github+json",
         "--user-agent", "Immich-Vega-disposable-contract",
         "--write-out", "\n%{http_code}\n%header{link}", BASE + path],
        capture_output=True, timeout=25, check=True,
    )
    body, status, link = result.stdout.rsplit(b"\n", 2)
    if status != b"200" or b'rel="next"' in link or len(body) > MAX_BYTES:
        raise ValueError("unexpected upstream status, pagination or size")
    return json.loads(body)


def normalized_advisories(rows):
    return sorted([{
        "id":row["ghsa_id"], "published":row["published_at"], "updated":row["updated_at"],
        "affected":[{"range":v["vulnerable_version_range"],
                     "patched":(v.get("first_patched_version") or {}).get("identifier")}
                    for v in row["vulnerabilities"]]
    } for row in rows], key=lambda row:row["id"])


def check(review, release, rows):
    if (release["tag_name"]!=review["tag"] or release["draft"] or release["prerelease"]):
        raise ValueError("upstream release changed")
    digests=[a["digest"] for a in release["assets"] if a["name"]=="docker-compose.yml"]
    if digests!=["sha256:"+review["compose_sha256"]]:
        raise ValueError("upstream compose changed")
    if normalized_advisories(rows)!=review["advisories"]:
        raise ValueError("upstream advisory review changed")


if __name__=="__main__":
    try:
        review=json.loads(Path(__file__).with_name("upstream-review.json").read_text())
        check(review,fetch("/releases/latest"),fetch("/security-advisories?per_page=100"))
    except Exception:
        sys.exit("Upstream verification failed or review drifted; manual review required.")
    print("PASS pinned release and reviewed advisory metadata unchanged.")
