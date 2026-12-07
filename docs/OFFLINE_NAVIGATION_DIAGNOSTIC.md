# Offline two-account native navigation diagnostic

Prepared 2026-12-07. Evaluation only; no main-app integration or live login.

The existing scoped native file owner and actual ScopedNavigationScreen
are connected by a new synthetic-only native adapter. A fixed in-memory
transport returns two valid 64x64 checkerboard PNGs (blue for account A,
orange for B), with identical media IDs for both accounts. Native request
admission restricts origin to https://example.test, prefix /api, two
fixed nonsecret keys, GET and the twelve fixed asset routes/size variants
plus server/version. The fixture performer does not call HTTP, DNS or TLS.
No input fields, real credentials, remote listener, test CA or user media.

The consumer checks the fixture marker and exact file length/SHA-256
before delivering each lease to the actual scoped gallery/viewer
controllers. Close A before explicitly opening B; background handling
uses the existing experimental screen lifecycle. A cleanup failure stops
the sequence; an old screen callback cannot advance a newer session.
Use a new, unrelated package ID com.manantra.immichofflinenavfixture.
The adapter accepts only a newly created fixed candidate image root on
first open; the second account reuses that owner after confirmed closure.
An existing root causes refusal, not deletion. Do not remove other
packages' directories or assume the app sandbox has been verified.
The existing module API shape is unchanged; the staged module is
0.0.25, copied from the verified 0.0.23 scoped module into a new
source-only directory. No native build or install was performed.

## Verified host evidence

- The initial native regression used the wrong synthetic UUID suffix and
  failed before a file was delivered. Corrected the test route to match
  the fixture and verified cleanup of only the known empty fixture
  directories and zero-byte lock files in that failed test's fresh root.
- C++ host test passed with selected Homebrew curl/OpenSSL backend:
  actual scoped ownership of PNG bytes, expected distinct digests,
  gallery/viewer handoff, same request ID reused in B with new token and
  path, stale A release/close rejected, both accounts' files removed,
  invalid key/origin/path, cancelled request and byte cap rejected.
- Independently checked both PNG signatures, chunk CRCs, 64x64 RGB
  dimensions, zlib decompression, pixel rows and expected SHA-256 values.
- SDK consumer TypeScript check passed in a new local scratch directory
  using the existing scoped consumer's SDK dependencies. Core suite
  244/244 passed. Source staging script succeeded with verified base
  sources and existing unchanged generated interface.
- Local source-only stage: .vega-local/CaresOfflineNavigationTransportProbe.
  No package, native bridge compile, renderer or runtime proof yet.

## Next step: isolated build, then separate runtime approval

Use the official SDK 2.0.15159 build and fresh helloWorld app with the
unrelated ID above. Install the offline diagnostic module in that new
project only, stage current source files, no explicit network service
permission, no test CA/credentials in package, and verify exact identity,
manifest, native library and VPT before considering runtime. Existing
dependencies may contain transport/network code but the offline fixture
does not invoke it; inspect actual packaged capabilities. Do not modify,
install over, terminate or uninstall the main app. No device action
until explicit approval, exact emulator serial/architecture preflight
and package inventory check.

Runtime plan: require observed gallery image readiness in A, enter the
viewer, require renderer readiness and blue image, exercise slideshow
and background transition, verify closed state, resume and explicitly
open B; require gallery/viewer readiness with orange content and no
stale A image; close B. OPEN/CLOSED markers alone do not prove rendering.
Check native cleanup separately and record any memory retention without
claiming erasure. Tiny repeated synthetic PNGs are not representative
of real private photos, network interruption, decoded cache behavior,
or memory budgets. No real account/server access, public distribution
or live gate change is justified by this diagnostic.

## ARM64 build and package evidence (2026-12-07)

At ad84909, the isolated 0.0.25 module compiled and linked for aarch64
Release using Vega SDK 2.0.15159 / CLI 1.4.10, the existing reviewed
dependency archives and a single native build worker. A fresh official
helloWorld consumer used the unrelated package identifier above, no
explicit network manager request, offline npm installation, and the
locally packed module. The first whole-project TypeScript check found
an unused copied VideoScreen dependency; moved only that local scratch
copy out of the app, without adding the media SDK or changing tracked
production code. The complete app typecheck and official Release
aarch64 build then passed.

Local artifact:
.vega-local/CaresOfflineNavigationProbe/build/aarch64-release/caresofflinenavigationprobe_aarch64.vpkg
Size: 2582010 bytes.
SHA-256: 50a7e49db7c37253b5e5d9f8e30a7c9da352d8182103804a52cb6c2ef4813e4c

VPT manifest validation: zero errors; ABI validation passed. Default
icon information and regenerated meta-info warning were reported.
Extracted manifest confirms exact package and interactive component IDs,
OS 2.0 minimum/target, no explicit network service. The sole packaged
native library is lib/aarch64/libImmichTransportProbe.so and byte-for-byte
matches the newly built module. Package listing contains no certificate,
key or video files; JS bundle contains expected offline fixture markers
and not the old loopback fixture marker or main-app login gate marker.
These checks do not prove all transitive native behavior or OS network
isolation. The native transport dependency is still compiled in, but
the diagnostic performer is the fixed offline fixture.

No device installation, launch, termination, uninstall or renderer test
has been performed. Separate runtime approval and exact target/package
inventory are still required.
