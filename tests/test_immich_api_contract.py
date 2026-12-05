#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

loader = importlib.util.spec_from_file_location(
    "contract", Path(__file__).resolve().parents[1] / "scripts/check-immich-api-contract.py"
)
contract = importlib.util.module_from_spec(loader)
loader.loader.exec_module(contract)

def fixture(version="2.7.5"):
    # Synthetic reduced document; no upstream schema or credentials in Git.
    schemas = {
        name: {"properties": {field: {} for field in fields}}
        for name, fields in contract.FIELDS.items()
    }
    schemas["AlbumResponseDto"]["properties"]["assets"] = {"type": "array"}
    schemas["MetadataSearchDto"]["properties"]["size"] = {"minimum": 1, "maximum": 1000}
    schemas["SearchAssetResponseDto"]["properties"]["nextPage"] = {"type": "string"}
    schemas["AssetResponseDto"]["properties"]["duration"] = {
        "type": "string" if version.startswith("2.") else "integer"
    }
    for model, values in (
        ("AssetMediaSize", ["thumbnail", "preview", "original"]),
        ("AssetVisibility", ["timeline"]),
        ("AssetTypeEnum", ["IMAGE", "VIDEO"]),
    ):
        schemas[model] = {"enum": values}
    if version.startswith("3."):
        for model, fields in contract.MODERN_FIELDS.items():
            schemas.setdefault(model, {"properties": {}})["properties"].update(copy.deepcopy(fields))
        for model, fields in contract.MODERN_REQUIRED.items():
            schemas[model]["required"] = sorted(fields)
        for model, values in contract.MODERN_ENUMS.items():
            schemas[model] = {"enum": sorted(values)}
    paths = {}
    for path, method, permission, sent, response in contract.OPERATIONS:
        op = {"x-immich-state": "Stable", "parameters": [
            {"name": name, "required": name == "id"} for name in sent
        ]}
        if permission:
            op.update({"x-immich-permission": permission, "security": [{"api_key": []}]})
        if method == "post":
            op["requestBody"] = {"content": {"application/json": {
                "schema": contract.schema_ref("MetadataSearchDto")}}}
        if response == "binary":
            content = {"application/octet-stream": {"schema": {"format": "binary", "type": "string"}}}
        else:
            schema = {"items": contract.schema_ref(response[:-2]), "type": "array"} if response.endswith("[]") else contract.schema_ref(response)
            content = {"application/json": {"schema": schema}}
        op["responses"] = {"200": {"content": content}}
        paths[path] = {method: op}
    return {"info": {"version": version}, "servers": [{"url": "/api"}],
            "paths": paths, "components": {"schemas": schemas, "securitySchemes": {
                "api_key": {"type": "apiKey", "in": "header", "name": "x-api-key"}}}}

class ContractTests(unittest.TestCase):
    def test_exact_permissions_and_deprecation_reporting(self):
        for version in contract.PINS:
            document = fixture(version)
            if version.startswith("3."):
                document["components"]["schemas"]["MetadataSearchDto"]["properties"]["page"]["deprecated"] = True
            report = contract.audit(document, version)
            self.assertEqual(report["endpoint_count"], 7)
            self.assertEqual(report["minimum_permissions"], ["album.read", "asset.read", "asset.view", "person.read"])
            self.assertEqual(report["deprecated_legacy_fields"], ["MetadataSearchDto.page"] if version.startswith("3.") else [])
            self.assertIn("no runtime compatibility claim", report["scope"])
            self.assertEqual(report["search_shape"], "cursor" if version.startswith("3.") else "legacy")

    def test_refuses_new_permission_or_missing_key_auth(self):
        for change in ({"x-immich-permission": "asset.delete"}, {"security": [{"cookie": []}]}):
            spec = fixture()
            spec["paths"]["/search/metadata"]["post"].update(change)
            with self.assertRaises(ValueError):
                contract.audit(spec, "2.7.5")

    def test_refuses_missing_endpoint_new_required_input_or_missing_field(self):
        base = fixture()
        variants = [copy.deepcopy(base) for _ in range(3)]
        del variants[0]["paths"]["/people"]
        variants[1]["paths"]["/albums"]["get"]["parameters"].append({"name": "new", "required": True})
        del variants[2]["components"]["schemas"]["SearchAssetResponseDto"]["properties"]["nextPage"]
        for document in variants:
            with self.assertRaises((ValueError, KeyError)):
                contract.audit(document, "2.7.5")

    def test_refuses_changed_image_or_search_contract(self):
        base = fixture()
        variants = [copy.deepcopy(base) for _ in range(3)]
        variants[0]["components"]["schemas"]["AssetMediaSize"]["enum"].remove("preview")
        variants[1]["components"]["schemas"]["MetadataSearchDto"]["required"] = ["new"]
        variants[2]["components"]["schemas"]["AssetResponseDto"]["properties"]["duration"]["type"] = "object"
        for document in variants:
            with self.assertRaises(ValueError):
                contract.audit(document, "2.7.5")

    def test_refuses_missing_or_changed_modern_filters_cursors_and_required_visibility(self):
        for version in ("3.2.0", "3.4.2"):
            base = fixture(version)
            variants = [copy.deepcopy(base) for _ in range(5)]
            del variants[0]["components"]["schemas"]["SearchFilter"]["properties"]["visibility"]
            variants[1]["components"]["schemas"]["MetadataSearchDto"]["properties"]["cursor"]["type"] = "integer"
            variants[2]["components"]["schemas"]["SearchAssetResponseDto"]["properties"]["nextCursor"]["nullable"] = False
            variants[3]["components"]["schemas"]["AssetResponseDto"]["required"].remove("isTrashed")
            variants[4]["components"]["schemas"]["IdsFilter"]["properties"]["any"]["deprecated"] = True
            for document in variants:
                with self.assertRaises((ValueError, KeyError)):
                    contract.audit(document, version)

    def test_pinned_input_hash_must_match_before_parsing(self):
        data = json.dumps(fixture()).encode()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "spec.json"
            path.write_bytes(data)
            with patch.dict(contract.PINS, {"2.7.5": hashlib.sha256(data).hexdigest()}):
                self.assertEqual(contract.checked_spec(path, "2.7.5"), fixture())
                path.write_bytes(data + b" ")
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    contract.checked_spec(path, "2.7.5")

if __name__ == "__main__":
    unittest.main()
