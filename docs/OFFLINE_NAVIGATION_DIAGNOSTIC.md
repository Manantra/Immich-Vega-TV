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

## First ARM64 VVD runtime observation (2026-12-08 local time)

The exact validated package above was installed on the official simulated
ARM64 Vega OS 2.0 TV, serial emulator-5554. Preflight found the main
Immich package and no existing offline navigation fixture; the package
inventory difference after installation was exactly the new independent
com.manantra.immichofflinenavfixture package. A direct vlcm launch using
a bare component identifier failed; the SDK launch from the isolated
consumer directory sent the correct pkg:// component URI and the
diagnostic became VISIBLE. Main app remained installed and was not
launched or modified.

One runtime sequence, same app PID/instance throughout:
- Open A, observed OPEN A and screenshot with 12/12 blue thumbnails.
- Real remote focus and Enter on Start slideshow: blue server-preview
  image, Photo 1/12, Slideshow running. After ten seconds, Photo 2/12.
- Exact-instance lifecycle background transition reached NOT_VISIBLE.
  Foreground transition restored the same PID and instance, with
  CLOSED A logged and only the Open synthetic account B prompt visible.
  The close marker was retrieved after foreground, not while backgrounded;
  precise background cleanup latency is not established.
- Explicit Enter on B: OPEN B retrieved, 12/12 orange thumbnails;
  viewer showed orange server preview, Photo 1/12, Slideshow stopped.
  Return to gallery again showed 12/12 orange thumbnails.
- Focus Disconnect and Enter: CLOSED B marker and final screen
  Both sessions closed, no photos visible. Main package still present.
  Native close returns success through the candidate ownership chain;
  this is not an independent enumeration of actual remaining files.

Local-only window captures in .vega-local/offline-nav-runtime-aPUUGw;
visual inspection of synthetic checkerboards, not automated pixel
classification (initial exact RGB classifier did not match the captured
colors). No raw logs or screenshots published. Screenshot SHA-256:
- gallery-a.png ca29a7edd84a61476d26365045fdd09dfb1353ecf46bb875f7146bc014c96154
- viewer-a.png 3e059a2be0f4405a46f211f0419e2e435d94f4fb2ba452b4d3b2cdb63e9f8fc6
- slideshow-a.png 035e07fe771351d1de51658e92baaeddde72a917c6feba94c9e06df6175f75d0
- after-background.png 9731d6e8dd785795947c198309860affc122f3937c73195919823f44b18f42a1
- gallery-b.png 7fcbf9f96c85898a8c40b26f6fc35dcf898eb4e98cdfaa5c558411362d1b9dcc
- viewer-b.png 4f06d1bf5f79ee89eebb6f50de620a492332a70058b54030b8756466cf10517f
- return-gallery-b.png matches gallery-b.png
- closed-b.png 4cbab3caaa0eaa5671a12827a91e75c94ec9b44459e98896adf198ecdbab04dc

SDK logged LocalAssetImageLoader non-local-source warnings alongside
successful image loads, and network/audio service permission failures.
No permissions were added. Shell ls of the candidate /tmp root did
not see it outside the app sandbox: not evidence of deletion.
No sandbox escape, privilege escalation, or direct private namespace
inspection attempted. Independent native in-process checks of known
issued paths after successful close remain needed; decoded renderer
cache eviction and physical erasure are not established. The fixed
root admission also limits repeated launches without recovery; do not
delete arbitrary temp directories to rerun. No real server or account
tested, no release gate change, no device termination/uninstall.
