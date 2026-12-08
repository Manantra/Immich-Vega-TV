# Scoped candidate dependency evidence — 2026-12-08

This inventory describes the already-built, login-gated ARM64 VVD candidate,
not the latest UI source, a retail artifact or a complete SBOM.
Exact module 0.0.1 SHA-256: 7a49df363d08e12559f9c8ca2f20980763fcf8d344b2ef9218d4c06ceb675024.
Exact app package SHA-256: fed60fe29399d4fca06d76eb3625cce828a3b61ed188f17cc09fca7910c683e9.

## Explicit native link inputs

| Name | Kind | SDK package (if applicable) | SHA-256 |
| --- | --- | --- | --- |
| libturbomoduleAPI.a | static-archive | VegaUIReact-TurboModuleAPI/VegaUIReact-TurboModuleAPI-1.x_vodka_libcpp.41277.0 | ef73096c2dad4837e15b4991f1b46b0c9162bd621dab6099d1e02d0e521f4448 |
| libcurl.a | static-archive | Pinned upstream build | 0dc6e5f87262885ef0b55c37fcead7fde9a8aae9dc8b84fe86db9ae9b3193b30 |
| libcares.a | static-archive | Pinned upstream build | 974ae8265733e2a6bcb5338be271b5f83f5b28ff82d708a6afa00a1cd7ecb88b |
| libssl.a | static-archive | Pinned upstream build | 6f7c6d05d5404b0053a497d28f03e8138b27bd59010ccdd1c2b092d7fe1b1784 |
| libcrypto.a | static-archive | Pinned upstream build | 5e277a20055a357b8bbecf733127be1cffed0c40746948d8fe042ba03f8cbfd2 |
| libkeplerscript.so | shared-link-input | VegaUIReact-TurboModuleAPI/VegaUIReact-TurboModuleAPI-1.x_vodka_libcpp.41277.0 | e112f778b6d2072e1e7a0b160956d30d1a25b01bc57af9dd7384693da476845d |
| libJsonContainer.a | static-archive | VodkaARNJsonContainer/VodkaARNJsonContainer-1.0_libcpp.5142.0 | ba1663649edfbfeb8844ad1167563cca5365556d713047ab607480866d50b993 |
| libLogger.a | static-archive | VodkaARNLogger/VodkaARNLogger-1.0_libcpp.4968.0 | 517055a902e6e9f77a3dbc279ca1f7c2aa4f12be86d305e00c642f9f33bca704 |
| libapmf.so | shared-link-input | APMF2/APMF2-2.0.120974.0 | 8b394d1fc77f4eee9053443ec0cde35542c91961ef552f4cf58002eafb3e8513 |

Direct ELF NEEDED: ld-linux-aarch64.so.1, libapmf.so, libc.so.6, libkeplerscript.so.
Driver runtime requests: c++, c++abi, unwind, gcc/compiler-runtime (driver-selected).
Archive input evidence does not establish retained member coverage, runtime redistribution rights or transitive dependencies.

## Bundle inventory

73 mapped sources: 31 project sources; 8 bundled dependency packages and 5 system dependency records (one package occurs in both groups).

| Package | Installed | Lock | Declared license | Role |
| --- | --- | --- | --- | --- |
| @amazon-devices/immichscopedtransport | 0.0.1 | 0.0.1 | Not declared in generated metadata | bundled_packages |
| @amazon-devices/kepler-compatibility-metro-config | 0.0.7 | 0.0.7 | See license in LICENSE | bundled_packages |
| @amazon-devices/keplerscript-turbomodule-api | 1.2.5 | 1.2.5 | See license in LICENSE | bundled_packages |
| @amazon-devices/react-native-kepler | 4.0.2+rn0.83.0 | 4.0.2 | See license in LICENSE | bundled_packages |
| @babel/runtime | 7.29.17 | 7.29.17 | MIT | bundled_packages |
| @react-native/js-polyfills | 0.83.0 | 0.83.0 | MIT | bundled_packages |
| base64-js | 1.5.1 | 1.5.1 | MIT | bundled_packages |
| eventemitter3 | 4.0.7 | 4.0.7 | MIT | bundled_packages |
| @amazon-devices/kepler-media-controls | 1.0.27 | 1.0.27 | See license in LICENSE | system_dependencies |
| @amazon-devices/keplermediadescriptor | 1.1.17 | 1.1.17 | See license in LICENSE | system_dependencies |
| @amazon-devices/react-native-kepler | 4.0.2+rn0.83.0 | 4.0.2 | See license in LICENSE | system_dependencies |
| @amazon-devices/react-native-w3cmedia | 2.3.5 | 2.3.5 | See license in LICENSE | system_dependencies |
| @amazon-devices/react-native-async-storage__async-storage | 2.1.9000000002+1.23.1 | 2.1.9000000002 | See license in LICENSE | system_dependencies |

Declared metadata is not a legal conclusion. The local generated module is project code plus SDK-generated material; its redistribution terms still require review.
Build metadata suffix differences in the SDK lock versions are recorded, not silently normalized.

Local-only complete inventories: .vega-local/license-review/scoped-candidate-native-inventory.json and scoped-candidate-bundle-inventory.json.
The two inventory scripts do not publish SDK files or absolute build paths. Re-run against each actual release architecture.

## Advisory review — 2026-12-08

| Component | Pinned | Preliminary review |
| --- | --- | --- |
| libcurl | 8.23.0 | Upstream indexed vulnerability table reports 0 known entries for this version; October 14 release. |
| OpenSSL | 3.5.10 | December 1 security release; upstream indexed advisory includes fixes through 3.5.10. |
| c-ares | 1.34.9 | Indexed upstream changelog describes October 19 security release; full page fetch stale. |
| Immich server | 3.4.2 | Existing tested server version; November advisories require full affected-version review before release. Not a general security clearance. |
| Public CA | 2026-11-05 | Exact reviewed 118-cert bundle hash verified; check upstream removals and distrust updates again before release. |

Official references checked: https://curl.se/docs/vulnerabilities.html, https://curl.se/docs/vuln-8.23.0.html, https://openssl-library.org/news/openssl-3.5-notes/index.html, https://openssl-library.org/news/vulnerabilities-3.5/, https://c-ares.org/changelog.html, https://github.com/immich-app/immich/security/advisories.
The indexed sources were more recent than several full page fetches; some full pages were inaccessible. The advisory review is therefore preliminary and incomplete.
Do not infer absence of vulnerabilities, change pins automatically, or admit additional Immich versions from this table.

Verified locally: all three upstream archive digests, pinned CA digest, exact VPKG digest, module digest and actual bundle/ELF metadata. No fresh downloads, upgrades or package builds.

## Release requirements still open

Resolve three static SDK archives (TurboModuleAPI, JsonContainer, Logger), generated code and compiler runtime rights; include exact c-ares archive and notices in corresponding-source workflow.
Obtain current complete affected-version advisories, including runtime/JS/SDK dependencies, perform final secret and dependency scan, review least privilege and generate release-specific inventory/provenance.
This evidence is ARM64 only; missing retail architectures must not be represented as built. Final release source and artifact hashes must be tied to the same reviewed commit.

## Separate ARMv7 build-only candidate — 2026-12-08

Native 0.0.1 SHA-256: 6807a1b223d87563378f434dcde3011fa702ef907a4112ab790357d8d975a10d.
App package SHA-256: ed75f8f7e19849c1975d25c4e10c3aa17236073780e97afab952635d874ccbb3.
ELF32 ARM shared object, flags 0x5000400. Explicit native inputs:

| Name | Kind | SHA-256 |
| --- | --- | --- |
| libturbomoduleAPI.a | static-archive | 363517c62e613a434e1d75068b8ebb5ed7ea7edb97ea7316823d19e4f46f46aa |
| libcurl.a | static-archive | 6bd3df13afdaf0f7a27e611acfb9de683adae27ea9d342fb7eb6e124f1ac72c7 |
| libcares.a | static-archive | 51526f8bb67ddfeac4a574b1ec06cd0fec1004dcff4a263af3fd66ddddb1703d |
| libssl.a | static-archive | 5a92dfa528fef20ec541571f5cd2d307d02b8cfb654df7b92612e629b276d9f4 |
| libcrypto.a | static-archive | 95a846c7a6628ab64516d06e16529c5ab29610b8babe771773982e7efa054700 |
| libkeplerscript.so | shared-link-input | f7e96c9053eb56977e0e1937511351f80f84dce43d5bf1e51df9cacde632c1af |
| libJsonContainer.a | static-archive | 1e715eda9cdacde2df5802b6888d7d2128a2f3a4ccaf0270c8729f5b22712c8a |
| libLogger.a | static-archive | 26ebf91a7180a02e655a694e792ced32adc72313ef814aa1afdab4586bac1573 |
| libapmf.so | shared-link-input | 64c34fcd76e569b43e81ef698c43554e38257e4c7e70fc04780b9dfa05313437 |

Direct ELF NEEDED: ld-linux-armhf.so.3, libapmf.so, libc.so.6, libkeplerscript.so, libm.so.6.
Driver runtime requests: c++, c++abi, unwind, gcc/compiler-runtime (driver-selected).

Same nine explicit library names, including three SDK static archives,
as ARM64, with architecture-specific digests. Source-map inventory:
73 mapped sources, 31 project sources, eight bundled package records
and five system dependency records, same names and installed versions
as ARM64. Local complete JSON evidence in .vega-local/license-review/
scoped-retail-candidate-{native-inventory,bundle-inventory,package-verification}.json.
Not final SBOM, source provenance attestation, fresh advisory clearance
or redistribution permission. No physical device or store test.

## Bounded-image ARM64 module 0.0.2

Native SDK Release build succeeded with new image-header policy.
SHA-256 of exact native library:
2fd60758f713c47f2003702246837960397e3ff1b829c658b5a202744cd518d8.
Local inventory scoped-bounded-candidate-native-inventory.json
records nine explicit native link inputs. SDK static archives
retain the same hashes as prior ARM64 inventory; rights unresolved.
Fresh offline dependency resolution/install could not complete
because cached files were absent; exact previous node_modules
was copied and compared with prior lock and byte/link inventory.
Not a clean reproducible build, complete SBOM or rights clearance.
No new app artifact or runtime claim.
