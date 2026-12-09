# Vega public-release gate register (planning draft, 2026-12-08)

Complements ROADMAP.md, LIVE_CONNECTION_GATE.md, OFFLINE_NAVIGATION_DIAGNOSTIC.md,
RELEASE_LICENSES.md, PRIVACY.md and SBAP_RELEASE_STRATEGY.md. A gate is closed
only by scoped evidence for the intended release artifact, not a successful
unrelated diagnostic. All items below are open unless explicitly stated.
No live-gate, account, distribution, license or production-code change authorized.

## P0: parallel blockers

- R01 Product scope: decide photo-first vs authenticated video in v1;
  clearly disable/omit unverified features and accurately describe parity
  with the separate Fire OS app. Decide supported languages, OS/device
  matrix and server versions. No offline placeholder as a working client.
- R02 Physical Vega hardware: obtain access to a supported retail Fire TV
  Stick or authorized tester; test the actual release candidate there.
  Amazon explicitly requires physical-device testing before submission.
- R03 Rights: resolve GPL-3.0 and actual Amazon SDK/static archive terms,
  corresponding source, distributor terms/DRM and generated module
  redistribution; obtain qualified review or redesign where necessary.
  Verify Immich/FUTO name/logo permission and artwork rights; no assumed
  permission based on open-source code. Final publisher/package identity.
- R04 Renderer: execute the prepared same-process audit profile; follow
  with matched realistic-size synthetic images and no-image controls,
  repeated runs and target-specific performance gates. Distinguish logical
  visibility, issued path absence, retained memory and actual cache eviction.
  Follow up existing support questions; no unsupported cache controls.
- R05 Production architecture: move reviewed scoped native file ownership
  and lifecycle into main app; eliminate legacy unbounded response path
  for images. Integrate navigation, account ownership, cancel/close,
  recover safely, test failure handling. Keep live gate closed meanwhile.
- R06 HTTPS: verify integrated production transport with exact release
  trust asset, valid endpoints, invalid cert/host, redirect/downgrade,
  DNS IPv4/v6, private LAN, reverse proxy, timeout/size/cancel and no
  credentials on unintended destinations. Decide HTTP/private CA policy;
  no TLS bypass. Versioned CA and dependency security maintenance.
- R07 Credentials: safe actual remote input, masked display, minimal
  read scopes, revocation, redaction, no logs/storage leaks. Use session-only
  if supported persistent private key storage is not confirmed. If persistence
  chosen, verify platform-backed encryption and deletion/lifecycle on retail.
- R08 End-to-end: disposable real supported Immich server(s), actual
  native production app with synthetic accounts, verify permissions,
  retained cursors, already displayed/in-flight revocation policy, cache
  invalidation, background, restart, account change and failure cases.
  Existing hosted 3.4.2 contract passed; native offline audit passed 40
  accepted file responses across two accounts. Neither alone closes R08.
- R09 Video if offered: trusted native custom-header playback, no redirect
  leakage, ranges/seeks/retries, decoder/codec and audio behavior, release,
  account changes, storage/metrics/privacy and performance. If unresolved,
  remove private playback from v1 and its claims/permissions.
- R10 Controlled live gate: review all relevant evidence and explicitly
  authorize enabling login in a separate reviewed candidate; re-test actual
  complete production flow. No gate switch just for SBAP.

## P1: release quality and compliance

- R11 Feature completeness: albums, timeline, pagination, sharing, people,
  favorites, viewer/slideshow, reconnect, empty/error/loading and input UX;
  large libraries, varied image formats/rotation, focus/back/remote,
  localization, readable TV layout/accessibility. Test only shipped features.
- R12 Device QA: cold/warm startup, first image, latency, memory, long
  slideshow, repeated sessions, poor/offline network, resource exhaustion,
  interruption/sleep/resume, forced termination, reboot, upgrade/uninstall,
  privacy after session teardown. Use official test criteria, physical
  supported hardware and actual signed/store-equivalent candidate.
- R13 Security/release supply chain: current upstream Immich security
  advisories and pinned supported versions; dependencies, CA, SBOM, notices,
  secret scan, reproducible build provenance, CI tests, package validation,
  diagnostic exclusions, minimal privileges and release checksum/tag.
  Review applicable package arch (official Vega instructions specify armv7
  retail example; ARM64 VVD package alone is not a retail artifact).
- R14 Privacy/legal: final audited data flows, local data retention/reset,
  external self-hosted account distinction and deletion guidance, system
  metrics/crash behavior, public HTTPS privacy notice DE/EN, accurate
  Amazon privacy labels, publisher/contact, applicable German/EU obligations
  incl. trader status, age/content and export questions as applicable.
  No claim of zero telemetry without evidence.
- R15 Store listing: truthful title/description/keywords/category,
  free/no ads/no IAP proposal, regions/languages, original icons,
  Fire TV screenshots of shipped app, support/website/privacy URLs,
  age/content questionnaire and rights documentation. Verify current
  console asset specs and both OS tracks if sharing listing.
- R16 Review environment: separately approved isolated synthetic Immich
  demo accessible to reviewer via trusted TLS, regular restricted account,
  time-bounded credentials via private console testing instructions,
  no user media or unrestricted admin key; verify from outside network,
  availability during review, revoke after review with planned retention.
- R17 Release candidate: merge reviewed feature branch, version/build
  number, required manifest main category and actual target device filters,
  release build and signing/ingestion workflow; exact source and license
  delivery, regression re-run, security/privacy review, physical smoke,
  optional LAT when useful. Verify no real secrets or diagnostic artifacts.
- R18 Submission: check account permissions/identity and actual listing
  status; explicit approval of exact binary hash, metadata, scope and
  terms before upload/submit; respond to review, fix and re-test,
  verify public Live on Appstore and fresh store install/launch.
- R19 Operations: release notes, public setup/version/support docs,
  vulnerability contact, monitor reports and dependencies, escalation,
  stop distribution/update plan, review fixture cleanup, controlled update
  process. No secret logging or automatic data collection added.

## Separate Fire OS / SBAP track

Amazon's current cutoff is 2026-12-31 published app, not submission.
Confirm free-app eligibility, opt-in and timezone/account status with
existing private support case; do not disclose account details publicly.
Evaluate the separate Fire OS candidate independently and only submit
if its own hardware, safety, rights and store gates pass. Dec 15 is a
conditional target, not a promise. One listing with separate OS release
tracks is supported, subject to accurate common metadata/rights and
operator decision. Vega can follow later; deadline never relaxes gates.
No new Fire OS or console inspection in this planning review.

## Official references checked 2026-12-08

- https://developer.amazon.com/docs/vega/2.0/test-before-submission
- https://developer.amazon.com/docs/vega/2.0/app-submission
- https://developer.amazon.com/docs/vega/2.0/build-an-app
- https://developer.amazon.com/docs/app-submission/presubmission-checklist.html
- https://developer.amazon.com/docs/app-submission/test-criteria
- https://developer.amazon.com/docs/app-submission/add-store-listing-information
- https://developer.amazon.com/docs/app-submission/add-policy-and-compliance-details
- https://developer.amazon.com/docs/app-submission/user-account-and-data-deletion
- https://developer.amazon.com/docs/app-submission/submitting-apps-to-amazon-appstore
- https://developer.amazon.com/docs/app-submission/add-release-details
- https://developer.amazon.com/docs/vega/2.0/live-app-testing
- https://developer.amazon.com/support/legal/pml
- https://developer.amazon.com/support/legal/da
- https://www.developer.amazon.com/docs/reports-promo/small-business-accelerator
- https://immich.app/blog/immich-joins-futo
- https://github.com/immich-app/immich/security/advisories

Several linked pages were available as indexed official excerpts rather
than full page opens; recheck exact console and packaging requirements
on the selected release date. No legal opinion or store approval.

## Progress checkpoints (2026-12-08)

- R03 remains open: optional c-ares notice evidence prepared; exact
  Amazon SDK rights questions documented, not sent or resolved.
- R04 remains open: four profile attempts documented. Three complete
  automatically verified phases and a partial A-close observation;
  live audit confirmed 13 issued image responses at A-close, but
  window-query failure prevented the post-sample checkpoint.
  Defer repeated package churn; do not treat this as cache eviction
  or a completed two-account memory profile.
- R05 in progress: main-app connection slot now latches unconfirmed
  native cleanup and blocks new admission, with localized error and
  251 passing core tests plus SDK typecheck. Scoped native ownership
  still needs production wiring; legacy image routes remain gated.
- R01 working scope recommendation (not a public feature commitment):
  prioritize read-only photos and session-only credentials, HTTPS
  without trust bypass, DE/EN, currently reviewed Immich 3.4.2
  admission. Authenticated videos and persistent credentials remain
  conditional on their independent gates. No feature removal,
  distribution decision or live-gate change made here.

### R05 scoped screen integration checkpoint

Main-app source now routes future live album covers, gallery pages
and viewer previews through a scoped screen owner, with same-scope
page renewal and old capability invalidation. Demo image behavior
remains independent. Live person portraits use initials until a
separate reviewed route exists. Legacy native factory disconnected
from the main entry. 258 core tests, native scoped host test and
SDK typecheck passed. R05 remains open pending production native
module and actual main-app integration build/runtime, including
large pages, screen transitions and failure cleanup. No release
gate change or public feature commitment.

### R05/R06 scoped candidate checkpoint

New separately named production-scoped module and explicit production
root built for ARM64 with the reviewed c-ares/multi candidate. Read-only
route policy and distinct path admission tested; 260/260 TypeScript,
native host and three staging tests passed. The full gated main-UI
candidate built and validated with the exact native library and
pinned public CA. Installed under independent identity; first
startup exited without a known cause, one observed retry stable
and offline setup/library/gallery/preview displayed correctly.
No genuine native connection or retail test. R05 remains open
for actual scoped bridge runtime and integrated file ownership;
R06 remains open for end-to-end TLS/network tests with exact module.
R12 first-start stability and R13 final permissions, dependency
licensing/security and retail build still open. No production
login, upload, distribution or release approval.

### R05/R06 direct runtime and HTTPS composition checkpoint

Exact new scoped library passed 26 direct ARM64 VVD policy/session
checks using synthetic credentials and closed loopback, including
production JS bridge error mapping and source renewal. No successful
network response on device. Existing 46-case pinned host HTTPS
matrix and new real loopback TLS + scoped-core integration passed
(default host and pinned curl/c-ares), with exact synthetic PNG
hashes, pathname teardown, account replacement and independent
server ledger. R05/R06 remain open pending public-CA positive
Vega endpoint and actual main-UI live integration. R08 real Immich
server on exact native app, R04 renderer, R02 retail hardware and
R03 rights still open. Need approved synthetic HTTPS test endpoint;
no external service, Docker, DNS or certificate change made.

### R06/R07/R09/R14 preparation checkpoint

- R06: offline pinned-public-CA certificate preflight implemented and
  four tests passed; actual controlled public-trust identity and
  reachable endpoint still missing. No DNS/service/issuance changes.
- R07: session draft clearing, stale input rejection, foreground
  admission and requested no-autocomplete added; no persistent
  credential storage. Target input/privacy behavior remains open.
- R09: private video listing also gated off in future live UI; local
  demo remains. Photo-first working scope, not final product decision.
- R14: data-flow and retention draft updated for scoped photos,
  metadata, credentials, preferences and OS/media boundaries.
  Final legal/publisher review and actual device verification open.
- 262 core tests, SDK source typecheck and four identity tests passed.
  No new package built/installed due to elevated host memory pressure.

### R13/R15 dependency and storefront preparation

R13: native inventory now supports explicit scoped-module and architecture
selection, preserving legacy defaults. Six inventory tests passed.
Actual existing ARM64 candidate inventory recorded (9 explicit link
inputs, 8 bundled packages, 5 system dependency records). Three
upstream archive hashes, public CA and exact package verified. Official
indexed advisory review preliminary; stale/unavailable full pages,
JS/SDK vulnerabilities, rights and retail build still open.
R15: conditional DE/EN photo-first listing draft, original artwork and
native screenshot plan in STORE_LISTING_DRAFT.md. Naming/rights,
actual supported devices, final public URLs, real live functionality,
assets, legal declarations and console remain open. No external
submission or new build. Host memory pressure level 2.

### Support and R16/R17/R19 checkpoint

Amazon's previously reviewed public replies are recorded in the
renderer/live-gate documents: R02/R04 internally escalated, R07
session-only approach retained, R09 URL-specific headers partially
clarified; no gate closed. Private SBAP support remains pending.
R16 isolated reviewer environment, acceptance and cleanup plan drafted.
R17 offline evidence checker and deliberately blocked template added,
with seven host tests and CI integration. R19 operations/support/update
plan drafted. No deployment, endpoint, actual release candidate,
public contact or external submission created. R16/R17/R19 remain open.

### ARMv7 build-only checkpoint

Core CI push run 48129515355 at 3d51f75 passed both core and native-https
jobs. R13/R17: fresh separate scoped ARMv7 module and gated UI candidate
built and typechecked on SDK 2.0.15159. Actual VPT manifest/ABI checks,
strict candidate layout verification and native/JS inventory passed.
Existing ARM64 package unchanged. Five new package-check tests added
to core CI. R02/R12 remain open: no physical device, no ARMv7 runtime,
no complete current-device QA. R05/R06 live HTTPS and actual scoped
photo flow remain open. R03 rights still unresolved. No upload,
installation or final identity decision.

### R13/R12 minimal-network checkpoint

Separate ARM64 candidate without the optional template INetManager
declaration built, validated and installed on simulated Vega.
All existing packages preserved; same-process welcome, library,
gallery and photo preview visually verified on first launch.
Four optional network privilege information messages eliminated,
no privileges added. Media declarations retained per documented
W3C setup. Six package checker tests passed, previous core CI green.
Positive native HTTPS without INetManager, broader current-build
QA and physical-device tests remain outstanding. Not a release
manifest or live-gate approval.

### R11/R12 offline UI automation checkpoint

Latest f4769b0 core CI runs green. The installed minimal-network
candidate was no longer running at the next inspection; cause
unconfirmed. Mac pressure 2 stopped actual UI preflight. Added exact
independent candidate admission and same-process UI checkpoint guard
for the existing offline scenario runner. No automatic candidate
termination or global toolkit modification in this mode. Host stub
admission/orchestration and five guard tests passed; actual advanced
UI scenarios remain unexecuted. No build, new installation, live
login or release approval.

### R11/R12 manual minimal-network UI follow-up

When host pressure returned to normal, repeated preflight passed,
but the existing automation-toolkit flag was absent. Direct remote
input used instead, with exact same-process visual checks. Fullscreen,
OK reveal, automatic slideshow advance/pause, return focus,
English/German switch and restore, local video start/play/pause
and return to logged-out welcome passed the observed checkpoints.
Paused video seek changes the UI clock but forward target frame
was not displayed; decoded-frame seek/resume remains open. No
automated scenario pass, full preferences/paging/lifecycle or
retail claim. Prior unexplained process exit remains unresolved.

### R09/R11/R12 paused-seek follow-up

Exact RGB comparison of previous synthetic captures confirms
identical paused/forward/backward video crops, despite clock changes.
New bounded local FFmpeg crop verifier and three regression tests;
video UI scenario separates clock from frame evidence and captures
resume checkpoint. Early toolkit absence guard tested. Actual
same-process follow-up blocked by unavailable Mac window capture;
no remote input or new runtime result. Extended demo and quality
mode on-device checks remain open, as do video resume/EOS and
private playback. No player implementation or release gate change.

### R11/R12 hosted extended-demo evidence and quality coverage

Verified completed actual hosted VVD run 48146691346 at c4a2892:
all six offline Appium scenarios passed, including extended
album/photo paging and focus. Hosted x86_64 app had no native
libraries. Core CI also green. Added quality-main to fixed
disposable hosted suite with explicit local preference approval,
same-process checks and both ready/quality screenshot checkpoints;
stub tests and 262 core tests pass, actual seven-scenario result
pending. Corrected R16 permission list to match reviewed setup.
Local minimal-network process absent, host pressure 2; no local
relaunch. Native successful photo flow, video resume, current
local quality and retail QA remain open.

### R11/R12 hosted quality test correction

Run 48169647635 passed the six established scenarios but failed
quality-main at the stale settings focus route (repeat-on instead
of quality-thumbnail). Both core CI runs green. Added bounded
focus-driven navigation and six passing pure helper tests; actual
corrected hosted route not yet verified. No app feature regression
or quality-mode success inferred from the failed run. Local Mac
pressure 2; no additional device work. Live gate unchanged.

### R06/R08 HTTPS negative-response recovery extension

Existing production scoped host TLS fixture expanded to 23 exact
requests, including 13 rejected image responses, two rejected/
suppressed metadata responses and subsequent successful image/
version requests. Exact envelopes, no image leases or residual
image files at rejection checkpoints, valid release and independent
request ledger passed on both local and pinned curl/c-ares host
variants. Production code unchanged. No positive public-CA Vega
runtime test, actual Immich end-to-end scoped transfer, decoded
pixel limit or retail proof. Both core CI runs at 276925d green;
corrected hosted quality scenario still in progress at inspection.

### R04/R06 image dimension admission checkpoint

Production scoped source now restricts declared static image
dimensions before private file ownership: thumbnail 1024 edge/
1 Mi pixels, preview 4096 edge/8 Mi pixels. Conservative temporary
policy; animation and unsupported formats rejected, no full codec
or renderer memory bound. Sanitized parser corpus passed, three
staging tests and production session test passed. Actual scoped host
TLS fixture expanded to 26 exact requests and 17 rejected/suppressed
responses, including format mismatch and dimension limits. Valid
wide preview accepted and released; same valid PNG rejected as
thumbnail. Both host transport variants passed. Native device
rebuild and real Immich format/renderer tests still required.
Hosted offline UI run 48181082995 passed all seven scenarios,
including both image quality labels and preview restoration.
No live-gate, hardware, license or release approval.

### R06/R08 partial-image cancellation checkpoint

Host real TLS test now verifies partial thumbnail cancellation
and active preview-session close, server-side peer termination
before timeout, stale-token rejection, file cleanup, valid
recovery and replacement account. Both host variants passed
31 exact requests each. Previous image-admission core CI runs
at f26b736 fully green. No Vega runtime or retail proof.

### R05/R13 bounded-image ARM64 native build

New independent scoped 0.0.2 ARM64 Release module compiled and
packed; ELF and exact tar layout/library verified, native inventory
recorded. Prior dependencies copied after both fresh offline
install attempts failed missing cache; not a clean build.
Earlier native libraries unchanged. Consumer build, ARMv7
rebuild, actual runtime and real public-CA image transfer remain
open. No installation, new privileges or live gate change.
