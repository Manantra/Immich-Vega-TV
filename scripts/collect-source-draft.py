#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Create local deterministic OPEN-SOURCE-ONLY draft; never a release grant."""
import argparse
import base64
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
def load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / file)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

transport = load("transport", "collect-transport-license-evidence.py")
mit = load("mit", "collect-vega-mit-notices.py")
ca_source = load("ca_source", "verify-ca-source.py")
NPM = {
    "node_modules/@babel/runtime": ("runtime-7.29.17.tgz", "83d2b5c4a0ebbcbd673ed7c89502d779fb39b1911162f8f0b878930f0eb23de4"),
    "node_modules/base64-js": ("base64-js-1.5.1.tgz", "b1b7a945b52685269083425216d6597e33d97bf21699d656e92fdb3eb5210a85"),
    "node_modules/eventemitter3": ("eventemitter3-4.0.7.tgz", "703cdecfa6951d9ad258f615ab96895750add3cb2d95e3727837b78709975de8"),
    "node_modules/@react-native/metro-config/node_modules/@react-native/js-polyfills": ("js-polyfills-0.83.0.tgz", "d6eb8965a58f305db37fb7e8e42f7ee29da2ea79d1e2165d6b0ae90882508de1"),
}

def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])

def verify_npm(project, npm_dir):
    lock = json.loads((project / "package-lock.json").read_text())["packages"]
    mapping = json.loads((project / "build/debugging/Release/srcmap/index.bundle.map").read_text())
    sources = [(project / s).resolve(strict=True) for s in mapping["sources"] if s != "__prelude__"]
    records = []
    for path, (name, sha) in sorted(NPM.items()):
        archive = npm_dir / name
        data = archive.read_bytes()
        if hashlib.sha256(data).hexdigest() != sha:
            raise ValueError("Unreviewed npm archive: " + name)
        meta = lock[path]
        sri = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode("ascii")
        if meta["integrity"] != sri:
            raise ValueError("npm lock integrity mismatch: " + name)
        location = project / path
        matched = [s for s in sources if s.is_relative_to(location)]
        if not matched:
            raise ValueError("No matching mapped sources: " + name)
        with tarfile.open(archive, "r:gz") as stream:
            for source in matched:
                member = stream.getmember("package/" + source.relative_to(location).as_posix())
                if not member.isfile() or stream.extractfile(member).read() != source.read_bytes():
                    raise ValueError("npm mapped source mismatch: " + name)
        records.append({"archive": name, "sha256": sha, "integrity": sri,
                        "mapped_files": len(matched), "version": meta["version"]})
    return records

def source_snapshot(commit, project, native):
    if not re.fullmatch(r"[a-f0-9]{40}", commit) or git("rev-parse", commit).decode().strip() != commit:
        raise ValueError("Supply exact source commit SHA")
    data = git("archive", "--format=tar", "--prefix=immich-vega-tv/", commit)
    checked = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as stream:
        for member in stream.getmembers():
            if member.isdir():
                continue
            if not member.isfile():
                raise ValueError("Unexpected non-regular tracked source")
            name = member.name.removeprefix("immich-vega-tv/")
            parts = Path(name).parts
            if any(p in (".vega-local", "node_modules", ".git", "build", "dist") for p in parts) or Path(name).suffix in (".vpkg", ".key", ".pem", ".log"):
                raise ValueError("Unexpected tracked artifact: " + name)
            candidates = []
            if name.startswith("src/"):
                candidates.append(project / "immich-app" / name.removeprefix("src/"))
            if name == "native/transport/session/ImmichNativeApp.tsx":
                candidates.append(project / "immich-app/ImmichNativeApp.tsx")
            if name.startswith("native/transport/session/ImmichTransport."):
                suffix = Path(name).suffix
                folder = "src/turbo-modules" if suffix == ".ts" else "kepler/turbo-modules"
                candidates.append(native / folder / Path(name).name)
            if name in (
                "native/transport/HttpsTransport.cpp", "native/transport/HttpsTransport.h",
                "native/transport/session/Session.cpp", "native/transport/session/Session.h",
                "native/transport/Curl.cmake", "native/transport/OpenSSL.cmake",
            ):
                candidates.append(ROOT / name)
            for candidate in candidates:
                if candidate.read_bytes() != stream.extractfile(member).read():
                    raise ValueError("Staged source differs from commit: " + name)
                checked += 1
    if checked < 1:
        raise ValueError("No staged project source matched")
    return data, checked

def write_archive(output, files):
    if output.exists() or output.is_symlink():
        raise ValueError("Refusing existing output")
    for name in files:
        p = Path(name)
        if p.is_absolute() or ".." in p.parts or not p.parts:
            raise ValueError("Unsafe output archive path")
    manifest = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n"
                       for name, data in sorted(files.items()))
    if "SHA256SUMS" in files:
        raise ValueError("Manifest path already present")
    files = dict(files, SHA256SUMS=manifest.encode("ascii"))
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as scratch:
        temp = Path(scratch) / "draft.tar.gz"
        with temp.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for name, data in sorted(files.items()):
                    entry = tarfile.TarInfo(name)
                    entry.size = len(data)
                    entry.mode = 0o644
                    entry.mtime = 0
                    archive.addfile(entry, io.BytesIO(data))
        # Atomically publish without replacing an existing file.
        os.link(temp, output)
    return hashlib.sha256(output.read_bytes()).hexdigest()

def collect(project, native, upstream, review, commit, output):
    project, native = project.resolve(strict=True), native.resolve(strict=True)
    snapshot, checked = source_snapshot(commit, project, native)
    npm_dir = review / "npm-upstream"
    npm = verify_npm(project, npm_dir)
    inventory = mit.bundle.inventory(project)
    ca_file = project / "assets/immich-public-ca.pem"
    files = {
        "project/immich-vega-tv.tar": snapshot,
        "public-ca/immich-public-ca.pem": ca_file.read_bytes(),
    }
    for name, _, expected in transport.sources.RELEASES:
        data = (upstream / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Native source archive mismatch")
        files["upstream/" + name] = data
    for entry in npm:
        files["npm/" + entry["archive"]] = (npm_dir / entry["archive"]).read_bytes()
    with tempfile.TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        transport.collect(upstream, ca_file, review / "MPL-2.0.txt", scratch / "transport")
        mit.collect(project, review / "polyfills-upstream", scratch / "mit")
        ca_source.reproduce(review / "ca-source", ca_file, scratch / "ca-source")
        for path in (scratch / "ca-source").iterdir():
            files["public-ca/source/" + path.name] = path.read_bytes()
        for group in ("transport", "mit"):
            for path in (scratch / group).iterdir():
                files["notices/" + group + "/" + path.name] = path.read_bytes()
    files["DRAFT.json"] = (json.dumps({
        "status": "OPEN-SOURCE-ONLY DRAFT; NOT COMPLETE CORRESPONDING SOURCE OR RELEASE CLEARANCE",
        "source_commit": commit,
        "checked_current_build_input_sources": checked,
        "bundle_evidence": inventory["sha256"],
        "npm_archives": npm,
        "public_ca_source": {"mozilla_commit": ca_source.MOZILLA_COMMIT,
                             "curl_converter_commit": ca_source.CURL_COMMIT,
                             "reproduced_bundle_sha256": ca_source.ca.SHA256},
        "limitations": [
            "No Amazon SDK binaries, generated SDK source, lockfile, private project assets or system bundles included.",
            "Public upstream release archives are unmodified and may contain their own published test fixtures.",
            "Native runtime source/notice obligations remain open; the pinned CA extract is reproduced from its exact source.",
            "No complete source-to-binary reproducibility or GPL corresponding-source compliance established.",
            "npm tarballs are published package artifacts, not necessarily preferred-form source trees.",
            "Amazon terms and release distribution rights remain unresolved. Do not distribute as a release.",
        ],
    }, indent=2, sort_keys=True) + "\n").encode("utf-8")
    print("Draft archive SHA256:", write_archive(output, files))
    print("Checked current project/native input files:", checked)
    print("Checked npm mapped source files:", sum(p["mapped_files"] for p in npm))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("project", "native", "upstream", "review"):
        parser.add_argument(name, type=Path)
    parser.add_argument("commit")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    collect(args.project, args.native, args.upstream, args.review, args.commit, args.output)
