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
