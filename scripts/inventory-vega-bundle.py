#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Read-only inventory of generated Vega bundle evidence; not a complete SBOM."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def inventory(project):
    project = project.resolve(strict=True)
    release = project / "build/lib/rn-bundles/Release"
    source_map = project / "build/debugging/Release/srcmap/index.bundle.map"
    mapping = read_json(source_map)
    if mapping.get("version") != 3 or mapping.get("sections") or mapping.get("sourceRoot"):
        raise ValueError("Unsupported source map layout")
    sources = mapping["sources"]
    if not isinstance(sources, list) or not sources or not all(isinstance(s, str) for s in sources):
        raise ValueError("Missing or invalid source list")
    lock_path = project / "package-lock.json"
    lock = read_json(lock_path)["packages"]
    counts = Counter()
    app_count = 0
    prelude_count = 0
    for name in sources:
        if name == "__prelude__":
            prelude_count += 1
            continue
        path = (project / name).resolve(strict=True)
        relative = path.relative_to(project)
        if not path.is_file():
            raise ValueError("Mapped source is not a file")
        if "node_modules" not in relative.parts:
            app_count += 1
            continue
        for parent in path.parents:
            if parent == project:
                raise ValueError("Cannot attribute dependency source")
            if (parent / "package.json").is_file():
                counts[parent.relative_to(project).as_posix()] += 1
                break
        else:
            raise ValueError("Cannot find dependency package")
    def package(path):
        location = (project / path).resolve(strict=True)
        location.relative_to(project)
        meta = read_json(location / "package.json")
        entry = lock.get(path, {})
        license_files = []
        for candidate in sorted(location.iterdir()):
            if (candidate.is_file() and not candidate.is_symlink() and
                    candidate.name.lower().startswith(("license", "copying", "notice"))):
                license_files.append({"name": candidate.name, "sha256": digest(candidate)})
        return {
            "package_path": path,
            "name": meta["name"],
            "installed_version": meta["version"],
            "lock_version": entry.get("version"),
            "declared_license": meta.get("license"),
            "license_files": license_files,
        }
    bundled = [dict(package(path), mapped_sources=count) for path, count in sorted(counts.items())]
    dependencies_path = release / "system-bundle-app-dependencies.json"
    config_path = release / "keplerscript-app-system-bundles-config.json"
    dependencies = read_json(dependencies_path)
    config = read_json(config_path)["systemBundles"]
    systems = []
    for name, version in sorted(dependencies.items()):
        if not isinstance(version, str) or not isinstance(name, str):
            raise ValueError("Unsupported system dependency metadata")
        path = (project / "node_modules" / name).resolve(strict=True)
        path.relative_to(project / "node_modules")
        record = package(path.relative_to(project).as_posix())
        if record["installed_version"] != version:
            raise ValueError("System dependency version mismatch")
        systems.append(dict(record, dependency_name=name, sdk_reported_version=version))
    return {
        "status": "draft evidence; not release clearance or full SBOM",
        "sha256": {name: digest(path) for name, path in (
            ("source_map", source_map), ("package_lock", lock_path),
            ("js_bundle", release / "index.bundle"),
            ("hermes_bundle", release / "index.hermes.bundle"),
            ("system_dependencies", dependencies_path), ("system_config", config_path))},
        "mapped_source_count": len(sources),
        "project_sources": app_count,
        "generated_preludes": prelude_count,
        "bundled_packages": bundled,
        "system_dependencies": systems,
        "system_bundles": config,
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    print(json.dumps(inventory(args.project), indent=2, sort_keys=True))
