# Release licensing preparation (draft, not clearance)

Review date: 2026-12-03. The application's existing GPL-3.0 license is unchanged.
No Appstore submission or new agreement acceptance is authorized by this document.

## Verified transport inputs

| Component | Pinned input | Upstream license |
| --- | --- | --- |
| curl/libcurl | 8.23.0 | [curl license](https://curl.se/docs/copyright.html) |
| OpenSSL | 3.5.10 | [Apache-2.0](https://www.openssl-library.org/source/license/) |
| Mozilla public CA extract | 2026-11-05 | [MPL-2.0](https://curl.se/docs/caextract.html) |

The original curl COPYING and OpenSSL LICENSE.txt are taken directly from the
hash-pinned release archives. Mozilla's official [plain-text MPL-2.0](https://www.mozilla.org/media/MPL/2.0/index.f75d2927d3c1.txt)
is pinned separately. See [Mozilla's license](https://www.mozilla.org/MPL/2.0/)
for source availability and notice obligations. The public CA extract remains
unmodified; its header identifies the Mozilla source and conversion tool,
but the exact preferred-form source revision must still be established.

Generate a local, non-distributable draft evidence directory using the existing
verified upstream archives and CA asset:

```bash
mkdir -p .vega-local/license-review
curl --proto '=https' --proto-redir '=https' -fsSL --max-time 25 \
  https://www.mozilla.org/media/MPL/2.0/index.f75d2927d3c1.txt \
  -o .vega-local/license-review/MPL-2.0.txt
python3 scripts/collect-transport-license-evidence.py \
  .vega-local/transport-upstream \
  .vega-local/ImmichVegaTV/assets/immich-public-ca.pem \
  .vega-local/license-review/MPL-2.0.txt \
  .vega-local/license-review/evidence
(cd .vega-local/license-review/evidence && shasum -a 256 -c SHA256SUMS)
```

The collector is offline, rejects a pre-existing destination, verifies the
input hashes before writing evidence, and preserves original license bytes.
The script does not copy SDK binaries, accept terms, publish anything, or stage
assets in a VPKG. The local six-file collection and every listed digest were
verified on the M4 Mac. Five regression tests passed and are included in CI.

## Outstanding release gates

The transport evidence is deliberately incomplete. Before distributing an
actual package:

- Establish the exact corresponding-source delivery method for the app and
  linked dependencies, including the build scripts and pinned source versions.
  Preserve applicable copyright, attribution, and third-party notices.
- Establish the matching Mozilla CA source revision and source-availability
  mechanism; the converted PEM and MPL text alone do not prove compliance.
- Inventory actual bundled JavaScript and native dependencies, including
  React, React Native, Amazon SDK packages, static runtime libraries, and
  transitive components. Do not equate every installed development dependency
  with code actually shipped in the bundle. Inspect notices and licenses of
  the precise shipped versions.
- Resolve the compatibility of GPL-3.0 obligations and Amazon's applicable SDK
  and Appstore distribution terms for the actual linked and delivered work.
  Do not assume either an outright GPL prohibition or blanket permission.
  No relicensing or license exception is proposed without rights verification.
- Review distribution and trademark requirements, and codec/patent questions
  for the synthetic H.264 demo and intended video playback.
- Only after these gates are resolved, assemble user-accessible complete
  notices, verify them in all three actual packages, and establish the source
  delivery process. A successful ABI validation is not licensing approval.

These are engineering review notes, not a legal opinion or a release grant.
The current app is a development build. Live login remains gated separately.

## Generated JavaScript bundle inventory — 2026-12-03

The previous actual main-app build, with native module 0.0.2 and SDK 2.0.15159,
was inspected using the generated Metro source map, installed package metadata,
lockfile and SDK system-bundle metadata. Generate the local evidence with:

```bash
python3 scripts/inventory-vega-bundle.py .vega-local/ImmichVegaTV \
  > .vega-local/license-review/bundle-inventory.json
```

The report contains relative package paths, exact installed and lockfile
versions, declared license fields, license/notice filenames and hashes, and
hashes of both bundle files, source map, lockfile and system metadata. It does
not export source-map contents, Amazon license contents, credentials or SDK
binaries. It is not a full SBOM, does not prove that every mapped source
survives minification, and is not a complete license or provenance review.
Unknown source-map layouts and mismatching installed system package versions
are rejected. Five synthetic regression tests passed and are included in CI.

The actual source map lists 58 sources: 41 attributed to eight installed
package instances, 16 project/generated-project sources and one Metro
prelude. Packages seen only in the installed dependency tree are not counted.

| Mapped package | Installed version | Mapped sources | License evidence |
| --- | --- | ---: | --- |
| @babel/runtime | 7.29.17 | 30 | MIT; LICENSE present |
| @react-native/js-polyfills | 0.83.0 | 2 | MIT declared; separate license file absent in this installed package |
| base64-js | 1.5.1 | 1 | MIT; LICENSE present |
| eventemitter3 | 4.0.7 | 1 | MIT; LICENSE present |
| @amazon-devices/kepler-compatibility-metro-config | 0.0.7 | 1 | Amazon Program Materials License Agreement referenced in LICENSE |
| @amazon-devices/keplerscript-turbomodule-api | 1.2.5 | 3 | Amazon Program Materials License Agreement referenced in LICENSE |
| @amazon-devices/react-native-kepler | 4.0.2+rn0.83.0 | 1 | Amazon Program Materials License Agreement referenced in LICENSE |
| @amazon-devices/immichtransport | 0.0.2 | 2 | Generated package has no license field or root license file; own tracked sources retain GPL-3.0-only headers, generated SDK material and linked libraries need separate review |

The SDK reports five system dependencies, distinct from locally mapped
application code:

| Referenced system package | SDK-reported installed version |
| --- | --- |
| @amazon-devices/react-native-kepler | 4.0.2+rn0.83.0 |
| @react-native-async-storage/async-storage (Amazon alias) | 2.1.9000000002+1.23.1 |
| @amazon-devices/react-native-w3cmedia | 2.3.5 |
| @amazon-devices/kepler-media-controls | 1.0.27 |
| @amazon-devices/keplermediadescriptor | 1.1.17 |

All five installed system packages contain LICENSE files referencing the
Amazon [Program Materials License Agreement](https://developer.amazon.com/support/legal/pml).
The SDK reports the longer installed build-metadata versions of React Native
Kepler and async-storage; the npm lockfile stores their versions without
those suffixes. The report retains both rather than silently normalizing
them. React and React Native are installed dependencies but are not listed
as separate packages in the application source map. The contents of the
referenced OS system bundles were not audited.

For each of aarch64, armv7 and x86_64 the official VPT dump command extracted
bundle/index.bundle and bundle/index.hermes.bundle, and both were byte-equal
to the local generated bundle files. The extracted app config's systemBundles
matched the generated system-bundle config and its mainBundle was
index.hermes.bundle. The local report is therefore tied to the inspected
bundle files, not a generic npm inventory. It is still necessary to preserve
build-to-source-map provenance for release and audit the native link inputs
and their licenses, including the SDK runtime archives.

The missing upstream polyfills MIT notice must be obtained from its matching
source revision. Preserve all relevant open-source notices and resolve
Amazon terms and generated-module licensing before packaging notices for
distribution. The inventory does not change or interpret Amazon's terms,
grant a redistribution right, or establish that the combination is GPL
compatible. No application binary was rebuilt or distributed in this step.
