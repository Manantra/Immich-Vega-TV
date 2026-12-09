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
unmodified; its exact source and converter are verified in the final section below.

Generate a local draft evidence directory using the existing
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
- Preserve the verified matching Mozilla CA source and converter (see final
  section) and establish the source-availability mechanism for distribution.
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

## Native linkage inventory — 2026-12-03

The actual production module 0.0.2 was inspected for aarch64, armv7 and
x86_64, using the SDK-generated CMake/Ninja link fields, SHA-256 hashes of
explicit link inputs, resolved SDK package identities, compiler-driver
runtime requests and official LLVM ELF dynamic dependency output. Generate
local evidence using:

```bash
sdk="$HOME/vega/sdk/vega-sdk/main/2.0.15159/workspace/App/NativeRuntime/build/private/toolchain/aarch64/mac/bin/llvm-readelf"
python3 scripts/inventory-vega-native.py .vega-local/ImmichTransport "$sdk" \
  > .vega-local/license-review/native-inventory.json
```

Preserve the llvm-readelf executable name: the SDK provides it as a symbolic
link to llvm-readobj, and resolving the executable's final filename changes
its output format. The first parser attempt hit this difference; the corrected
collector passed all three architectures and five synthetic regression tests.

All three link commands list the following explicit archive/shared inputs:

| Input | Link input kind | Origin / SDK package version |
| --- | --- | --- |
| libcurl.a | static archive | pinned curl 8.23.0 |
| libssl.a | static archive | pinned OpenSSL 3.5.10 |
| libcrypto.a | static archive | pinned OpenSSL 3.5.10 |
| libturbomoduleAPI.a | static archive | VegaUIReact-TurboModuleAPI 1.x_vodka_libcpp.41277.0 |
| libJsonContainer.a | static archive | VodkaARNJsonContainer 1.0_libcpp.5142.0 |
| libLogger.a | static archive | VodkaARNLogger 1.0_libcpp.4968.0 |
| libkeplerscript.so | shared link input | VegaUIReact-TurboModuleAPI 1.x_vodka_libcpp.41277.0 |
| libapmf.so | shared link input | APMF2 2.0.120974.0 |

The link flags also request static libc++, libc++abi and libunwind, the
driver-selected static compiler runtime, and pthread/dl switches. They do
not alone identify every retained archive member or exact compiler-selected
runtime input. The ELF NEEDED entries confirm libkeplerscript.so,
libapmf.so, libc.so.6 and the architecture-specific dynamic loader in all
three modules; armv7 and x86_64 additionally list libm.so.6. These are direct
runtime dependencies, not a full inventory of the OS or transitive libraries.

For each architecture the actual main-app VPKG was inspected using VPT dump.
The extracted lib/<architecture>/libImmichTransport.so matched the
corresponding generated production module byte for byte. The evidence
therefore concerns the inspected packages, not just a planned link command.
The report remains local and does not contain proprietary library bytes or
absolute local paths.

The resolved SDK package roots inspected for TurboModuleAPI, JsonContainer,
Logger, APMF and the ARM64 libc++ package had no top-level LICENSE/NOTICE
files. This is a limited observation, not proof that no applicable notices
exist elsewhere in the SDK. Obtain the actual SDK component notices and
redistribution terms, review generated SDK source separately, and establish
the exact runtime archive/member inventory and corresponding-source duties.
The presence of static SDK link inputs is a concrete issue for the existing
GPL-3.0 compatibility review; no legal compatibility conclusion follows
from the inventory. No application binary, license, contractual setting,
or SDK file was changed.

## MIT notice evidence for mapped JavaScript packages — 2026-12-03

The four MIT-declared package instances in the inspected application bundle
now have a local notice evidence collection. For Babel Runtime 7.29.17,
base64-js 1.5.1 and eventemitter3 4.0.7, the original installed LICENSE files
are preserved byte-for-byte, with reviewed SHA-256 values pinned in the
collector. This checks the inspected installed notices, not a separate
upstream tarball provenance audit for those three packages.

The missing React Native JS Polyfills 0.83.0 notice was obtained from the
[React Native v0.83.0 root LICENSE](https://raw.githubusercontent.com/facebook/react-native/v0.83.0/LICENSE).
Both mapped files (console.js and error-guard.js) matched their respective
upstream files under packages/polyfills at tag v0.83.0 byte-for-byte.
The root LICENSE also matched the installed react-native/LICENSE.
The script verifies the reviewed source and license digests and rejects
changes to the reviewed MIT package set or versions.

Reproduce the local collection:

```bash
mkdir -p .vega-local/license-review/polyfills-upstream
for file in LICENSE packages/polyfills/console.js packages/polyfills/error-guard.js; do
  curl --proto '=https' --proto-redir '=https' -fsSL --max-time 25 \
    "https://raw.githubusercontent.com/facebook/react-native/v0.83.0/$file" \
    -o ".vega-local/license-review/polyfills-upstream/${file##*/}" || exit 1
done
python3 scripts/collect-vega-mit-notices.py \
  .vega-local/ImmichVegaTV \
  .vega-local/license-review/polyfills-upstream \
  .vega-local/license-review/mit-evidence
(cd .vega-local/license-review/mit-evidence && shasum -a 256 -c SHA256SUMS)
```

All four original notices, SOURCES.txt and SHA256SUMS were generated
and their manifest verified. The report ties the review to the actual
source-map, Hermes bundle and lockfile hashes. Five new regression tests
passed, covering original bytes, version change, source tampering, notice
tampering and refusal to overwrite existing evidence.

This closes the missing standalone polyfills notice for the inspected
bundle, not the full release-license gate. Amazon PML materials, generated
native module metadata, native runtime and transitive system notices,
exact CA source provenance and corresponding-source delivery remain open.
No application package or license has been modified.

## Local reproducible open-source draft archive — 2026-12-03

The inspected main-app package was built at source revision
9f5bdb75b6a5575a442ad994bc374df49e9820b9. Subsequent commits up to
9f8037e changed only licensing documentation, inventory scripts and their
tests/CI, not the application source. The draft collector takes the exact
source revision using git archive, compares the current staged app/module
sources and directly used native sources and CMake files to that revision,
and verifies the pinned upstream archives. These comparisons do not prove
that the historic compiler actually used every byte of those source inputs.

The four public npm registry archives were downloaded without executing
package code. Their SHA-512 SRI values match the inspected package lock.
All 34 mapped source files attributed to those packages match the installed
files byte-for-byte. The collector pins their SHA-256 values as well.
The existing transport and MIT notice collectors are invoked again.

To reproduce the local draft, first prepare the upstream and notice inputs
using the preceding sections. Download the exact npm package artifacts into
the local review directory:

```bash
mkdir -p .vega-local/license-review/npm-upstream
for url in \
  https://registry.npmjs.org/@babel/runtime/-/runtime-7.29.17.tgz \
  https://registry.npmjs.org/base64-js/-/base64-js-1.5.1.tgz \
  https://registry.npmjs.org/eventemitter3/-/eventemitter3-4.0.7.tgz \
  https://registry.npmjs.org/@react-native/js-polyfills/-/js-polyfills-0.83.0.tgz; do
  curl --proto '=https' --proto-redir '=https' -fsSL --max-time 25 \
    "$url" -o ".vega-local/license-review/npm-upstream/${url##*/}" || exit 1
done
python3 scripts/collect-source-draft.py \
  .vega-local/ImmichVegaTV .vega-local/ImmichTransport \
  .vega-local/transport-upstream .vega-local/license-review \
  9f5bdb75b6a5575a442ad994bc374df49e9820b9 \
  .vega-local/license-review/source-draft-v2.tar.gz
```

The generated archive uses sorted names, fixed tar metadata and a fixed
gzip timestamp. It refuses to overwrite an existing output. On the Mac,
two runs produced byte-identical 56,652,795-byte archives with SHA-256
e448ab2084991096bbb98ca7c0d9d2f141ffb7e7a87e95a0d446f2a135ae6703.
All 21 listed member digests were independently verified. The collector
compared 22 current project/native input files and 34 mapped npm sources.
Five new synthetic archive tests passed and were added to CI.

The archive contains the tracked project source snapshot, unmodified public
curl/OpenSSL release archives, the four public npm artifacts, the pinned CA
extract and original notice texts. It excludes generated SDK source, SDK
binaries, system bundles, the full generated lockfile and local private
project assets. Original public upstream archives may contain their own
published test fixtures. No generated draft is committed or published.

This is **not** a complete GPL corresponding-source offer or release
clearance. npm package artifacts may not be the preferred form for source
modification; the precise CA preferred-form revision, full generated-build
provenance, SDK/LLVM runtime source and notice obligations, and Amazon
distribution rights are unresolved. Do not publish the archive as a
complete corresponding-source package. No app binary or project license
was changed.

## Exact public CA source reproduction — 2026-12-03

This supersedes the earlier outstanding CA source provenance item and the
historical v2 archive instructions. The actual Mozilla certdata.txt was
located at commit 7ff62457dcf126523608e2f4b90d232d49d58185 (NSS 3.132
update). Its SHA-256 exactly matches the source hash embedded in the
reviewed PEM bundle. The curl conversion script version 1.35 was located
at commit a7342f165557f6889e6ba9ba193f0499b5084327, with its original
COPYING text. All three source files are separately hash-pinned.

Reproduce the local evidence using the following fixed upstream URLs:

```bash
mkdir -p .vega-local/license-review/ca-source
curl --proto '=https' --proto-redir '=https' -fsSL --max-time 25 \
  https://raw.githubusercontent.com/mozilla-firefox/firefox/7ff62457dcf126523608e2f4b90d232d49d58185/security/nss/lib/ckfw/builtins/certdata.txt \
  -o .vega-local/license-review/ca-source/certdata.txt
curl --proto '=https' --proto-redir '=https' -fsSL --max-time 25 \
  https://raw.githubusercontent.com/curl/curl/a7342f165557f6889e6ba9ba193f0499b5084327/scripts/mk-ca-bundle.pl \
  -o .vega-local/license-review/ca-source/mk-ca-bundle.pl
curl --proto '=https' --proto-redir '=https' -fsSL --max-time 25 \
  https://raw.githubusercontent.com/curl/curl/a7342f165557f6889e6ba9ba193f0499b5084327/COPYING \
  -o .vega-local/license-review/ca-source/COPYING
python3 scripts/verify-ca-source.py \
  .vega-local/license-review/ca-source \
  .vega-local/ImmichVegaTV/assets/immich-public-ca.pem \
  .vega-local/license-review/ca-source-evidence
(cd .vega-local/license-review/ca-source-evidence && shasum -a 256 -c SHA256SUMS)
```

The verifier checks all input hashes before invoking the unchanged Perl
script with its offline -n option. A temporary copy of certdata.txt receives
the modification timestamp recorded in the historical bundle header
(2026-11-05 04:12:01 UTC). The output is byte-identical to the installed
118-certificate bundle, SHA-256
427c064216761a1e72a8b30f0d954d08cb6e4435a82091fb865afd20c8497285.
This reconstructs the exact reviewed extract, not Mozilla's entire browser
trust policy, and is not a CA update.

The source draft collector now invokes the same verifier and embeds the
source, converter, converter license, reproduced PEM and evidence
manifest. Use the previous archive command with a fresh output filename,
source-draft-v3-final.tar.gz. Two independent runs yielded identical
57,063,237-byte archives with SHA-256
8885fa5c6876cb06c114c5183c9b729ec453d3e55c7eb74e97ab836db61823cc.
All 27 listed member digests were independently verified. Five new
regression tests passed. No shipped trust asset, app binary or SDK was
changed. The source availability mechanism for distribution, exact native
runtime notices, complete corresponding source and Amazon terms remain
unresolved. The local archive is still only a draft.

## Optional c-ares candidate notice evidence (2026-12-08)

The 1.34.9 archive used by the isolated resolver/file-owner candidate
has the same SHA-256 as the existing diagnostic CMake pin
(9364b70a12eb59a06830fb488d9357f90100dff0d98b23ea3593a183d43e6f2f).
Its root LICENSE.md identifies MIT and refers to AUTHORS. Both files
are preserved byte-for-byte, not substituted with a newer notice.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 scripts/collect-transport-license-evidence.py \
  .vega-local/transport-upstream \
  .vega-local/ImmichVegaTV/assets/immich-public-ca.pem \
  .vega-local/license-review/MPL-2.0.txt \
  .vega-local/license-review/cares-candidate-evidence \
  --cares-archive .vega-local/cares-evaluation/c-ares-1.34.9.tar.gz
(cd .vega-local/license-review/cares-candidate-evidence && shasum -a 256 -c SHA256SUMS)
```

All seven listed content digests verified; eight files including
SHA256SUMS. LICENSE.md SHA-256
460f5e768fda3752ca2169a95df062578a10fb126bfd65f3b9b1a1bed2f84807;
AUTHORS SHA-256
10274d04e1aa59b340e84dbef26550bfc9827fc70908f78bfa755e1a8729939b.
Seven collector tests passed, including original optional candidate
bytes and rejection of modified archive. The default collection
remains unchanged. The actual production candidate has not yet been
linked against c-ares; if selected, preserve exact source archive,
audit retained link inputs and integrate its notices in the final
corresponding-source/release process. This does not reverify upstream
signature or current security status, or constitute release clearance.

## SDK distribution questions for qualified review (2026-12-08)

Official Amazon Program Materials License Agreement and Developer
Services Agreement reviewed again, along with GNU's GPL FAQ:
- https://developer.amazon.com/support/legal/pml
- https://developer.amazon.com/support/legal/da
- https://www.gnu.org/licenses/gpl-faq.html

Both Amazon agreements restrict combinations that would impose
disclosure or redistribution duties on proprietary additional
materials. The existing actual 0.0.2 native inventory identifies static
SDK inputs libturbomoduleAPI.a, libJsonContainer.a, libLogger.a and
compiler runtime requests, as well as shared libkeplerscript.so and
libapmf.so. These are concrete review items, not a finding of violation.
A GPL system-library exception requires analysis of the actual component
and its role; neither static nor dynamic linkage alone settles it.

Questions to resolve with Amazon and qualified rights review:
1. For a GPL-3.0-only third-party Vega application using the documented
   native TurboModule SDK, which generated code, static archives and
   referenced system bundles may be redistributed, under which exact
   license and notice terms?
2. Which required SDK artifacts are supplied by the device/runtime
   versus copied into the submitted app? Is a supported interface-only
   or dynamically linked alternative available for the three identified
   SDK archives, and how can a release build verify this?
3. Is corresponding source for any redistributable combined component
   available or excluded under an applicable system-library analysis?
   Can the end user receive applicable source/build/install information
   without redistributing restricted SDK materials?
4. Which Vega Appstore signing, DRM and device installation restrictions
   apply to a free open-source app, and what supported distribution
   options preserve applicable GPL rights?
5. What license and attribution obligations apply to generated native
   adapter code and exact LLVM/compiler runtime components?

Amazon can explain its terms and supported architectures, but a support
reply alone may not resolve all third-party GPL rights. Do not publish
the draft source archive as complete, accept terms, relicense, add a
linking exception or assume that a photo-only scope eliminates SDK
linkage. Obtain the actual final link inventory and rights determination.
Questions prepared only; no external message submitted.

## Actual scoped candidate link review (2026-12-08)

The previous c-ares candidate note predates the new 0.0.1 build.
The actual scoped module now explicitly links libcares.a along with
curl, OpenSSL and the three SDK static archives. See
RELEASE_DEPENDENCIES.md for exact ARM64 linkage and bundled/system
dependency evidence. Existing c-ares source/notice draft is relevant
but must be integrated into the final corresponding-source process.
The three SDK static inputs remain unresolved; no legal clearance.
