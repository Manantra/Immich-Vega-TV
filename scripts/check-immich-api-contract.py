#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Audit reviewed public Immich OpenAPI releases offline; never contact an Immich server."""
import argparse
import hashlib
import json
from pathlib import Path

PINS = {
    "2.7.5": "d7ba086910c9131e38420531bf535c52d9e128c4a9e9299207371be97d180aac",
    "3.2.0": "51719f0b6573ca75eb51834b01a7fdb9e963c9d60fcce813f10c1463a987b866",
    "3.4.2": "b5e0f4cfb68471edd5d57e2fc481cac1f4fb9e1e67124574f9c8f4e0e13d1be4",
}
# Only the read operations currently used by client.ts. Metadata search is
# read-only despite POST. Do not add private video playback to this list.
OPERATIONS = (
    ("/server/version", "get", None, (), "ServerVersionResponseDto"),
    ("/albums", "get", "album.read", (), "AlbumResponseDto[]"),
    ("/albums/{id}", "get", "album.read", ("id",), "AlbumResponseDto"),
    ("/search/metadata", "post", "asset.read", (), "SearchResponseDto"),
    ("/people", "get", "person.read", ("page", "size", "withHidden"), "PeopleResponseDto"),
    ("/people/{id}/thumbnail", "get", "person.read", ("id",), "binary"),
    ("/assets/{id}/thumbnail", "get", "asset.view", ("id", "size"), "binary"),
)
FIELDS = {
    "ServerVersionResponseDto": ("major", "minor", "patch"),
    "AlbumResponseDto": ("id", "albumName", "assetCount", "albumThumbnailAssetId"),
    "MetadataSearchDto": ("type", "page", "size", "visibility", "isFavorite", "albumIds", "personIds"),
    "SearchResponseDto": ("assets",),
    "SearchAssetResponseDto": ("items", "nextPage"),
    "AssetResponseDto": ("id", "type", "originalFileName", "fileCreatedAt", "duration"),
    "PeopleResponseDto": ("people", "hasNextPage"),
    "PersonResponseDto": ("id", "name", "isHidden"),
}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def schema_ref(name):
    return {"$ref": "#/components/schemas/" + name}

# Validate the actual modern request shape, not just legacy DTO names.
MODERN_FIELDS = {
    "MetadataSearchDto": {"filter": schema_ref("SearchFilter"), "orderBy": schema_ref("SearchOrder"), "cursor": {"type": "string", "minLength": 1}},
    "SearchFilter": {"type": schema_ref("EnumFilterAssetType"), "visibility": schema_ref("EnumFilterAssetVisibility"),
                     "albumIds": schema_ref("IdsFilter"), "personIds": schema_ref("IdsFilter"), "isFavorite": schema_ref("BoolFilter")},
    "IdsFilter": {"any": {"type": "array", "minItems": 1}},
    "BoolFilter": {"eq": {"type": "boolean"}},
    "EnumFilterAssetType": {"eq": schema_ref("AssetTypeEnum")},
    "EnumFilterAssetVisibility": {"eq": schema_ref("AssetVisibility"), "in": {"type": "array", "items": schema_ref("AssetVisibility")}},
    "SearchOrder": {"field": schema_ref("SearchOrderField"), "direction": schema_ref("AssetOrder")},
    "SearchAssetResponseDto": {"nextCursor": {"type": "string", "nullable": True}},
    "AssetResponseDto": {"visibility": schema_ref("AssetVisibility"), "isTrashed": {"type": "boolean"}, "isFavorite": {"type": "boolean"}},
}
MODERN_REQUIRED = {
    "SearchAssetResponseDto": {"items", "nextCursor"},
    "AssetResponseDto": {"visibility", "isTrashed", "isFavorite", "type"},
}
MODERN_ENUMS = {
    "AssetVisibility": {"timeline", "archive"},
    "AssetOrder": {"desc"},
    "SearchOrderField": {"fileCreatedAt"},
}

def audit_modern(schemas):
    for model, fields in MODERN_FIELDS.items():
        for name, expected in fields.items():
            actual = schemas[model]["properties"][name]
            require(not actual.get("deprecated") and actual.get("x-immich-state") != "Deprecated",
                    f"Modern field deprecated: {model}.{name}")
            require(all(actual.get(k) == v for k, v in expected.items()), f"Modern field shape changed: {model}.{name}")
    for model, required in MODERN_REQUIRED.items():
        require(required <= set(schemas[model]["required"]), f"Modern required response fields changed: {model}")
    for model, values in MODERN_ENUMS.items():
        require(values <= set(schemas[model]["enum"]), f"Modern enum changed: {model}")

def audit(spec, version):
    require(version in PINS and spec["info"]["version"] == version, "Unexpected version")
    require({"url": "/api"} in spec["servers"], "API prefix changed")
    components = spec["components"]
    require(components["securitySchemes"]["api_key"] == {
        "type": "apiKey", "in": "header", "name": "x-api-key",
    }, "API key security scheme changed")
    schemas = components["schemas"]
    permissions = set()
    for path, method, permission, sent, response in OPERATIONS:
        op = spec["paths"][path][method]
        require(op.get("x-immich-permission") == permission, f"Permission changed: {method} {path}")
        require(not op.get("deprecated") and op.get("x-immich-state") == "Stable", f"Operation state changed: {path}")
        if permission:
            permissions.add(permission)
            require({"api_key": []} in op["security"], f"No API key authentication: {path}")
        params = {p["name"]: p for p in op.get("parameters", [])}
        require(set(sent) <= params.keys(), f"Parameter missing: {path}")
        require(all(not p.get("required") or p["name"] in sent for p in params.values()), f"New required parameter: {path}")
        if method == "post":
            require(op["requestBody"]["content"]["application/json"]["schema"] == schema_ref("MetadataSearchDto"), "Metadata request changed")
        else:
            require(not op.get("requestBody"), f"Unexpected GET body: {path}")
        content = op["responses"]["200"]["content"]
        if response == "binary":
            require(content["application/octet-stream"]["schema"] == {"format": "binary", "type": "string"}, f"Image response changed: {path}")
        else:
            expected = {"items": schema_ref(response[:-2]), "type": "array"} if response.endswith("[]") else schema_ref(response)
            require(content["application/json"]["schema"] == expected, f"Response changed: {path}")
    deprecated = []
    for model, names in FIELDS.items():
        fields = schemas[model]["properties"]
        for name in names:
            require(name in fields, f"Missing field: {model}.{name}")
            if fields[name].get("deprecated") or fields[name].get("x-immich-state") == "Deprecated":
                deprecated.append(model + "." + name)
    if version.startswith("2."):
        require("assets" in schemas["AlbumResponseDto"]["properties"], "v2 album assets missing")
    for model, values in (
        ("AssetMediaSize", {"thumbnail", "preview"}),
        ("AssetVisibility", {"timeline"}),
        ("AssetTypeEnum", {"IMAGE", "VIDEO"}),
    ):
        require(values <= set(schemas[model]["enum"]), f"Enum changed: {model}")
    metadata = schemas["MetadataSearchDto"]
    require(not metadata.get("required"), "New required metadata-search fields")
    size = metadata["properties"]["size"]
    require(size["minimum"] <= 12 <= 50 <= size["maximum"], "Metadata page-size bounds changed")
    require(schemas["SearchAssetResponseDto"]["properties"]["nextPage"]["type"] == "string", "Page token type changed")
    duration = schemas["AssetResponseDto"]["properties"]["duration"]["type"]
    require(duration == ("string" if version.startswith("2.") else "integer"), "Duration type changed")
    modern = version in ("3.2.0", "3.4.2")
    if modern:
        audit_modern(schemas)
    return {
        "search_shape": "cursor" if modern else "legacy",
        "version": version,
        "endpoint_count": len(OPERATIONS),
        "minimum_permissions": sorted(permissions),
        "deprecated_legacy_fields": sorted(deprecated),
        "video_duration_type": duration,
        "scope": "public schema review only; no runtime compatibility claim",
    }

def checked_spec(path, version):
    data = path.read_bytes()
    require(len(data) <= 8 * 1024 * 1024, "Unexpected spec size")
    require(hashlib.sha256(data).hexdigest() == PINS[version], "Reviewed spec digest mismatch")
    return json.loads(data)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Contains the three pinned vVERSION.json files")
    args = parser.parse_args()
    reports = []
    for version in PINS:
        reports.append(audit(checked_spec(args.directory / f"v{version}.json", version), version))
    print(json.dumps(reports, indent=2))

if __name__ == "__main__":
    main()
