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

## Issued-path audit revision (prepared 2026-12-08)

The new test-only IssuedImageAudit records native-generated file paths
before returning a lease. Admission checks exact synthetic PNG path
shape under the own root, private directory ownership and modes, a
regular single-link file with mode 0600, and the reported byte length.
No JS-supplied path, directory scan outside the fixture, or extra
permission is involved. The ledger holds at most 256 distinct paths
per account session, including previously released leases.

After a successful actual gallery/viewer scope switch, independently
check all previously issued paths with lstat; after successful session
close repeat that check before reporting native success. ENOENT is
the only accepted absent result, with private root/scope directories
still present and session parent either private or absent. A retained
file, dangling link, unexpected path/type/mode, stat failure, duplicate,
or exhausted ledger latches failure and prevents another account from
opening through that owner. The check is read-only and adds no deletion
mechanism. The audit uses the app's own trusted synthetic root, not a
general adversarial filesystem verifier or physical-erasure test.

The adapter retains its existing eight-method interface. The v2
consumer requires the new offline-navigation-audit-v2 marker; it logs
AUDITED CLOSE A/B followed by the number of admitted image responses
only when native close plus the audit return true. A successful runtime
test requires positive counts, the corresponding CLOSED A/B markers,
12/12 gallery readiness, correct visual account colors and explicit
final closure. An empty-session successful close is not evidence that
image deletion was exercised. The JS count describes returned accepted
responses, not a separate enumeration of the native ledger.

Host evidence: native scoped-owner test records actual PNG files,
verifies absence across scope switch and both account closes, and
rejects stale-token close/release; negative tests reject an existing
file, wrong size, out-of-root path, duplicate, 257th issued path and
symlinks (including dangling replacement after recording). Native
host script passed, SDK consumer typecheck passed, and 244/244 core
TypeScript tests passed. A fresh source-only 0.0.26 module stage was
created at .vega-local/CaresOfflineNavigationAuditTransportProbe.
The original 0.0.25 build and installed fixture were not overwritten.

Next, with approval, build the revised ARM64 package in a fresh
consumer with the unrelated ID com.manantra.immichofflinenavaudit,
verify package identity and exact library bytes, then request separate
device runtime approval. The existing diagnostic can remain closed
until an explicit cleanup decision. No ARM64 compilation or runtime
verification of this revision yet. The audit establishes pathname
absence of issued files at check time only, not deletion of never-issued
bytes, full sandbox contents, open file descriptors, renderer/GPU
caches, physical media erasure, or security on retail hardware.

## Audit revision ARM64 build (2026-12-08)

At b7c935a, the isolated 0.0.26 module compiled and linked for aarch64
Release using Vega SDK 2.0.15159 with the same reviewed dependency
archives, a single native build worker and a new official helloWorld
consumer. The unneeded VideoScreen was omitted from the local consumer
and no explicit network service was requested. Offline npm install,
whole-consumer TypeScript check and official ARM64 Release build passed.

Local artifact:
.vega-local/CaresOfflineNavigationAuditProbe/build/aarch64-release/caresofflinenavigationauditprobe_aarch64.vpkg
Size: 2586797 bytes.
SHA-256: e72dd297fd9a5f5481c178458e1b45b354ae966d9d8f4dcc5e8cb6edb00da0e3

VPT reports zero manifest errors and successful ABI validation, with
default-icon information and the regenerated meta-info warning.
Extracted manifest confirms com.manantra.immichofflinenavaudit and
its exact .main component, Vega OS 2.0 minimum/target and no explicit
network manager request. The package contains only the intended ARM64
native library, byte-identical to the new module. The JS and native
audit-v2 markers were verified; the JS audit success/failure markers
are present and the v1 marker is absent. No certificate, key or video
files appear in the package listing. This does not establish transitive
runtime behavior, network isolation or actual pathname cleanup.

No new device install, launch, termination or uninstall was performed.
The audit runtime remains unverified. Separate authorization and exact
device/package inventory checks are required before the new test.

## Audit revision ARM64 VVD runtime result (2026-12-08 local time)

The exact validated 0.0.26 audit package was installed on the official
simulated ARM64 Vega OS 2.0 TV (emulator-5554). Inventory changed only
by addition of com.manantra.immichofflinenavaudit; the main package
and previous offline fixture remained installed. The SDK launch from
the isolated consumer directory selected the exact audit component.
One run used the same PID and lifecycle instance throughout.

Observed sequence:
- A: 12/12 blue thumbnails; blue server preview; running slideshow
  advanced from Photo 1/12 to Photo 2/12.
- Exact-instance background transition reached NOT_VISIBLE; foreground
  returned to the same process, displaying only the B admission prompt.
  Retrieved markers: AUDITED CLOSE A 15, CLOSED A.
- B: explicit open; 12/12 orange thumbnails; orange server preview,
  Photo 1/12, slideshow stopped; return to gallery restored 12/12
  orange thumbnails. No blue test images visible in these observations.
- B: focused Disconnect and pressed Enter; final screen Both sessions
  closed, no images visible. Retrieved markers:
  AUDITED CLOSE B 25, CLOSED B.

The recorded close marker pairs were verified exactly. The JS counters
report 15 and 25 accepted file responses respectively (40 total).
Successful native audit-v2 close requires all corresponding issued
paths to return ENOENT after the native owner cleanup; this is a
positive in-process pathname-absence test on Vega, not merely a
successful owner close or an external sandbox ls. Each observed
gallery/viewer transition also completed with the scope audit enabled.
Counts are JS response counts, not separately exported native ledger
counts. Background-close markers were retrieved after foreground;
exact cleanup latency while suspended is not established.

Local-only window screenshots and marker snapshots are stored in
.vega-local/offline-nav-audit-runtime. Screenshot SHA-256:
- gallery-a.png 4c64a17e396c3a0ce3e5a5b10f1dd2a2e34da6c8cca4522b22fba209d7c58ab6
- viewer-a.png 085d4d57cdedb1930921b7bad21c5406e6dedf6618dc990e1fa1b82342f70cd6
- slideshow-a.png f2720799a8681f714a6a84ca39849a0fcb2de64c40a5058e2e22037d3e4b1323
- after-background.png dee8ea3550f7078263fc90aff180ff0e8568eff20923dc0d3df68026c7ae966d
- gallery-b.png 7fcbf9f96c85898a8c40b26f6fc35dcf898eb4e98cdfaa5c558411362d1b9dcc
- viewer-b.png 4f06d1bf5f79ee89eebb6f50de620a492332a70058b54030b8756466cf10517f
- return-gallery-b.png matches gallery-b.png
- closed-b.png 4cbab3caaa0eaa5671a12827a91e75c94ec9b44459e98896adf198ecdbab04dc

Visual inspection, not continuous frame analysis. No raw screenshots
or logs published. This one synthetic run establishes neither absence
of all never-issued files, open handles, decoded renderer/GPU caches
nor physical erasure, network behavior or retail hardware safety.
No real Immich server, credentials, or main-app changes. No additional
permissions, termination or uninstall. Audit fixture remains installed
and visible with both sessions closed. Host memory pressure was normal
at completion (51% system-wide free percentage). Live gate remains
closed.

## Renderer/resource observation plan (prepared 2026-12-08)

Reuse the exact audited 0.0.26 module and the unchanged synthetic
navigation consumer in a fresh official helloWorld package with
independent ID com.manantra.immichofflinenavprofile (not yet built).
The existing fixture requires a newly created private root and is
deliberately not restarted or overwritten for a new observation.
Do not reuse the previous invasive lifecycle runner or authorize
main-app restoration as a prerequisite to this experiment.

New tests/run_offline_navigation_profile.py is an operator-guided
observation driver using the existing official MemoryMonitor wrapper,
with its exact-component allowlist extended only to the new profile
component. It does not install, launch, terminate, uninstall or inject
keys. Before runtime, require separate authorization, validated
artifact identity/digest and native library, a fresh visible diagnostic,
exact simulated ARM64 Vega device emulator-5554, main package present,
normal host memory pressure and no competing Perf memory monitor.
The operator performs the UI transitions and confirms each stable
screen explicitly; the driver does not infer readiness from a timer.
No invocation on the currently installed packages.

The 12 phases are baseline (unused A prompt), A gallery and paused
viewer, closed A after exact-instance background/foreground, two
idle windows at the B prompt, B gallery and paused viewer, B return
gallery, closed B, and two final idle windows. Each phase collects
five seconds of official raw metrics, at least three samples, one PID,
and checks the exact visible lifecycle instance before and after.
The idle windows wait 15 and 25 additional seconds respectively
(the intervening sample window is five seconds); names 15/45 are
nominal relative to close-phase measurement, not exact logout latency.
Operator confirmation delays and host-side check latency can extend
these intervals; actual sample-window elapsed times are recorded.
No samples while NOT_VISIBLE are required or claimed. The operator
must keep the confirmed screen stable throughout each window.
An unconfirmed step times out after 90 seconds; the monitor is closed
on error. Host pressure and foreground are checked at each phase
and during idle waits. Median PSS exceeding baseline by 150000 raw
units or three times baseline stops the observation; this is a
diagnostic guard, not a platform limit or continuous peak monitor.

For this fixed paused-viewer workload, require the exact matching-PID
audit pairs AUDITED CLOSE A 13 / CLOSED A and AUDITED CLOSE B 25 /
CLOSED B at the respective closure checkpoints. Unexpected counts,
failure markers or missing/rotated logs fail the run rather than
assuming success. The two prior screenshots of the slideshow run
and its 15/25 counts are separate evidence and not measurements
for this profile. Store local raw monitor samples, per-phase medians,
operator observations and approved marker pairs; report baseline
deltas for TOTAL_Pss, OTHER_Uss, OTHER_Rss and TOTAL_NativeHeap
without guessing units or equating a decline to erased pixels.

The baseline precedes lazy native module loading; initialization,
allocator high-water marks, ordinary background/foreground effects,
and the small 64x64 repeated PNGs confound attribution to rendering.
This first profile is a lifecycle measurement feasibility check,
not a representative stress test. To evaluate renderer retention
quantitatively, subsequently plan matched higher-resolution synthetic
workloads and an equivalent no-image lifecycle control, repeat in
fresh independent processes and examine the prior support evidence.
Even those comparisons cannot identify or prove eviction of private
decoded textures or zeroization. No heap inspection of private
data, forced GC, unsupported cache API or privilege change.

Host-only verification: six new profile tests and six existing
MemoryMonitor tests passed (12/12), covering exact visible instance,
matching marker PID, positive exact audit counts/order, failure
markers, missing/invalid phases, insufficient samples and guard
thresholds. No real monitor session, fresh build or device action
was performed for this revision.

## Profile package build (2026-12-08)

At 787d7e9, a fresh official SDK 2.0.15159 helloWorld consumer reused
the verified 0.0.26 module package and unchanged audited navigation
sources. Offline npm installation, whole-consumer TypeScript check
and ARM64 Release build passed. No unused video screen or explicit
network manager permission was included.

Local artifact:
.vega-local/CaresOfflineNavigationProfileProbe/build/aarch64-release/caresofflinenavigationprofileprobe_aarch64.vpkg
Size: 2586770 bytes.
SHA-256: f7d46b946f79c7b7749fe06df436e1f55d7c7815f16949fa1617e7f2a2c0b64b

VPT reports zero manifest errors and successful ABI validation, with
default-icon information and regenerated meta-info warning. Extracted
manifest has exact com.manantra.immichofflinenavprofile package and
.main component, OS 2.0 minimum/target. Bundle has audit-v2 markers,
not prior diagnostic or live gate markers. The sole packaged native
library is byte-identical to the verified audit module; no certificate,
key or video files in listing. No device action or memory observation
yet; separate runtime authorization required.

## First profile attempt and evidence-capture correction (2026-12-08)

Installed the verified f7d46b94... profile artifact as the only addition
to the existing exact simulated ARM64 device package inventory. Same
visible process through the first three operator-confirmed phases.
Observed 12/12 blue thumbnails, then paused blue Photo 1/12 preview.
The exact-instance background/foreground transition showed only the
B admission prompt. The required A audit pair was not returned by the
snapshot logging command; the runner rejected the checkpoint and
closed the memory monitor. A subsequent log snapshot returned no
matching markers. The cause (rotation, query behavior or another log
delivery issue) was not independently isolated. No audit success is
inferred for this run from the screen alone, and no B session opened.

Partial phase medians (15 samples per phase, raw monitor units):
| Phase | TOTAL_Pss | OTHER_Uss | OTHER_Rss | TOTAL_NativeHeap |
| --- | ---: | ---: | ---: | ---: |
| baseline | 58489 | 25688 | 139004 | 2698 |
| gallery-a | 75758 | 40764 | 159156 | 4878 |
| viewer-a | 75874 | 40880 | 159272 | 4942 |

Local evidence: .vega-local/offline-nav-profile-first and
.vega-local/offline-nav-profile-screens. No completed idle measurement
or memory reclamation claim. The process is still installed and
visible at B prompt; no production app/package changed. The previous
successful audit run remains separate evidence.

Corrected observation driver starts a package- and PID-filtered
loggingctl follow stream before any action, persists only the six
expected synthetic markers, checks their exact cumulative sequence
before and after each measurement window, bounds log-line size, and
rejects missing, duplicate, reordered or failure markers. Monitor
and stream are stopped on context exit. This corrects the measurement
method; actual live delivery still needs verification. Eight profile
and six monitor host tests passed (14/14). Use fresh independent
package com.manantra.immichofflinenavprofile2, unchanged native
0.0.26 module and source workload; do not overwrite or reset existing
fixture directories. No new runtime or build evidence yet for the
corrected observer.

## Second profile attempt and bounded operator handshake (2026-12-08)

At 68d859c, reused the exact native 0.0.26 module in a fresh
com.manantra.immichofflinenavprofile2 ARM64 package (SDK 2.0.15159).
Whole-consumer typecheck, release build, VPT manifest and ABI checks,
native library byte identity and audit markers passed.
Artifact SHA-256 eab776dce2ab249b724eecc09c350762def7835146d1252e5b86fb92fd122eaf,
2586834 bytes. Exact-device inventory changed only by the new package.

The live stream captured OPEN A; baseline and 12/12 gallery A were
measured with 15 samples each. Medians in raw monitor units:
| Phase | TOTAL_Pss | OTHER_Uss | OTHER_Rss | TOTAL_NativeHeap |
| --- | ---: | ---: | ---: | ---: |
| baseline | 58517 | 25744 | 139096 | 2694 |
| gallery-a | 75760 | 40764 | 159256 | 4870 |

The operator confirmed the paused blue preview visually, but the
remote terminal confirmation was not reliably delivered. The process
was still waiting after the advertised deadline; select followed
by buffered readline was not a hard bound on the blocking read.
Aborted the observer by sending a nonmatching confirmation and
verified it exited. Partial evidence remains in
.vega-local/offline-nav-profile-second and profile2-screens; no
viewer/idle median or full successful measurement claimed.
After monitor shutdown, exact-instance background/foreground returned
to B prompt; fresh snapshot yielded AUDITED CLOSE A 13 / CLOSED A.
This is separate cleanup evidence, not a completed profile.
B was not opened.

Replace stdin confirmation with a private per-run directory and a
single exact phase-named .ok file for each announced prompt, written
atomically by the operator after screen inspection. Check owner,
mode 0600, regular single-link file, expected small ASCII content,
no symlink, nonblocking open, and no preexisting confirmation.
Bound phase wait to 180 seconds and observe stream and monitor health
during wait; also check a 30-minute overall observation deadline
during confirmation. No changes to the native/UI workload. Ten
profile and six monitor tests passed (16/16), including wrong content,
preexisting files, symlinks, FIFO and timeout. Third attempt uses
fresh independent package com.manantra.immichofflinenavprofile3;
no existing app reset/uninstall. Runtime still needs verification.

## Third profile package build (2026-12-08)

At d7acdd0, fresh official helloWorld consumer
com.manantra.immichofflinenavprofile3, unchanged audit-v2 sources
and verified 0.0.26 module. SDK 2.0.15159 whole-app TypeScript check
and ARM64 Release build passed; VPT reports zero manifest errors,
successful ABI validation, default icon information and regenerated
meta-info warning. Verified exact manifest identity and interactive
component, OS minimum/target 2.0, no explicit network manager,
expected JS/native audit markers, no certificate/key/video assets,
and byte-identical sole native library.

Local artifact:
.vega-local/CaresOfflineNavigationProfile3Probe/build/aarch64-release/caresofflinenavigationprofile3probe_aarch64.vpkg
Size: 2586838 bytes.
SHA-256: 4a83d304a0c6f9e3c5385a89fae5b9f93abbb5c5c2ce9c36a387374ca748cf53

Host pressure level rose to 2 after build and remained 2 at subsequent
preflight. No install or runtime started. Continue independent
release tasks until normal pressure is restored; do not terminate
unrelated applications. The corrected profile tests are now part of
the core CI workflow. Earlier profile packages remain untouched.

## Third profile attempt and exact-screen observer (2026-12-08)

Installed the validated profile3 package as the sole inventory addition.
Baseline and A gallery completed (15 and 14 samples, respectively).
Raw median PSS was 58523 and 75584; OTHER_Uss 25748 and 40616,
OTHER_Rss 139128 and 159072, TOTAL_NativeHeap 2698 and 4874.
The paused viewer was reached, but its operator confirmation did not
arrive before the 180-second deadline. Observer exited with code 1;
no viewer or idle median claimed. Local evidence remains under
offline-nav-profile-third and offline-nav-profile3-screens.
After monitor shutdown the exact-instance background/foreground
transition independently returned AUDITED CLOSE A 13 / CLOSED A.
B was not opened. No new renderer-release finding.

To avoid inter-turn confirmation dependencies, the new optional
--exact-reference mode uses fixed SHA-256 digests of prior visually
reviewed synthetic PNGs. The profile3 viewer capture is byte-identical
to the reviewed profile2 viewer. Other references come from profile3
baseline/gallery and the prior observed A-close, B-gallery, B-viewer,
B-return and B-close screens. These are deliberately environment-
specific references, not a general image comparison algorithm.

A fresh independent profile4 package is required. The observer
admits the same simulated device, exact visible process/instance and
unique on-screen Vega window; before transitions it checks the exact
previous screen, injects only the bounded known key sequence or exact-
instance background/foreground, and requires the expected screen.
Each phase verifies the screen before and after the sample window;
idle phases also check immediately after the wait. Audit stream
checks and memory guards remain. Changed window, PNG bytes, audit
sequence, host pressure or process identity fail closed. No unrelated
windows are captured. A focus/geometry/theme/PNG metadata change may
cause a legitimate failure. Checkpoint equality is not continuous
frame analysis. No new image workload, production changes, or cache
eviction proof. 12 profile and 6 monitor tests passed locally (18/18);
runtime not yet exercised.

## Fourth profile attempt (2026-12-08)

Fresh ARM64 profile4 built at fe2be9d with unchanged audit-v2
workload/module 0.0.26. SDK typecheck, VPT zero manifest errors,
ABI, exact package/component, bundle markers, no explicit network
manager or cert/key/video asset, and identical native library verified.
Artifact 2586894 bytes, SHA-256
3b5eda387c09d7d354540d5a48e184a2183cde8840d2e6e0ee0894e389b7d530.
Only profile4 added to simulated device inventory.

First observer invocation aborted before any input because the Vega
window was not on-screen in CoreGraphics enumeration. An exact window
capture (24012) nevertheless matched the reviewed baseline PNG.
Narrow the window query to a unique owner and known 1160x568 logical
geometry across all windows, including off-screen windows; no host
desktop capture, no reference relaxation. Retried same unused process
in a fresh output directory, no reset or reinstall.

Automatically verified baseline, A gallery and paused viewer both before
and after their five-second sample windows. Raw median values:
| Phase | Samples | TOTAL_Pss | OTHER_Uss | OTHER_Rss | TOTAL_NativeHeap |
| --- | ---: | ---: | ---: | ---: | ---: |
| baseline | 15 | 58470 | 25736 | 139036 | 2698 |
| gallery-a | 15 | 75615 | 40692 | 159064 | 4858 |
| viewer-a | 15 | 75738 | 40812 | 159184 | 4922 |
| closed-a (partial) | 13 | 75833 | 40876 | 159312 | 4922 |

Exact A-close screen verified before sampling; live stream captured
OPEN A / AUDITED CLOSE A 13 / CLOSED A in order. The post-sample
window query then failed; do not treat the fourth phase as fully
validated or infer a completed idle measurement. No B opened.
The three full phases contain 45 samples; the additional 13 samples
lack final reference-frame admission. Local evidence:
.vega-local/offline-nav-profile-fourth-retry. Observer exited; exact
same process visible and main package preserved. No independent proof
of renderer reclamation, no memory limit conclusion, no production
live connection. Defer more fresh profile identities until a more
robust supported UI-observation route or stable window environment
is available; advance independent release integration tasks.
