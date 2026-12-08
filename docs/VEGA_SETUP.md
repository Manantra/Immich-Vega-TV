# Vega integration: offline prototype

The repository contains application code and a script for generating the official native Vega project. Generated SDK files are not checked into Git. The first native VPKG build succeeded on December 2, 2026; see [NATIVE_CI.md](NATIVE_CI.md) for packages and verified build status. Device startup is not yet verified.

## Build with Vega SDK 2.0

Install [Vega SDK 2.0](https://developer.amazon.com/docs/vega/2.0/) and select the installed 2.0.x SDK using the CLI. Configure access to the Amazon package registry according to the SDK instructions. Install FFmpeg with libx264 and ffprobe for the synthetic video fixture. Then, from the repository root:

    bash scripts/prepare-vega.sh
    cd .vega-local/ImmichVegaTV
    npm install
    npm run build:app

The script generates the official React Native 0.83 helloWorld template, preserves its app registration, replaces its App.tsx default export with our component and updates the OS version manifest. It refuses to overwrite an existing project. Generated files are ignored by Git. Check the original template, manifest and dependencies before building. Before running the build, verify the Babel configuration against Amazon's [Media Player Setup](https://developer.amazon.com/docs/vega/2.0/media-player-setup); preserve the generated RN 0.83 preset and other settings rather than blindly replacing them. The package ID is provisional (com.manantra.immichvegatv). The current target and minimum OS are 2.0; older devices are not yet supported.

See [Amazon's build guide](https://developer.amazon.com/docs/vega/2.0/build-an-app). Use Vega Studio to launch the virtual device and run the generated project. The VPKG architecture must match the target device.

## First smoke test

Open offline demo, select Demo landscapes and verify the three thumbnail tiles. Check directional navigation, the visible focus indicator and Back navigation from a photo to its gallery page. Switch between Deutsch and English in Settings and verify translated screens. Open a photo, test previous/next including wrapping from last to first, then start a slideshow. Change the interval in the gallery (5, 10 or 15 seconds), pause/resume and check that Back stops playback. A slideshow advances only after image load and loops through the currently loaded photos; it does not fetch another server page automatically. Verify there are no network requests from the demo transport. Test focus restoration, loading/error states, font size and display scaling.

The photo grid displays at most 12 thumbnails per local page and fetches previews sequentially, with no persistent thumbnail cache. Album tiles load optional Immich cover thumbnails, with a count fallback and a maximum of 12 albums per page. Preview images are thumbnail-sized and not full resolution. Language and slideshow duration are persisted through the Vega RN 0.83-compatible AsyncStorage package configured by the bootstrap script. Verify preference persistence across a cold restart, settings reset, unavailable storage and cover image failure on the virtual device. No secrets or image data are written by the preference store. See [storage docs](https://www.developer.amazon.com/docs/vega-api/2.0/react-native-async-storage) and [privacy draft](PRIVACY.md). All actual native rendering, remote input and slideshow timing remain unverified until the SDK build runs.

## Release-blocking security checks

Live server login is deliberately disabled in the application. React Native's documented fetch limitations include redirect:manual and credentials:omit; redirect:error and credential isolation must be proven on the actual Vega transport before enabling live access. A response-level redirected check is not sufficient to prevent secret disclosure.

Use two controlled HTTPS test origins and an expendable dummy key, never production keys. Test 301, 302, 303, 307 and 308 for GET and POST, including cross-origin and HTTPS-to-HTTP redirects. The destination must not receive the API key. Verify cookie isolation, TLS errors and timeouts. If native fetch cannot enforce the policy, implement a verified alternative transport before enabling login. See [networking reference](https://developer.amazon.com/docs/react-native-vega/0.83/network).

The core API client targets Immich v2/v3 with mocked tests only. Validate required scoped read permissions, shared albums, pagination, preview formats and supported versions against a disposable Immich instance before any release.

## Automated tests

    node --experimental-transform-types --test tests/*.test.ts

The tests run without the Vega SDK and without network access. The native SDK build passed on GitHub Actions. Rendering and actual device testing remain pending.

## Library and favorites smoke test

Open the offline demo, select Photos by date, verify two photos on the first server page and load the remaining photo. Open Favorites and verify only the two preselected favorites appear. Return to the library, then open the album and verify all three photos. Verify date labels, slideshow scope, and Back navigation. These are read-only views: marking or unmarking favorites is not implemented. Timeline and favorites explicitly request timeline visibility to avoid including archived/hidden items by default in v3. The current implementation uses the legacy flat metadata search supported by v2/v3 and relies on server-default descending date order; cursor-based search migration and live server validation remain pending.

## People and larger previews

Open People in the offline library, select either synthetic demo entry and verify the corresponding gallery, then return to the same people page. Demo portraits are abstract landscapes, not real faces. Verify missing portrait and unnamed-person fallbacks, page navigation and hidden-person filtering with a disposable test server. The app reads server-managed person groups; it does not run facial recognition locally or edit people.

The viewer requests Immich's server-generated preview (6 MiB encoded response limit), with a thumbnail fallback (2 MiB limit) on server/format failures. Authentication and network failures are not retried. These limits check Content-Length and downloaded byte count; they do not bound native fetch buffering or decoded image memory. Actual preview dimensions depend on server configuration. No original-file downloads, 4K guarantee or verified high-resolution rendering yet. Verify WebP/JPEG rendering and native memory usage before release.

## Native video prototype

The library now has a separate Videos tab. It lists visible video metadata using read-only search. The offline demo contains one synthetic 20-second, silent H.264 MP4, generated locally by FFmpeg during setup. The script writes it to the generated project's assets directory and configures W3C media dependency and required manifest services. Confirm the RN 0.83 packager includes the asset in the VPKG and that file:///pkg/assets/immich-demo.mp4 is playable by the native media service; this path is an unverified assumption. If local-file URL playback is unsupported, use a verified local asset resolver/transport before releasing. No external video URL is used.

Smoke test: open the demo, Videos, then the demo file; press Play, Pause, seek ±10 seconds, resume, replay, and return using Back. Check time/duration updates, progress, background pause, failure/timeout behavior and repeated player open/close. Use actual Vega virtual device and hardware. CI checks the generated file with ffprobe, the manifest with a simulated SDK, and the video metadata and seek calculations; it does not compile or execute VideoScreen.tsx under Vega.

The Immich playback endpoint is constructed without credentials; private playback is explicitly blocked, including URL-mode redirects and native range requests. Implement and verify authenticated range streaming, redirects, TLS, token handling, codec support and playback lifecycle before enabling this route. Do not put API keys or auth tokens into media URLs. The documented native media services include OS media metrics; review actual data flows and disclosure before release. See [native media API](https://developer.amazon.com/docs/vega-api/2.0/README.amazon-devices_react-native-w3cmedia) and [Immich playback controller](https://github.com/immich-app/immich/blob/main/server/src/controllers/asset-media.controller.ts).

## View the real app on macOS (no physical Fire TV needed)

Amazon recommends Apple Silicon and at least 20 GB free. Intel Mac SDK support ends December 15, 2026 according to the current installation reference. Install Homebrew and Node 22.14 or newer; follow https://developer.amazon.com/docs/vega/2.0/install-vega-sdk for prerequisites and the official installer. The emulator is included. Check `vega --version`; the project is tested with SDK 2.0.15159. Download the ZIP from https://github.com/Manantra/Immich-Vega-TV/actions/runs/46996689101/artifacts/15665939279 (GitHub login required, artifact retention is limited). Unzip and locate `immichvegatv_aarch64.vpkg` on Apple Silicon or `immichvegatv_x86_64.vpkg` on an Intel Mac. From the package directory:

```bash
source ~/vega/env
vega virtual-device start
vega run-app immichvegatv_aarch64.vpkg com.manantra.immichvegatv.main -d VirtualDevice
```

On Intel substitute the x86_64 package filename. Navigate with arrow keys, Enter, Escape, or the virtual remote. Stop with `vega virtual-device stop`. Amazon account registration is optional for testing that does not use Amazon services. The tested host is Linux x86_64 CI; the macOS instructions are from Amazon's documented CLI, not a local Mac verification. Live server login remains disabled. See https://developer.amazon.com/docs/vega/2.0/run-apps .

## Native networking diagnostic: live login remains blocked

On December 3, 2026, the separate `com.manantra.immichvegatv.netprobe` diagnostic app was compiled with Vega SDK 2.0.15159 on an Apple Silicon Mac and executed on its aarch64 VVD. The probe passed direct reachability against a loopback-only synthetic HTTP server and tested native global fetch with `redirect: 'error'` and `credentials: 'omit'`.

Actual host-side destination logs showed all 20 redirects were followed, and every destination received the synthetic x-api-key. These were five redirect statuses (301/302/303/307/308), GET and POST, same origin and a second origin with the same loopback hostname but a different port. The app returned HTTP 200 in all 20 cases, not a rejection. The synthetic cookie appeared on omit-to-omit and include-to-omit requests; the include control was positive. These are HTTP loopback observations, not a trusted HTTPS test or a cross-hostname test. No production host, actual key, personal photos or real account was involved.

Diagnostic sources: `tests/NetworkProbe.tsx` and `tests/network_probe_server.py`. They are deliberately outside the production source tree. The server binds only 127.0.0.1, uses fixed ports 18781/18782 and a public dummy credential, and emits only known case labels and booleans. The distinct diagnostic app was uninstalled, both reverse mappings removed, the server stopped, and the ordinary app reinstalled/launched. The two ports were confirmed not listening after cleanup. Local diagnostic files and screenshots remain under the ignored .vega-local directory.

Do not enable a production global-fetch transport, do not relax HTTPS requirements, and do not rely on checking response.redirected after a request. Evaluate a native TurboModule with a verified HTTP client (e.g. libcurl, subject to Vega ABI and packaging constraints). Require a single HTTPS origin, verified TLS certificates and hostnames, no automatic redirects or cookies, no URL credentials, bounded response streaming, cancellable requests, sanitized errors and no header logging. Repeat the direct-control/redirect/cookie matrix with trusted HTTPS, two distinct hostnames, HTTPS-to-HTTP redirects, invalid TLS and abort tests before any live key is used. Physical Fire TV hardware is a separate release gate.

The local diagnostic build initially failed due to a stale-looking Metro/Watchman file index (the allegedly missing Babel helper existed and Node could resolve it). A generated-project-only Metro override with resolver.useWatchman=false and resetCache=true allowed the diagnostic build to succeed. This was not a production source change.

## Supported platform integration policy

Use documented Vega OS 2.0 public APIs and the SDK-generated Turbo Module templates, not private system interfaces. Amazon explicitly documents third-party native library packaging using libcurl as an example: https://developer.amazon.com/docs/vega/2.0/linker-namespacing . Follow its public ABI rules and https://developer.amazon.com/docs/vega/2.0/create-turbo-module and https://developer.amazon.com/docs/vega-api/2.0/porting-libraries . This makes a bundled HTTP client via a supported Turbo Module a candidate, not an already tested or Amazon-certified implementation. First verify whether a supported platform networking API meets the required redirect and credential semantics. No reliance on device shell curl, private libraries, developer-mode port forwarding, debug proxy configuration, modified trust stores, disabled TLS validation or a companion proxy in the shipped app. Local loopback probes and VDA are development-only. Any candidate must pass the documented HTTPS security matrix and official compatibility checks; seek clarification through the Vega Developer Forum if public API support is unclear. The SDK-generated basic-turbo-module template was created locally in the ignored .vega-local/NativeTransportProbe folder; no production native dependency or live login has been added.

## Verified official TurboModule baseline (Apple Silicon)

On December 3, 2026, the SDK 2.0.15159 generated standalone basic-turbo-module template named ImmichTransportProbe compiled unmodified with the documented `npm install` and `npm pack` flow on the M4 Mac. The npm tarball contained Release shared libraries and the generated module manifest for aarch64, armv7 and x86_64. The separate diagnostic consumer app (source retained at `tests/NativeModuleCheck.tsx`) installed the local tarball using npm, passed SDK TypeScript checks and built all three VPKGs. Installing the aarch64 VPKG in the VVD displayed NATIVE MODULE PASS — version 1, using the template's actual native getMajorVersion() function. The test app was then terminated and uninstalled, and the ordinary Immich app was reinstalled/launched successfully. No network request was performed by this module. The local generated template/package name is not intended for public distribution. A production module must use our own package namespace.

Official workflow: https://developer.amazon.com/docs/vega/2.0/create-turbo-module . For reproducibility, generate `vega project generate -t basic-turbo-module -n ImmichTransportProbe --idlPackage com.manantra.immich.transportprobe --outputDir <new-directory>`, run npm install and npm pack in that directory, then install the resulting tarball into a separate SDK-generated Hello World app. Use the retained test component as the app entry, with both named App and default exports. This smoke test is manual, not yet automated in CI. The existing diagnostic app had a local Metro watchman/cache adjustment from the prior experiment; the native module template itself was unchanged. Do not copy SDK binaries into source control.

Candidate implementation: bundle an upstream libcurl build and its non-public-ABI dependencies per https://developer.amazon.com/docs/vega/2.0/linker-namespacing . Choose supported, maintained TLS backend and certificate trust source; no reliance on private OS trust-store paths. The actual libcurl library, TLS backend, certificate bundle and build recipe have not yet been selected or built. Require explicit CURLOPT_FOLLOWLOCATION=0, CURLOPT_PROTOCOLS_STR=https, CURLOPT_SSL_VERIFYPEER=1 and CURLOPT_SSL_VERIFYHOST=2, with every option's result checked; do not enable cookie engine, unrestricted authentication or credential logging. See https://curl.se/libcurl/security.html and upstream option references. Verify asynchronous worker execution, cancellation, bounded reads, trusted HTTPS, TLS failures, redirect destination logs and cookie isolation before integrating with the production client. The successful native bridge test does not establish HTTP safety or Appstore certification.

## Upstream HTTP/TLS dependency build (diagnostic only)

Selected stable curl 8.23.0 (October 14, 2026) and OpenSSL 3.5.10 LTS (December 1, 2026; LTS support through April 2030). Release and license references: https://curl.se/docs/releases.html, https://openssl-library.org/source/, https://curl.se/docs/install.html. The official release-asset SHA-256 digests were obtained from the upstream GitHub release API over verified HTTPS and pinned in `scripts/stage-transport-sources.py` and the CMake ExternalProject definitions. The host Python urllib trust setup failed; the downloads used the normal host curl HTTPS validation instead. No trust store was modified. Both archives were downloaded and hash-verified on the M4 Mac. Three regression tests cover cached verification and rejection of corrupt downloads; no binary archives enter Git. Source releases must be reviewed and updated for security advisories before publishing. OpenSSL/curl notices and CA bundle license/update policy remain release tasks.

The official SDK-generated NativeTransportProbe uses `native/transport/OpenSSL.cmake` and `native/transport/Curl.cmake` as diagnostic-only CMake includes, reusing the Vega cross compiler, sysroot and flags. Run `python3 scripts/stage-transport-sources.py .vega-local/transport-upstream` from the repo root. In the generated module add the Curl.cmake include after the module target definition, then use `vega build -t aarch64 -b Release --cmakeFlags=-DIMMICH_TRANSPORT_SOURCES=<absolute-source-directory>`. The diagnostic getString implementation returns curl_version() and includes curl/curl.h. OpenSSL built successfully, then curl built successfully but headers initially landed under SDK's final-package DESTDIR. The corrected ExternalProject install clears DESTDIR only for the dependency's private CMake installation (not the final Vega package); the ARM64 module linked successfully. The first curl configure warned HTTP_ONLY/CURL_USE_LIBIDN2 were unused; corrected to actual upstream option names and individual protocol switches. TLS backend OpenSSL, cookies, netrc and proxy build flags were inspected in the generated cache. No claim that every optional protocol is excluded; the actual request implementation must independently enforce HTTPS. The ELF dependency list for ARM64 includes libkeplerscript.so, libapmf.so, libc.so.6 and ld-linux-aarch64.so.1, not external libcurl/libssl/libcrypto (linked statically). The probe still contains no real HTTP request method. Runtime loading and all-architecture build are separate checks. The production app has not been linked to these libraries.

The production packages previously installed on the Mac (1f6b38c) passed official `vega exec vpt validate` for all three architectures; no ABI/manifest errors. Informational messages about missing icon and optional network manager privileges remain, and we must not request unnecessary Wi-Fi/admin permissions. `scripts/verify-packages.sh` now requires this exact official command for every VPKG, with a stub regression for failure. Reference: https://developer.amazon.com/docs/vega/2.0/abi-check . No ABI bypass flag used. Static third-party linking remains subject to strict ABI and license review. No release certification claim.

### All-target dependency build and runtime result

The all-target Release build completed successfully on the Mac (armv7, aarch64, x86_64), followed by JS build and local npm pack of the already-built SDK module. The separate consumer passed the SDK TypeScript check, compiled all three VPKGs, and all three passed the default official VPT strict ABI validation. VPT warned that the native module uses dlopen; investigate actual runtime dependencies before production, not suppress the warning. No ABI validation bypass was used. The module consumer calls getString('version') synchronously in render, returning curl_version(). Its ARM64 VPKG installed and launched, but the device subsequently terminated it with AppNotResponding. The crash report confirms that reason and the module library is mapped; the exact stuck thread/function is not yet established. No successful version display was observed, so native HTTP/TLS runtime functionality is not confirmed. Next diagnostic should separate module loading from the version call and investigate with the officially supported debugging/symbolication tools and asynchronous worker pattern, not disable the system watchdog. The test app was uninstalled and the ordinary Immich app was reinstalled/launched and verified running. Neither new libraries nor a transport were installed in production. No HTTPS request has yet been made by the new module. The local generated artifacts, including earlier misplaced dependency staging files, remain isolated from tracked source and release packages.

## Pinned native HTTP/TLS library diagnostic (2026-12-03)

The staged native TurboModule consumer now passes the actual runtime version checks for libcurl 8.23.0 and OpenSSL 3.5.10 on the M4 VVD. See [native transport diagnostic](../native/transport/README.md) for reproduction and limitations. The prior startup ANR is not conclusively diagnosed. This supersedes the earlier statement that the TLS library has not been selected or built for the diagnostic, not the release-blocking network requirements. No HTTP request, TLS trust source, secure storage or live login is verified by this experiment.

## Offline slideshow and remote focus verification (2026-12-03)

The viewer now exposes its running/paused state and current display interval,
allows pause during image loading, and prefers an enabled navigation control
when mounting the viewer. A gallery with more unloaded server pages explicitly
states that its slideshow only includes the currently loaded photos.

The component-specific public Vega lifecycle hook useKeplerAppStateManager
replaces generic React Native AppState in the main app. Only the active
component may run the slideshow. Leaving that state stops playback and clears
live connection state; it must not automatically resume on return. The actual
background-event delivery and native teardown remain unverified.

The disposable VegaSlideshowLifecycleProbe.tsx verified foreground JavaScript
timers at 1, 5, 10 and 15 seconds on ARM64 VVD. The first Enter was too early
to start the test; the subsequent Enter produced all four timer log entries
with the component state active. A Home injection did not produce an observed
background callback, so that part is inconclusive. The diagnostic was removed.

The Appium scenario now uses D-pad inputs with target focus verification rather
than coordinate-based clicks. Earlier runs had a hanging screenshot request,
missed clicks and intermittently unavailable screens. Switching to the
diagnostic app also displaced the main app on this VVD. Reinstall the actual
main app using vega run-app before testing it again. The runner now checks for
a simulated TV device and the installed main component and terminates an
existing main-app process before the driver activates it. No saved language or
interval preference is cleared.

For the focused test and full scenario, respectively:

```bash
IMMICH_UI_SCENARIO=slideshow IMMICH_UI_NO_SCREENSHOTS=1 bash scripts/run-vvd-ui.sh
IMMICH_UI_NO_SCREENSHOTS=1 bash scripts/run-vvd-ui.sh
```

Both completed successfully on the ARM64 VVD at the selected five-second
interval. The first image rendered, the second was reached automatically,
pause held the image beyond the selected interval, and resuming wrapped to
the first image. The full scenario also passed library, pagination, manual
next/previous, favorites, Back and disconnect checks. Screenshot capture
was explicitly disabled because of the driver hang, not counted as passed.
The 56 TypeScript tests, SDK typecheck, and all three architecture builds and
package checks passed. Live login remains gated; no hardware or real Immich
server was tested. The earlier license/source draft describes the previous
binary and must be refreshed before a release of this revision.

## Local video controls — verified 2026-12-03

The player uses the public component-specific Vega lifecycle manager. It
allows playback and seek only in the active state, prevents overlapping
play requests, attempts to pause on a non-active state or teardown, and
displays the native position rather than optimistically setting it to a
requested seek target. The bundled local synthetic MP4 remains the only
permitted video source. No remote URLs or credentials are passed to W3C media.

```bash
IMMICH_UI_SCENARIO=video IMMICH_UI_NO_SCREENSHOTS=1 bash scripts/run-vvd-ui.sh
IMMICH_UI_NO_SCREENSHOTS=1 bash scripts/run-vvd-ui.sh
```

The ARM64 VVD video scenario passed using the actual application: the local
fixture opened initially paused at zero, playback advanced the native clock,
pause held the position, forward/backward seeks changed the reported native
position, reopening returned to zero and paused, and remote Back returned
to the library. The full photo/slideshow regression passed afterward.
The SDK typecheck, 56 core TypeScript tests, and all three architecture
builds and package checks passed. This verifies local player controls and
clock reporting, not visual frame quality or audible playback (the demo is
silent). Background event delivery, native deinitialization under interrupted
playback, end-of-video replay, real hardware, authenticated streaming and
codec coverage still require testing. Screenshots were disabled because
of the previously observed driver hang. The older source draft describes
a previous binary and needs refreshing before release.

## Video end-of-stream and replay — 2026-12-03

The extended video test on the previous build reached the native end of the
20-second fixture but could not restart playback with the old seek-and-play
path (20-second wait for the playing state expired). No assumption is made
about the internal native cause. The viewer now distinguishes ended from
paused and offers a localized Replay action. Replay remounts the player
instance, using the existing serialized asynchronous cleanup/initialize
sequence and only the documented player API. Seeking is disabled in the
ended state. A new play is requested once after metadata is ready, only
with explicit replay intent and an active component; non-active lifecycle
events invalidate that intent. Opening a video normally remains paused.

The extended video scenario passed on the actual ARM64 VVD build:
play/pause and native forward/backward positions, natural end-of-stream,
replay and a position below five seconds, Back while playing, reopening
paused at zero, and Back to the library. All 56 core TypeScript tests,
SDK typechecking, three architecture release builds and three strict
package checks passed. The test verifies observable player behavior, not
that every native resource was released or that every lifecycle race is
resolved. Background callback delivery, actual rendering quality, audible
playback, authenticated streams and physical hardware remain unverified.
No security or trust policy was changed.

## Serialized player resource ownership — 2026-12-03

The player lifecycle queue reserves an exclusive slot from construction
through asynchronous deinitialization. A second instance cannot initialize
until the prior cleanup resolves successfully. Closing a queued lease skips
initialization; closing during initialization waits for it to settle before
cleanup. Close is idempotent. Cleanup rejection blocks further player
initialization for the life of the application process rather than risking
overlapping native resource ownership. Five new host unit tests cover these
paths including partial initialization failure.

The extended video scenario adds three repeated open/play/Back cycles.
Two complete ARM64 VVD runs passed (including existing pause, seek, EOS,
replay and reopen checks). A post-run log query did not retain the lifecycle
events, so the second run captured the filtered IMMICH_VIDEO_LIFECYCLE
messages live through loggingctl log -f. The single process logged six
successful initializations and five explicit successful deinitializations,
including the final instance. Instance 3's two deinitialization log
messages were absent; instance 4 could initialize only after the
application's cleanup queue resolved successfully. This is indirect
evidence for instance 3, not a complete native trace. There was no observed
cleanup failure. All 61 TypeScript tests, SDK typechecking, three release
builds and three strict package checks passed. These checks do not prove
absence of native memory leaks, hardware behavior or reliable background
callbacks. No trust policy or live-login gate was changed.

## Repeated local video memory measurements — 2026-12-03

This performance finding concerns release revision
3475ae111b976776302fee158d5263218066e640 on ARM64 VVD. The official SDK
Perf CLI 2.0.0 Memory Monitor provides the scoped PSS, USS, RSS and native
heap counters. The ordinary developer shell process listing only showed
its own isolated processes. No root access, trust-policy changes, forced
garbage collection or private system APIs were used. Telemetry was disabled
for the performance command.

The optional test uses a pseudo-terminal to send the documented quit
command to the interactive Memory Monitor, not a redirected terminal input
(which caused an unsupported socket operation in the initial exploratory
run). The profiler's own diagnostics and raw samples stay local. Run on
the disposable emulator-5554 only; select a fresh output directory:

```bash
IMMICH_UI_SCENARIO=video-memory IMMICH_UI_NO_SCREENSHOTS=1 \
  IMMICH_MEMORY_OUTPUT="$PWD/.vega-local/video-memory-cycles-new" \
  bash scripts/run-vvd-ui.sh
```

The measured test passed all twelve open/play/Back cycles and returned to
the library. The monitor exited successfully; all 287 samples belonged to
one app PID. Seventeen phase medians use 146 samples (8–14 per phase).
After Back, the test waits one second then measures for three seconds;
the final video-list idle phase lasts five seconds. Phase attribution is
based on host receipt time. The following are raw monitor values:

| Phase | TOTAL_Pss | OTHER_Uss | OTHER_Rss | TOTAL_NativeHeap |
| --- | ---: | ---: | ---: | ---: |
| Baseline video list | 71632 | 47268 | 146448 | 3970 |
| First playing | 109939.5 | 82070 | 189274 | 4278 |
| Closed 1 | 110102 | 82236 | 189440 | 4526 |
| Closed 6 | 122772 | 94900 | 202104 | 6598 |
| Closed 12 | 131648 | 103776 | 210980 | 7050 |
| Final idle | 131647.5 | 103776 | 210980 | 7050 |

PSS increased by approximately 83.8% from the initial video list, and by
approximately 19.6% relative to the first post-close phase. USS also
increased substantially. This is an unresolved retained-memory finding,
not a demonstrated native leak or a passing memory budget. First-use
library/decoder loading may explain part of the jump; subsequent growth
needs investigation. The monitor covers the app process, not all media
service allocations. A longer idle interval, no-play/navigation control,
and heap profiling are needed to distinguish caching, JS GC and native
retention. The official tool warns that virtual-device KPIs cannot be
treated as physical-device numbers. No release or live-login gate has
been cleared. Raw data is kept in .vega-local/video-memory-cycles/;
do not commit local recordings or device logs.

Reference: https://developer.amazon.com/docs/vega/2.0/improve-performance-overview

## Video memory control comparison — 2026-12-03

The unchanged application binary from revision
3475ae111b976776302fee158d5263218066e640 was used for two additional
12-cycle control runs. Each run started a fresh app process. The navigation
control went back to the library and reopened the video list without
opening a player. The paused control opened the local fixture, confirmed
paused state and position zero, waited two seconds, checked that it
remained paused at zero, and returned to the video list without pressing
Play. The previous play run is the comparison reference. Loading a paused
video still prepares media and may allocate native decoding resources.
The three runs have similar initial PSS but are not randomized,
duration-matched replicated experiments.

```bash
for mode in navigation paused; do
  IMMICH_UI_SCENARIO=video-memory IMMICH_UI_NO_SCREENSHOTS=1 \
    IMMICH_MEMORY_MODE="$mode" \
    IMMICH_MEMORY_OUTPUT="$PWD/.vega-local/video-memory-$mode-new" \
    bash scripts/run-vvd-ui.sh || exit 1
done
python3 tests/compare_video_memory.py \
  .vega-local/video-memory-navigation-new/phases.json \
  .vega-local/video-memory-paused-new/phases.json \
  .vega-local/video-memory-cycles/phases.json
```

All 36 cycles across the three runs completed. The profiler exited
successfully in both controls. Raw sample counts were 318 (navigation),
309 (paused), and 287 (play), totaling 914 samples. The phase medians use
127, 155 and 146 samples respectively. The three app PIDs were distinct;
all samples within each run belonged to the same PID. Results in the
monitor's raw units:

| Scenario | Baseline PSS | First closed PSS | Final idle PSS | Delta PSS | Growth |
| --- | ---: | ---: | ---: | ---: | ---: |
| Navigation | 71652.5 | 72841 | 81774 | 10121.5 | 14.13% |
| Paused | 71788.5 | 109394 | 129870.5 | 58082 | 80.91% |
| Play | 71632 | 110102 | 131647.5 | 60015.5 | 83.78% |

Final native-heap values were 7006, 6982 and 7050 respectively (growth
3016, 2992 and 3080). The additional PSS growth between first close and
final idle was 8933, 20476.5 and 21545.5 respectively. Opening a video
without starting playback reproduced most of the excess PSS growth.
This narrows investigation toward initialization, preparation, surface
attachment, resource lifetime and runtime caching rather than just the
act of playback. The similar reported native heap growth in all three
runs does not locate the extra PSS. The five-second idle interval does
not establish eventual reclamation, and no allocation-level leak has
been demonstrated. Longer idle/heap profiling and independent repeated
measurements are required before attributing the difference to a
particular library or approving a memory budget.

Local raw data and comparison JSON remain in .vega-local/. The comparison
helper checks complete ordered phases, per-run PID consistency, distinct
run PIDs, finite nonnegative measurements, and minimum sample counts.
Five new unit tests passed. No application binary, network security policy
or release gate changed.

## Longer idle and Hermes heap measurements — 2026-12-03

Two additional paused-video control runs used the unchanged application
binary from revision 3475ae111b976776302fee158d5263218066e640. Both
completed twelve open/paused/Back cycles and returned to the library.
The optional extended-idle mode samples the video-list state in nominal
five-second windows ending at 5, 15, 30 and 60 seconds, with small host/UI
timing overhead. The optional heap mode invokes the official SDK Memory
Monitor with --js-heap --js-heap-interval 1. Its phase windows are five
seconds to accommodate the slower sample rate. The two profilers run
sequentially, not concurrently. No forced GC, native/private profiling
API, trust changes, or physical-device performance claims were made.

```bash
IMMICH_UI_SCENARIO=video-memory IMMICH_UI_NO_SCREENSHOTS=1 \
  IMMICH_MEMORY_MODE=paused IMMICH_MEMORY_EXTENDED_IDLE=1 \
  IMMICH_MEMORY_OUTPUT="$PWD/.vega-local/video-memory-long-idle-new" \
  bash scripts/run-vvd-ui.sh

IMMICH_UI_SCENARIO=video-memory IMMICH_UI_NO_SCREENSHOTS=1 \
  IMMICH_MEMORY_MODE=paused IMMICH_MEMORY_EXTENDED_IDLE=1 \
  IMMICH_MEMORY_HEAP=1 \
  IMMICH_MEMORY_OUTPUT="$PWD/.vega-local/video-memory-js-heap-new" \
  bash scripts/run-vvd-ui.sh
```

The PSS run collected 462 samples in one verified PID, with 185 samples
in 20 phase medians. The Hermes run collected 184 samples, with 92 samples
in 20 phase medians. The heap JSON does not expose a PID; the recorded
PID is null rather than an invented identifier. Thus the heap series
cannot independently verify PID continuity. The existing three-mode
comparison helper expects the original PSS-only, non-extended phase
sequence and is not intended for these extended or heap files.

| Phase | PSS (monitor raw units) | JS allocated bytes (separate run) |
| --- | ---: | ---: |
| Baseline | 71623 | 2088552 |
| Closed 1 | 109599 | 3240152 |
| Closed 6 | 121590.5 | 2571800 |
| Closed 12 | 130419.5 | 4138032 |
| Idle 5 s | 130419.5 | 4141344 |
| Idle 15 s | 130408 | 4147968 |
| Idle 30 s | 130408 | 4158272 |
| Idle 60 s | 130411 | 4178880 |

The PSS increase of 58788 raw units (about 57.4 MiB if interpreted as
KiB) remains after the observed minute. The separately measured allocated
JS heap grows from about 1.99 to 3.99 MiB and drops repeatedly as the GC
counter increases from one to four. The reported external bytes are
113442 throughout the phase medians. These are aggregate measurements,
not an allocation-level heap snapshot or evidence of specific retained
objects; the separate-run numbers must not be subtracted as an exact
memory accounting. The modest JS heap difference alone does not explain
the much larger PSS difference. The remaining issue is unresolved.

Exploratory breakdown of the prior navigation, paused, and play raw
monitor streams (median of first eight and last eight samples, not the
phase medians) showed the following differences:

| Metric | Navigation | Paused | Play |
| --- | ---: | ---: | ---: |
| TOTAL_Anon | +6964 | +37532 | +39224 |
| TOTAL_Libs | +161 | +17565.5 | +17723.5 |
| TOTAL_NativeHeap | +3016 | +2992 | +3080 |
| OTHER_NonCachedPss | +9980 | +41516 | +43296 |

These counters are not necessarily mutually exclusive. The results point
toward media/runtime initialization and retained anonymous memory rather
than only the JS heap, but cannot distinguish native allocations, caches,
mapping lifetime, or fragmentation. A focused diagnostic control separating
player initialization, source loading, and view attachment is a reasonable
next investigation, using only documented SDK interfaces.

All ten measurement-analysis tests passed (including the new heap and
invalid-value cases). Both UI scenarios passed. Raw files remain local
in .vega-local/video-memory-long-idle/ and .vega-local/video-memory-js-heap/.
The 300-second timeout applies only to memory scenarios. No app binary,
release gate, network behavior, or license was changed.

## Isolated native media initialization controls — 2026-12-03

The separate disposable MediaMemoryProbe project uses public VideoPlayer
initialize/deinitialize, src, loadedmetadata and paused/currentTime
interfaces, with KeplerVideoView in surface mode. It is not a production
app and has no Immich session or network calls. SDK typechecking, all
three release builds and vpt validate passed (ordinary manifest/meta
information remains). Both generated projects use W3C media 2.3.5 and
the local synthetic fixture is byte-identical (SHA-256
9d3a106125e5c093c89b9e91ec04eb1e3a340e77c83caf78894e09bae777004d).

To reproduce with a fresh generated project (do not overwrite existing
generated projects), from the repository root:

```bash
test ! -e .vega-local/MediaMemoryProbe || exit 1
vega project generate --template helloWorld --name MediaMemoryProbe \
  --packageId com.manantra.immichvegatv.mediaprobe \
  --outputDir .vega-local/MediaMemoryProbe
(
  cd .vega-local/MediaMemoryProbe
  node ../../scripts/configure-media.cjs
  mkdir -p assets
  cp ../ImmichVegaTV/assets/immich-demo.mp4 assets/immich-demo.mp4
  cp ../../tests/VegaMediaMemoryProbe.tsx MediaMemoryProbe.tsx
  printf '%s\n' "export {default, default as App} from '../MediaMemoryProbe';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  npm install --no-audit --no-fund
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release
)
vega run-app .vega-local/MediaMemoryProbe/build/aarch64-release/mediamemoryprobe_aarch64.vpkg com.manantra.immichvegatv.mediaprobe.main
for mode in init source surface; do
  IMMICH_UI_SCENARIO=media-probe IMMICH_UI_NO_SCREENSHOTS=1 \
    IMMICH_MEDIA_PROBE_MODE="$mode" \
    IMMICH_MEMORY_OUTPUT="$PWD/.vega-local/media-probe-$mode-new" \
    bash scripts/run-vvd-ui.sh || exit 1
done
```

Only run on the disposable simulated TV. After the test, remove the
diagnostic and restore the main app using the official Vega CLI.

All 18 cycles passed, including successful resolution of deinitialize
before each next cycle. Each mode used a distinct process, with complete
ordered phase sequences and no PID changes within its sample stream.
The init/source/surface runs collected 199/195/195 samples (589 total).
The 14 phase medians per run use 128/122/125 samples respectively.

| Mode | Baseline PSS | First closed PSS | Final idle PSS | Baseline delta | Post-first delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| Init only | 59508.5 | 75716 | 78879 | 19370.5 | 3163 |
| Source without view | 61588 | 87489 | 94757.5 | 33169.5 | 7268.5 |
| Source with view | 61387 | 99940 | 111950 | 50563 | 12010 |

The counters are raw monitor values. In the simplified diagnostic, memory
retention is reproduced without the main app's gallery, transport, or
player ownership queue. The increase occurs even without a media source,
becomes larger when a source is loaded, and larger still when the video
view is attached. The respective post-first-close changes are approximately
3.1, 7.1 and 11.7 MiB if the raw units are KiB. Successful deinitialize
completion does not guarantee immediate return of process memory.
The surface was mounted, but no frame-quality or surface-detach trace
was collected. These are separate short observational runs with different
initial baselines and no randomization; they cannot establish a particular
SDK defect, exact allocation ownership or an allocation-level leak.
Raw measurements remain local. The main app binary is unchanged.

Eleven measurement unit tests passed, including rejection of unknown
profiler targets. The diagnostic was removed and the unchanged main app
was reinstalled and confirmed running. No production trust or release
gate was changed. A controlled comparison of explicit source unloading
and/or documented surface detachment before deinitialize is the next
candidate, subject to confirming public API semantics.

## Media surface cleanup variants — 2026-12-03

The installed W3C media 2.3.5 API exposes optional showControls/showCaptions
props on KeplerVideoView and public setSurfaceHandle/clearSurfaceHandle
methods for KeplerVideoSurfaceView. An empty src produces an explicit
unsupported-source error in this SDK version; no empty-source reload was
attempted. See Amazon's Vega 2.0 references:

- https://developer.amazon.com/docs/vega/2.0/media-player-faq
- https://developer.amazon.com/docs/vega-api/2.0/classes.VideoPlayer.amazon-devices_react-native-w3cmedia

The disposable MediaMemoryProbe adds two modes. Lean uses KeplerVideoView
with both optional overlays disabled and explicit fit scaling. Detach
uses KeplerVideoSurfaceView, waits for metadata and an attached surface
handle, invokes clearSurfaceHandle with that handle while the view is
still mounted, requests view unmount and then awaits deinitialize.
An unexpected surface loss or failed detach blocks the diagnostic
rather than continuing with a new player. No private API or empty source
reload is used. Neither variant is part of the production app.

Rebuild the already-generated diagnostic using the updated
tests/VegaMediaMemoryProbe.tsx and follow the earlier isolated-control
instructions, selecting lean and detach as IMMICH_MEDIA_PROBE_MODE
with separate fresh output directories. Both SDK typechecks, all six
architecture builds and corresponding vpt validate commands completed.
Both six-cycle UI/profiling scenarios passed. The two new runs recorded
193 and 194 samples (124 and 127 used in 14 phase medians). Each run
used one PID, distinct from the original surface run and each other.
The original surface result is the historical comparison, not a
concurrent randomized control.

| Mode | Baseline PSS | First closed PSS | Final idle PSS | Baseline delta | Post-first delta |
| --- | ---: | ---: | ---: | ---: | ---: |
| Surface (previous) | 61387 | 99940 | 111950 | 50563 | 12010 |
| Lean | 61698 | 100412 | 113308 | 51610 | 12896 |
| Explicit detach | 61795 | 99754 | 110045 | 48250 | 10291 |

Raw units are as emitted by the official profiler. Explicit detachment
reduced the observed baseline delta by about 2.3 MiB relative to the
historical surface run, but does not demonstrate a reproducible
improvement in these separate short runs. It still retains substantial
process memory. The void clearSurfaceHandle call returning and the
deinitialize promise resolving establish API-level completion, not a
native allocation trace or verified hardware rendering quality.
Disabling overlays likewise did not improve the observed memory delta.
No application change is justified on this performance evidence alone.
Preserve existing player behavior, including accessibility options.
The next useful memory investigation would be allocation-level evidence
or a documented resource reuse experiment; do not treat these measurements
as proof of a specific SDK leak or apply repeated blind workarounds.

The diagnostic was removed and the unchanged main app restored. All
measurements remain local in .vega-local/media-probe-lean/ and
.vega-local/media-probe-detach/. Eleven measurement unit tests remain
green. Live login and streaming gates remain unchanged.

## Release native player on actual background transition — 2026-12-03

Before considering long-lived media player reuse, the Vega 2.0 media-app
requirements and crash guidance were reviewed. Unused native playback
resources must be released when the app is backgrounded; merely pausing
the player is insufficient. Synchronous resource release is recommended
where JS suspension may interrupt an asynchronous cleanup.

- https://www.developer.amazon.com/docs/vega/2.0/media-player-requirements
- https://developer.amazon.com/docs/vega/2.0/acr-summary-report
- https://developer.amazon.com/docs/vega-api/2.0/classes.VideoPlayer.amazon-devices_react-native-w3cmedia
- https://www.developer.amazon.com/docs/vega/2.0/foreground-background

The main app now handles a confirmed background or inactive event by
invalidating the active player's callbacks and replay intent, removing
listeners, pausing and calling the public deinitializeSync API on a
fully initialized player before navigation or awaiting anything. The
client-selected bound is 1000 ms, not an asserted Amazon performance
threshold. The shared release guard treats only a successful return as
a completed release, prevents double destruction, and makes the existing
ownership queue fail closed on an uncertain release. Normal unmount still
uses asynchronous deinitialize. A queued initialization cannot start
without active foreground state. A transition while initialization is
pending closes the lease and prevents source loading; the remaining
initialization/cleanup race is not yet demonstrated safe under runtime
suspension. The demo returns to the video list rather than automatically
resuming playback or restoring a saved playhead.

All 64 TypeScript tests passed, including three new release-guard tests;
SDK typecheck, three architecture release builds, strict package checks,
and the existing complete video regression passed. Actual background
testing initially hit two simulator limitations: the documented
vmsgr send os://home returned 255, and the documented KEY_HOMEPAGE input
did not change LCM visibility. Directly launching the installed simulator
launcher with the public Vega CLI did change LCM visibility to NOT_VISIBLE.
Returning with the CLI's pkg:// launch restarted the main app, so the first
background test verified synchronous release (about 95 ms between app log
messages) but failed the same-PID warm return assertion.

The final run used the documented orpheus:// warm route, with actual LCM
state and PID assertions and scoped lifecycle logs collected live.

```bash
# In a separate terminal, capture only the synthetic main-app lifecycle:
vega exec vda shell 'loggingctl log -f -v com.manantra.immichvegatv' | grep IMMICH_VIDEO_LIFECYCLE
# Then run the test (simulated TV only):
IMMICH_UI_SCENARIO=video-background IMMICH_UI_NO_SCREENSHOTS=1 bash scripts/run-vvd-ui.sh
# Stop the log stream with Ctrl-C after the test.
```

The final ARM64 VVD test passed: playing video -> NOT_VISIBLE -> same
PID VISIBLE -> video list -> reopen paused at zero -> play again -> Back
to library. The live log for PID 505671 recorded INITIALIZED followed
by DEINITIALIZE_SYNC and DEINITIALIZED_SYNC for instance 1, then
INITIALIZED and ordinary DEINITIALIZE/DEINITIALIZED for instance 2.
No cleanup failure was observed; the interval between synchronous release
log messages was about 68 ms. These are app-side timestamps, not hardware
KPI measurements or proof of zero native retained memory. Both successful
background releases were during active playback after initialization.
Background during initialization, interruption during an already pending
asynchronous release, display loss, physical hardware, retained-memory
investigation and resume-position persistence remain open. No player
pooling was introduced. The diagnostic findings do not establish that
retaining a loaded player across gallery navigation would be a suitable
certification-compliant optimization. No live transport, trust, or
release gate has changed. The previous binary source archive still needs
refreshing before release.

## Slideshow warm return and initialization lease guard — 2026-12-03

The background roundtrip helper is shared by the video and new slideshow
scenarios. It checks actual LCM visibility and requires the same component
PID on return. On the prior 72b9215 build the slideshow-background scenario
passed: the first image rendered, the app was backgrounded for longer than
the selected five-second interval, the same process returned, and the
slideshow stayed paused at its observed return position for longer than
one full interval. Explicit resume advanced to the other image. The test
does not observe the slideshow index during the invisible interval.

```bash
IMMICH_UI_SCENARIO=slideshow-background IMMICH_UI_NO_SCREENSHOTS=1 bash scripts/run-vvd-ui.sh
```

The player ownership queue now supplies an isOpen predicate to the
initialization callback. VideoInstance checks it before constructing a
player and again after awaiting native initialize, in addition to the
existing component-active guard. Two new deterministic unit tests cover
closing the lease while initialization is pending, preventing late source
setup, waiting for cleanup before another initialization, and the ordinary
open-lease path. This reinforces the existing cancellation guard; it does
not interrupt the native initialize promise or prove safe native cleanup
while JS is suspended. No undocumented SDK cancellation API was added.

The updated build passed all 66 TypeScript tests, SDK typechecking, all
three release builds and strict package checks. The complete video
regression and video-background scenario passed. For the latter, live
logs for PID 512199 recorded INITIALIZE/INITIALIZED and synchronous
DEINITIALIZE_SYNC/DEINITIALIZED_SYNC for the first player (about 73 ms
between the release log messages), then ordinary initialization and
asynchronous deinitialization of the second player in the same process.
No cleanup failure was observed. Background during the actual native
initialization window remains unverified. In this run the first
initialize completed in roughly 28 ms, well before the background event.
The reported times are app-side timestamps, not hardware performance
guarantees. Screenshot capture remained disabled. The retained-memory
finding, physical hardware tests, positive real-server validation and
release licensing work remain open. No trust or live-login gate changed.

### Photo quality preference (offline-validated)

The gallery, album covers and person tiles retain their existing
small thumbnail requests. The Settings screen now offers a
separate viewer/slideshow quality choice: **Server preview
(default)** or **Economy (thumbnail)**. English and German
labels describe the actual generated server size, not a
guaranteed output resolution. The choice is persisted with
language and slideshow duration using the existing preference
key. Older preference objects without the new field retain
their language/duration and default to preview. Reset restores
the default; invalid values are rejected by the client or
normalized to the default by the preference decoder. Only the
three allowlisted preference fields are stored.

The default uses the existing GET
/assets/{id}/thumbnail?size=preview endpoint and 6 MiB response
limit, with the existing thumbnail fallback on server/response
errors. Economy exclusively requests size=thumbnail and its
2 MiB limit; failure does not upgrade the request. Authentication,
permission, cancellation and network errors do not trigger a
fallback. No full-size/original download, arbitrary resolution
query parameter, new permission or admin API call is introduced.
The setting does not guarantee a 720p or 4K source: Immich's
generated preview dimensions depend on server configuration
(https://docs.immich.app/administration/system-settings/).
The earlier matched 720/1024 synthetic PSS comparison does not
measure the savings of this thumbnail mode on real libraries.
Compressed-byte caps alone do not bound decoded image memory.

The SDK 2.0.15159 typecheck and all 107 TypeScript tests passed.
Four new client tests verify exact generated-size paths,
security options, the limited fallback, failure handling and
pre-abort/invalid-mode behavior. The preference tests cover
migration, sanitization, persistence and reset. The privacy
draft has been updated.

An isolated offline consumer, ImmichQualityProbe, was generated
with the official helloWorld template and diagnostic package ID
com.manantra.immichvegatv.netprobe. It contained the current
src tree, the existing synthetic demo video, and only the
already-used official Vega React Native, storage and media
dependencies. It did not include the native Immich transport
or certificate/key assets. The three release packages and
VPT manifest validation/identity checks passed. The first
validation script incorrectly expected an ABI marker for a
package without bundled native libraries; the tool itself
reported zero manifest errors. The follow-up required that
manifest result and absence of bundled libraries/credentials.
No additional privileges were added to address informational
manifest warnings.

Using the established Appium runner with
IMMICH_UI_SCENARIO=quality-probe, the remote D-pad selected
Economy in Settings, opened the offline favorites viewer and
verified its ready/thumbnail labels. It then returned to
Settings, selected Server preview and verified the ready/preview
labels. Both viewer modes and the UI smoke scenario passed.
The test did not verify physical remote hardware, visual quality
at TV resolutions, a persistent preference after process restart,
or real-server image content. The demo images are identical in
the two modes. The previous native file delivery evaluation is
not integrated into this consumer.

After the diagnostic package was removed, launching the previous
main app failed because its component was no longer installed
on the simulated device. The reason for that unexpected absence
was not established. The exact existing main VPKG identity was
verified before reinstalling it, and the original main component
was confirmed VISIBLE (PID 1550928). We cannot establish whether
the previous emulator preferences survived that event. The
quality setting is validated in the isolated test package and
is now part of the repository source, but the restored main
binary remains the previous build. Future tests must account
for this unexpected package lifecycle behavior before assuming
that isolation preserves installed main app data.

Live connections remain disabled. The prior blocked cache-specific
test was not executed, renderer retention and physical hardware
remain release risks, and no server or trust configuration was
changed.

### Updated main-app quality build (not installed)

The main application was rebuilt from source commit
8a76d6ad0eb1a41cb95cc28381c69d64fcd22572 with Vega SDK
2.0.15159 (CLI 1.4.10, Node 24.22.1, npm 12.0.2).
The original SDK-generated project and all its packages remain
unchanged in .vega-local/ImmichVegaTV. The new output is in
.vega-local/ImmichVegaTV-quality-8a76d6a.

The separate staging tree reuses the already-generated project
configuration, package.json, package-lock.json and template
src directory, but contains the current repository src tree
as immich-app and the unchanged native-session entrypoint.
Only the pinned public CA and existing synthetic MP4 were
copied into assets. No previous build output, node_modules,
runtime state or user data was copied. The 0.0.2 native
module archive's SHA-512 matched the existing lockfile.
The disposable Metro configuration uses the earlier documented
useWatchman=false adjustment. npm ci preserved the lockfile;
npm's existing install-script restrictions were not relaxed.

Build commands in the staged project:

```bash
cd .vega-local/ImmichVegaTV-quality-8a76d6a
npm ci --no-audit --no-fund
./node_modules/.bin/tsc --noEmit --skipLibCheck
npm run build:release -- --reset-cache
cd ../..
bash scripts/verify-native-session-app.sh .vega-local/ImmichVegaTV-quality-8a76d6a
```

All 107 TypeScript tests, SDK typecheck, three Release builds,
official manifest and ABI validation and the existing CA/asset
checks passed. The old/new packaged manifest, native transport
library, public CA and demo video were compared byte-for-byte
for each architecture and were identical. The previous
packages' SHA-256 values were checked before and after the
build. Missing icon and optional network manager informational
messages remain; no new permissions were requested.

| Package | SHA-256 |
| --- | --- |
| immichvegatv_aarch64.vpkg | d5a83a52e0c12d4fc6ff2c927abe91461b9c6900d85ff07d92eca7b89978f710 |
| immichvegatv_armv7.vpkg | 9f70d65a5d2d995293e11b61fcf6941a949db7fa0e7792cc37e3167ffdaeeda6 |
| immichvegatv_x86_64.vpkg | c1ee9b580375f74f2c0453e2e15d6d3a8bd61de6202e4ff98b5bc26d0743d3a7 |

Local build-provenance.json records old/new hashes and sizes.
The new packages are development artifacts only, not a store
submission or a runtime verification of the updated main app.
The previous binary remained VISIBLE with the same PID 1550928;
no diagnostic package was installed and no application was
terminated or uninstalled in this step.

Amazon documents install-app and launch-app separately and
run-app as their combination:
https://developer.amazon.com/docs/vega/2.0/cli-tools
https://developer.amazon.com/docs/vega/2.0/run-apps
The documentation describes updating packages, but the
unexpected disappearance of the main component during the
previous diagnostic lifecycle has not been explained.
Do not infer that package replacement preserves local data
from these build checks. The new main binary is not installed
until the possible loss of local demo preferences is accepted.
The old VPKG is a binary rollback, not a backup of preferences.
No physical device or actual Immich server was contacted.
Live login remains disabled; the recoverable file transport
is still an isolated evaluation candidate, not integrated.

### Updated main-app quality build installed on VVD

After explicit user approval of possible local demo preference
loss, the previously validated aarch64 package from
ImmichVegaTV-quality-8a76d6a was installed using the official
Vega CLI on the simulated TV device emulator-5554. The new
and rollback package SHA-256 values and main manifest identity
were checked before installation. The same main component
launched successfully and was VISIBLE (PID 1554820).

The new quality-main scenario reuses the quality-probe
remote-navigation checks against the actual main component:

```bash
IMMICH_QUALITY_APPROVED=1 IMMICH_UI_SCENARIO=quality-main IMMICH_UI_NO_SCREENSHOTS=1 bash scripts/run-vvd-ui.sh
```

This scenario changes the local image quality preference and
finishes with the default server preview selected. Run it only
with authorization on the offline simulated device. Both
Economy and Server preview were selected using the remote
and both ready/quality labels were verified in the offline
favorites viewer. The Appium scenario passed with exit code
zero. All 107 TypeScript tests passed again.

The final main component was VISIBLE (PID 1555402). No
diagnostic app, fixture reverse mapping or Appium listener
remained. The original and updated package hashes still match
their recorded values; the local build provenance now records
installation and the successful UI test. The original package
is retained for binary rollback. Preservation of the previous
local preference values was not independently verified, nor
was quality preference persistence tested after a cold restart.
No physical device, real Immich server or personal photos were
used. Native private-file delivery is not integrated into this
main binary; the live-login gate remains closed.

## TV browsing focus and page orientation (2026-12-04)

The offline main-app candidate remembers the last successfully
opened library category or album and the selected person by
identity while that session is active. Returning to the library
or people list requests preferred focus on that entry rather
than always on the first category/person. Missing or off-page
album targets fall back to the timeline; missing person targets
fall back to the first visible card. Disconnect and new session
clear these in-memory choices. No new persisted preferences,
additional photo requests or image cache are introduced.

Album/photo page changes select the first card of the new
loaded page, and the page position reflects the number of items
already loaded, not an unknown server-wide total. Empty photo,
people and video views prefer the available Back control.
German and English labels distinguish loaded pages when more
server data remains. The existing viewer and slideshow logic
and live connection gate are unchanged.

Validation on the Apple Silicon host:
- All 190 TypeScript tests passed (including four browsing
  focus/paging cases). Python scenario syntax and shell syntax
  checks passed. The UI target admission regression passed;
  initial stub JSON quoting was corrected before the final test.
- The UI runner now resolves an unambiguous online simulated TV
  or accepts IMMICH_UI_DEVICE_SERIAL, checks the serial and
  Vega OS/profile, and explicitly routes the CLI and Appium
  session to that target. The memory-monitor scenarios still
  require emulator-5554. Read-only preflight accepted
  emulator-5554 and rejected the Android emulator and ambiguous
  selection on the actual host. The official Appium capability
  is documented at https://developer.amazon.com/docs/vega/2.0/appium-sessions.
- The new browse-focus Appium scenario checks directional input
  and focus on return from photo, favorites, person, people,
  videos and album without corrective navigation on return.
  It is prepared but not executed; native focus restoration and
  the D-pad route must still be verified. Multi-page edge cases
  are covered by unit tests, not by the small live demo fixture.

A fresh official helloWorld project with the previous reviewed
main build configuration and native session staging script was
built at .vega-local/ImmichVegaTV-browse-focus. SDK typecheck,
all three release builds and strict VPT validation passed.
Direct runtime dependency versions match the previous
quality-enabled main package. VPT unpack confirmed byte-identical
packaged manifest, native transport library, public CA and
synthetic video for each architecture; the stable main app
identity is unchanged. The previous ARM64 rollback package
digest was independently verified.

Candidate package SHA-256 values:

- aarch64: cc5f7a5c8983cff22f598ad91f821b868717f867a168cf396a2add6ad39d6680
- armv7: e8e785d4df36708a85e29aaaf554af359327d06ac8aa9f995e402edb12954356
- x86_64: c1e6313315c4487f381c14b13ccd0add22ec3c4c5ed21e356014202f77e97fbb

The candidate has not been installed. With separate approval
for replacing the installed main app (possible local demo
preference loss), use the verified ARM64 package and explicitly
bound official UI runner:

```bash
IMMICH_UI_DEVICE_SERIAL=emulator-5554 IMMICH_UI_SCENARIO=browse-focus \
  bash scripts/run-vvd-ui.sh --preflight-only
# Only after approval and installing the reviewed candidate:
IMMICH_UI_DEVICE_SERIAL=emulator-5554 IMMICH_UI_SCENARIO=browse-focus \
  IMMICH_UI_NO_SCREENSHOTS=1 bash scripts/run-vvd-ui.sh
```

No new native transport, trust changes, SDK update, physical
device tests, real Immich credentials or remote CI run.

### Browse-focus emulator runtime result

With explicit approval, the candidate ARM64 package was
hash-checked, validated and installed on the simulated Vega
TV via the device-bound official CLI. The previous rollback
package remained intact. The Appium 2.2.2 / Kepler driver
3.30.0 browse-focus scenario completed with exit code zero
(57.40 seconds including setup/install). Both emulators were
connected; only emulator-5554 was targeted.

Remote selection opened the offline library. All six
preferred-focus checks passed without corrective directional
input on return: selected photo, favorites category, selected
person, people category, videos category and selected album.
Screenshots were explicitly disabled. No private data,
server login, storage reset or real device test was performed.
The small demo does not cover multi-page focus transitions.
The first Appium health request failed while the local test
server was starting; retry succeeded and the scenario passed.
The installed main app was VISIBLE on independent inspection
after the run. The separate full offline regression was
started to check existing viewer/slideshow behavior.

Do not run older managed-memory or scoped-bridge diagnostic
runners against this updated app without reviewing the
restore target: they still pin the earlier quality-enabled
main package, not the new browse-focus candidate.

### Browse-focus full offline regression

The separately launched full Appium regression completed
with exit code zero in 67.00 seconds, using the same installed
candidate and explicit Vega simulator serial. It confirmed
the offline library, server-style pagination to the third
synthetic photo, image readiness and manual next/previous,
the five-second slideshow interval, automatic advance,
pause beyond the interval, resume and wrap, favorites
viewer, remote Back and disconnect. The first Appium health
request again occurred before the local server was ready;
the retry and complete scenario succeeded. No screenshots
were requested. The installed main app remained VISIBLE
(PID 2372023); no test server remained listening on 4723.
The new browse-focus candidate remains installed, with the
previous package retained for rollback. Preference retention
was not independently measured.

The existing multi-page unit tests remain separate from
the small demo fixture. This run did not repeat the video
playback, renderer retention, background lifecycle or
physical-device tests. No live login or release gate changed.

## TV visual design candidate (2026-12-04)

The new interface uses a dark, high-contrast palette with
mint accents and a small shared TV layout system. The
welcome page has a larger headline, a primary offline-demo
action and original decorative geometric artwork made from
React Native Views, not Image resources. The library uses
four equally sized category cards with short localized
descriptions. Album, photo, person and video tiles share
a fitted grid with four columns at TV widths (two on
narrow windows). The viewer uses a dark image stage, a
separate position/title/date area and a slideshow-state
badge. Settings expose selected state through accessibility
state as well as a visual border and check mark.

The previous navigation state, gallery page size (12),
image request code, image quality choices and slideshow
lifecycle are preserved. No new image file, image cache,
native dependency, persisted setting or network request
is added by the design. Geometry has changed, so decoded
image memory and performance cannot be assumed identical.
The live-login and private-video gates remain unchanged.

Validation:
- 193 TypeScript tests passed, including three new layout/
  color-contrast tests. These check arithmetic grid fit,
  four-column TV widths from 720 through 3840 logical
  units, compact layout and contrast targets for text and
  focus colors. They do not prove on-device legibility.
- Python UI scenario syntax, existing serial-target
  regression and actual read-only Vega simulator preflight
  passed. The new tv-design scenario checks the welcome
  title and login-disabled note, reuses all six focus
  restoration checks and optionally captures the start,
  library, gallery and viewer screenshots.
- Fresh SDK-generated main candidate in
  .vega-local/ImmichVegaTV-tv-design; SDK typecheck, release
  builds and strict VPT validation passed for all three
  architectures. Source files copied to the build match.
  The reviewed direct dependency versions, packaged
  manifest, native transport library, public CA and
  synthetic video are identical to the installed browse
  focus version. Stable package identity is preserved.

Candidate SHA-256 values:

- aarch64: 369be2ace24452b52399c0a23b400b7d076a3f8dd4c1f3ba4269e739242ca7ad
- armv7: 5326f1e5cbbf0f2b34a85132b3d7e21f7b579124d4c35e448e5bf37f527641bf
- x86_64: 9ca036845b117799ddd38f6c3c075d4ad5e97e8a42f12607a2f6600cb9b74b48

The installed browse-focus candidate remains the rollback
target (ARM64 SHA-256 cc5f7a5c8983cff22f598ad91f821b868717f867a168cf396a2add6ad39d6680).
No installation of the design candidate or new UI runtime
test has been performed. After explicit approval of the
replacement and possible preference loss, run the bound
tv-design and full scenarios. Keep screenshots restricted
to synthetic offline data; if Appium screenshot capture
hangs, separate visual capture from functional validation
and report the limitation. Visually inspect both languages
and safe-area/layout behavior on the TV emulator. Physical
hardware, actual screenshot appearance, renderer retention,
remote CI and release readiness are unverified.

### TV design: installed runtime and screenshot verification

With explicit user approval, the reviewed design package was
hash-checked, ABI-validated and installed on the ARM64 VVD.
The previous browse-focus package remains available for rollback.
The tv-design Appium scenario passed twice (62.58 and 82.91
seconds including setup), confirming the welcome title,
disabled-login notice, offline library, and all six previously
verified focus-return targets. Four PNG files were captured on
each run. Visual review found the library and gallery captures
still showing loading states and the file named viewer showing
the preceding gallery. Adding a two-second capture delay
produced byte-identical PNGs; the ineffective test change was
reverted. PNG validity and accessibility readiness are not
proof that the screenshot depicts the current frame.

The official VDA reference documents that gwsi-tool-screenshooter
is not supported on VVD:
https://developer.amazon.com/docs/vega/2.0/vda-tools
Instead, the actual Vega Virtual Device host window was
identified by its title and the running SDK QEMU PID. The
macOS screenshot tool captured only that window, with the
simulator app confirmed VISIBLE. Device-bound remote Enter
opened the synthetic album and then the first photo. All
three window captures were visually inspected and retained
unchanged in .vega-local/tv-design-window-screenshots. A
reviewed collection in .vega-local/tv-design-reviewed-screenshots
contains the original 1920x1080 Appium welcome image and
three host window PNGs cropped only to the nontransparent
1512x760 window bounds (library, gallery, viewer). The latter
include the actual virtual remote. SHA256SUMS.txt verified
all four files. The reviewed folder was opened locally in
Finder. No personal media or other desktop windows captured,
no public upload, no artificial image enhancement.

The English welcome, four category cards, loaded album,
three loaded synthetic photo tiles, and photo viewer with
quality/position/status labels and focus border were visible
without obvious clipping at the tested viewport. The tiny
96x54 synthetic image is not evidence of real photo resolution
or quality. German visual layout, other viewport sizes,
settings appearance and full 12-tile scroll behavior remain
to be checked; arithmetic and localization key tests are not
visual tests.

The full offline regression completed with exit zero
(65.57 seconds), confirming library navigation, pagination,
viewer readiness, previous/next, five-second automatic
slideshow advance, pause, resume, wrap, favorites and
disconnect. Initial Appium health polls failed before the
server became ready; subsequent checks succeeded. Final
main app VISIBLE (PID 2379518), test server gone, no scoped
fixture mapping on port 18786. The design remains installed.
Only emulator-5554 was targeted; preference retention was
not independently measured. No new memory, video playback,
real server, physical-device or remote CI verification.

## Extended synthetic offline demo (2026-12-04)

A separate welcome-screen action ("Extended demo" /
"Erweiterte Demo") opens a larger, finite, entirely
synthetic in-process fixture. The original three-photo
offline demo and its test contracts are unchanged.
The extended demo has 18 original geometric motifs
(mountains, coasts and architectural silhouettes), with
13 named, localized albums. Albums intentionally overlap
to exercise navigation without adding duplicate image
content. The first album contains all 18 photos; the
timeline and first album expose 12 results plus six on
the second server-style page. Favorites contain six
photos. People and the local video retain the existing
small synthetic fixtures (person galleries use the
original synthetic photo identities).

The deterministic Python standard-library generator
scripts/generate-extended-demo.py creates a checked-in
126777-byte TypeScript table containing 36 compressed PNG
variants, not private or server content. It does not
download images or need a runtime image encoder. Each
motif has separate thumbnail and preview bytes:
- landscape: 320x180 / 960x540;
- portrait: 180x320 / 540x960;
- square: 240x240 / 720x720.

There is no mutable image cache or new native dependency.
The fixed encoded synthetic table is bundled with the app;
its strings occupy memory when loaded. Individual response
bytes are decoded on demand, through the existing read-only
ImmichClient path. The original tiny demo remains the
preferred startup action. Image request and page bounds,
quality choices, connection policy, live-login gate and
private-video gate remain unchanged. Actual renderer memory
is unmeasured for the expanded fixture; it is not a
long-term stability or real-server test.

Validation: local generator --check matched the checked-in
source. All 197 TypeScript tests passed, including four new
extended-fixture tests covering localized identities,
overlapping albums, 12+6 photo pagination, favorites,
all 36 PNG headers/chunk CRCs/inflated pixel sizes and
distinct hashes, bounded encoded sizes, explicit economy
quality, rejected foreign origin/wrong key/unknown image/
unsupported size and pre-aborted input, and legacy demo/
people/video compatibility. Python UI scenario syntax,
serial admission regression and actual read-only emulator
preflight passed. The new extended-demo Appium scenario
is prepared to test second-page album and photo focus,
load-more and return navigation. Its directional routes
and actual large-grid rendering have not been tested.

The official SDK-generated candidate is built at
.vega-local/ImmichVegaTV-extended-demo. SDK typecheck,
release builds and strict VPT validation passed for
all three architectures. Source-copy comparison and VPT
unpack confirmed unchanged component identity, manifest,
native transport library, CA and bundled video, compared
with the installed design build.

Candidate package SHA-256:
- aarch64: 39459ceef5596668b85c894949604d0f88940a885b691a63b41f11e99a9e565e
- armv7: 9ecdb46f48ddfddb82b161d658307a0c581d76067b63e515eb67b99660bf3803
- x86_64: 11c1f28cc8c53aef5952a7a74cf4c958924e56738cf3316e2ed0bb8ee28b73e7

The installed design build remains VISIBLE; its verified
ARM64 rollback hash is
369be2ace24452b52399c0a23b400b7d076a3f8dd4c1f3ba4269e739242ca7ad.
No replacement, app restart, remote input or diagnostic
runtime test was performed. Separate approval is required
before replacing the installed main app (possible local
preference loss). Run the extended-demo and original full
offline scenarios only on the verified simulated TV, and
visually check loaded pages, portrait/square preview,
German layout, and any focus or renderer failures. Do not
treat the larger fixture as a resolution or memory guarantee.
Remote CI, physical hardware and real login remain unverified.

### Extended demo runtime and visual validation

With explicit approval, the reviewed extended-demo ARM64
package and previous design rollback package were hash
checked. VPT validation and the serial-bound installation
succeeded on the simulated Vega TV. The first Appium run
failed at the test's assumed one-step route to the previous
album page: Up from album 13 focuses the timeline, rather
than the page button. The preceding page switch, opening
album 13 and focus return had already passed. Corrected
the route to Up, Right x3, Down, without modifying or
rebuilding the app.

The second extended-demo Appium run completed with exit
zero (49.79 seconds including setup). It validated album
page 1 -> 2, opening album 13 and returning to it, album
page 2 -> 1, the all-photos album, loading 12 + 6 photos,
preferred focus on photo 13, image readiness at position
13, return focus and page 2 -> 1, image readiness at
position 1 and return to the first album. The transient
initial Appium health poll failed before startup completed;
the retry succeeded. Screenshots from Appium were disabled
due to the previously observed stale-frame behavior.

For visual evidence, a one-off opt-in capture hook used
the actual macOS VVD window ID independently matched to
the running SDK QEMU PID and window title. Five captures
were taken during the successful scenario; the temporary
host-capture hook was removed afterward, retaining the
corrected remote route. Additional device-bound remote
navigation and window captures confirmed the lower eight
album cards, lower eight photo cards of the first page,
all six cards on the second photo page, and square and
portrait previews. Together with the upper-row captures
this visually covers all 13 album cards and all 18 photos.
The landscape, square and portrait viewer layouts were
visually checked, with aspect-preserving dark margins.
No claim of all 18 viewer images individually opened.

The ten reviewed PNGs in
.vega-local/extended-demo-reviewed-screenshots
are actual host window captures, cropped only to the
nontransparent 1512x760 bounds including virtual remote;
originals remain local. SHA256SUMS.txt covers all ten.
No other desktop windows or personal media were captured.
The first full album/photo page needs vertical scrolling;
focus reached the last tile of each first page and the
last photo of the second page. Page heading and controls
scroll out of view, while the app header stays visible.
This is a usability improvement opportunity rather than
a failing navigation test. The screenshot language was
English; German visual verification remains open.

The extended build remains installed and VISIBLE, with
all 18 synthetic photos loaded and focus on the last
photo. No test server or scoped fixture mapping remains.
The original design rollback package is intact. No
further app installation, memory profiling, legacy full
offline regression, video playback, real-server login,
physical device or remote CI test in this step.

## Persistent album and photo navigation (2026-12-04)

The new BrowsePane uses ordinary React Native flex layout:
at TV viewport widths >= 900 and heights >= 480 logical
units, the library/category/album controls and the photo
heading, loaded count, slideshow and pagination controls
remain outside the scrolling tile area. The existing
page buttons and their accessibility IDs are retained.
At smaller viewports the entire content scrolls instead,
so a large toolbar cannot occupy the whole screen.
The scroll region is keyed by page start to reset an old
page's scroll position when switching pages. Focus intent,
page size (12), gallery request ownership, image quality,
connection gates and synthetic fixtures remain unchanged.
The fixed area reduces space for visible tile rows; it
does not eliminate the need to scroll or establish a
memory improvement.

All 198 TypeScript tests passed, including a new layout
threshold test. Python scenario syntax, serial admission
regression and actual read-only emulator preflight passed.
The new pinned-browse Appium scenario exercises the last
tile of each full first page and checks the accessibility
of the toolbar and page controls before returning and
repeating the existing pagination/return-focus assertions.
Its D-pad routes, actual viewport behavior and visible
toolbar position are not yet runtime-verified. Accessibility
checks alone do not prove that controls are on screen;
inspect actual host-window captures at the bottom of both
grids. Previously observed Appium screenshot staleness
still applies.

Official SDK-generated candidate:
.vega-local/ImmichVegaTV-pinned-browse
SDK typecheck, release build and strict VPT validation
passed for all three architectures. Source copies matched;
VPT unpack confirmed byte-identical manifest, native
transport, public CA and bundled video, plus unchanged
component identity compared with the extended-demo build.

Candidate package SHA-256:
- aarch64: c476a6e663de5ae573d9fdaeed413adc285ea32696599ba50f69cbcde3b4e8fa
- armv7: fcc7e17342f2beeee274bd989bd96ba4577909d539d77232bb102764ebadd92c
- x86_64: 2db45270e06a3e5b6a7d77c81325e8142d5f11f47f69aac1bb0646caacc51e16

Existing extended-demo rollback ARM64 SHA-256:
39459ceef5596668b85c894949604d0f88940a885b691a63b41f11e99a9e565e.
The installed app remained VISIBLE with unchanged process
2384429. No replacement or remote input performed.
Separate approval for replacement and possible loss of local
settings is needed. After approval, validate the fixed
toolbar and scrolling/focus behavior, the original offline
regression and German layout on the verified TV simulator.
No production login, trust change, native library change,
new memory measurement or hardware verification.

### Persistent browse navigation: runtime and German visual verification

With explicit user approval, the candidate and previous
ARM64 rollback package hashes were checked, VPT validation
passed, and the new build was installed using the serial-
bound official CLI. The first Appium scenario failed because
its focus helper required the offscreen last album card to
be visible before scrolling. The remote sequence was changed
to inject directional keys first, then assert the focus
target. The second run selected Deutsch in the app settings,
captured the German welcome and settings views, reached the
last album tile and captured the fixed toolbar. It failed
when a single Up from the first row did not yet transfer
focus to the category row after scrolling. A subsequent
manual Up did reach the category row. The test allows one
additional Up to account for that scroll transition. The
photo load-more route similarly allows an additional Up.
No application source or binary was changed after installation.

Manual, device-bound remote input verified both album pages,
opening album 13 and focus return, the first photo page
scrolled to the bottom, loading the remaining six photos,
opening photo 13, focus return and switching back to page 1.
The actual fixed toolbars stayed visible while the grids
scrolled. All ten German screenshots were visually inspected;
the welcome, settings, category labels, pagination labels,
slideshow controls and viewer fit the tested viewport.
Synthetic filenames remain English by design. The reviewed
captures at .vega-local/pinned-browse-de-reviewed are from the
verified Vega host window, cropped to 1512x760 including the
virtual remote; their SHA256SUMS.txt passed. The English
album-bottom capture also confirms the fixed toolbar.
Temporary host-capture code was removed. The local language
preference was deliberately set to German for this test.

The corrected automated pinned-browse scenario completed
with exit zero in 65.38 seconds (including test setup).
The last tile of each first page, toolbar visibility in
the accessibility tree, forward/back pagination, image
readiness and return-focus assertions passed. The initial
Appium health request failed before startup; retry succeeded.
No new app installation was required for the reruns.
The new app remains installed and VISIBLE. No test server
or scoped memory fixture mapping remains. The previous
extended-demo build is retained for rollback. This step
does not repeat the separate full slideshow/video regression,
measure renderer retention, verify all German screens or
test physical hardware. Live connection gates are unchanged.

## Fullscreen photo and slideshow presentation (2026-12-04)

The new localized Full screen / Vollbild action in the
viewer enters a presentation-only mode after image readiness
and while foregrounded. It hides the app header, quality
caption, photo metadata and ordinary controls, expanding
the existing aspect-preserving image stage to the window.
A small position and OK/Back hint remains visible. The
full-stage accessible remote target requests preferred
focus. OK or hardware Back reveals the normal controls;
a subsequent Back returns to the gallery. The existing
slideshow timer, position, interval and quality selection
are unchanged. Enter/reveal does not intentionally remount
the PhotoViewer or request a new source. Load failure,
backgrounding, disconnect and new viewer entry clear the
mode; foreground/lifecycle playback rules remain unchanged.
There is no persisted fullscreen preference, auto-hide
timer, new input API, native dependency, trust change or
live-connection gate change. The larger render geometry may
affect retained memory; this has not been measured.

All 200 TypeScript tests passed, including two new pure
presentation-state tests. These establish state transition
logic, not native focus or image ownership behavior at
runtime. Python scenario syntax, serial admission test
and actual read-only simulator preflight passed. The new
fullscreen Appium scenario uses the expanded synthetic
timeline and exercises entry, OK and Back reveal, continuing
slideshow advance and return to the gallery. Its focus routes,
timing, image layout and accessibility are not yet verified
on-device. Test ordinary offline UI and slideshow background
behavior too; visually verify the expanded image and hint
with actual host-window captures, given stale Appium frames.

Official SDK-generated candidate:
.vega-local/ImmichVegaTV-fullscreen
SDK typecheck, release build and strict VPT validation
passed for all three architectures. Source copies matched;
VPT unpack confirmed identical component identity, manifest,
native transport library, CA and video versus the installed
pinned-browse build.

Candidate package SHA-256:
- aarch64: c67c54389c3d243ddf0a7430e2edb9b50c7d3aefa5b1e73708ee8377afcdd4f1
- armv7: 80d5327569dccbf305996084aac985512abd7e235eb5a349622fc91bfb8948c5
- x86_64: f8fdf56d8cc69ae9932dee25f252571bfd631980b49c761e0063e05502d09449

Existing pinned-browse rollback ARM64 SHA-256:
c476a6e663de5ae573d9fdaeed413adc285ea32696599ba50f69cbcde3b4e8fa.
The installed app remained VISIBLE, PID 2396804. No
replacement or remote input performed. Separate approval
is required before installing the candidate with possible
preference loss. Real-server access, renderer memory
retention and physical-device verification remain open.

### Fullscreen photo and slideshow: runtime and visual result

With explicit approval, both the fullscreen candidate and
the previous pinned-browse rollback ARM64 hashes matched;
the official VPT ABI check, serial-bound install and launch
succeeded on the simulated Vega TV. The fullscreen Appium
scenario completed on its first attempt with exit zero
(63.02 seconds including setup/install). It used the
expanded offline timeline with 12 loaded synthetic photos.
It confirmed initial image readiness, fullscreen entry,
preferred focus on the reveal target, OK revealing the
same image and restoring next-photo focus, Back revealing
controls, starting the slideshow, automatic advancement
to photo 2 while fullscreen, continued playback after
revealing controls, pausing and returning to the gallery.
Both emulators were attached, but only the Vega TV serial
was targeted.

Manual device-bound remote navigation and host-window
captures verified the ordinary and fullscreen views of
the same portrait and landscape, restoration of the
ordinary controls and the square fullscreen layout.
The landscape filled the TV display area; portrait and
square used aspect-preserving dark margins. The hint and
position remained visible. A manual slideshow capture
sequence did not produce the intended states; its three
incorrectly labeled gallery/library captures were excluded
from the reviewed collection and preserved separately.
A second execution of the successful automated scenario
with a temporary host-window capture hook passed (42.00
seconds including setup), capturing fullscreen photo 2,
the still-running slideshow with controls revealed and
the paused slideshow. The temporary hook was reverted;
no app source or binary was changed. The transient first
Appium health request failed before server startup on
both runs; subsequent checks passed.

Ten actual visually inspected screenshots are available
in .vega-local/fullscreen-reviewed-screenshots. They were
captured only from the verified running SDK QEMU window
and cropped to the nontransparent 1512x760 window bounds
including the virtual remote. SHA256SUMS.txt covers all ten;
the original raw captures remain local. The reviewed
captures show English labels; the previously observed
German preference was not retained or was reset during
the test setup, so its retention is not established.
No personal images or other desktop windows were captured.

The fullscreen candidate remains installed and VISIBLE;
the previous rollback package is intact. No Appium server
or scoped memory fixture mapping remains. This step did
not repeat the general full regression or background
lifecycle scenario, measure renderer memory or source
acquisitions, visually validate German fullscreen labels
or exercise actual Fire TV hardware. Real-server access
and the existing release gates remain unchanged.

## Slideshow playback options (2026-12-04)

Settings now offer four independent local preferences:
shuffle (default off), repeat (default on), start in full
screen (default off), and show fullscreen hint (default on).
Existing preference JSON migrates through the same key with
strict boolean defaults. Reset restores the previous behavior.
The preference-store allowlist and bilingual draft privacy
notice cover these four additional non-sensitive booleans.
No credentials, album identifiers, images or slideshow order
are persisted.

Shuffle creates a Fisher-Yates permutation of loaded photo
indexes anchored at the selected starting photo; automatic
playback visits each loaded index once per cycle. Repeat
reuses that permutation, not a new random order each cycle.
Sequential playback with repeat disabled stops at the last
loaded photo. At the end, controls are revealed and playback
is marked finished; explicit replay begins from the start
of the sequence (fresh shuffled permutation when applicable).
Manual previous/next remains chronological and wraps as
before, even when automatic repeat is disabled. A deliberate
manual seek during shuffled playback creates a new cycle;
pause/resume preserves an existing order unless manually
seeking. No extra image acquisition, prefetch, cache or
network pagination is introduced by this policy. The shuffle
plan is transient numeric state cleared on leaving the
viewer or disconnecting.

Direct fullscreen start applies to Start slideshow in a
gallery, after the first image is ready and only while
foregrounded. Backgrounding, failure, leaving or pausing
before readiness cancels the pending fullscreen request.
When the hint is disabled, the full-stage focusable target
and accessible label remain; OK or Back still reveals
controls. Natural completion also reveals controls. Existing
foreground gating, quality selection and timer interval
are unchanged. There is no automatic idle screen takeover,
screen saver integration or guarantee of indefinite playback.

Validation: 204 TypeScript tests passed, including three
new playback-policy tests (permutation uniqueness across
counts/anchors/random samples, repeat and sequential end
behavior, invalid/empty/single orders), strict preference
migration and allowlist persistence/reset tests. Python
scenario syntax, serial admission regression and read-only
preflight passed. The new slideshow-options scenario
prepares a six-favorite shuffled one-pass cycle, replay,
direct fullscreen start and hidden-hint OK reveal.
It assumes a fresh demo preference state and 5-second
interval. The D-pad routes, timing, actual settings storage,
visual layout, and runtime behavior are not yet verified.

Official SDK-generated candidate:
.vega-local/ImmichVegaTV-slideshow-options
SDK typecheck, release build and strict VPT validation
passed for all three architectures. Source-copy comparison
and VPT unpack confirmed unchanged component identity,
manifest, native transport library, CA and bundled video.

Candidate SHA-256:
- aarch64: 43e228738ce8c954b81c86c08db8ad9f8e32c8d3345efaa34024475c8de39270
- armv7: 855b1a0496b1925d700751137bc170cbe15c1d92c91ee85e8393903f5ac3048d
- x86_64: 85c0cd83276a86ed0eab5732cbdee937b203fda7bc42dc4a94de4982f90f90f4

Existing fullscreen rollback ARM64 SHA-256:
c67c54389c3d243ddf0a7430e2edb9b50c7d3aefa5b1e73708ee8377afcdd4f1.
The installed app remained VISIBLE, PID 2406645. No
replacement, restart, remote input or setting change was
performed. Separate user approval is required for
installation with possible local preference loss and
runtime tests that deliberately change demo settings.
Verify preference reset/default slideshow, background
pause and German layout before accepting the new candidate.
No memory measurement, live-server, physical-device or
remote CI verification. Release gates remain unchanged.

### Slideshow options: incomplete simulator runtime validation

With explicit approval, the candidate and previous fullscreen
rollback package hashes were checked. Official VPT validation,
serial-bound installation and launch succeeded on emulator-5554.
The first Appium scenario (76.04 seconds, exit 1) configured
shuffle on, repeat off and automatic fullscreen on, opened
the extended library, and reached the first ready fullscreen
image in the six-favorite gallery. The test subsequently timed
out while waiting for the next observed fullscreen position.

A second diagnostic scenario (24.89 seconds, exit 1) accepted
the previously selected settings after a fresh component
start and verified all four expected preference states. The
macOS window capture failed with "could not create image
from window", so this run was stopped before playback.
A third run without host capture (78.94 seconds, exit 1)
confirmed those settings again, opened the extended library
and observed positions 1 and 2, then no fullscreen, paused
or playing marker. Independent running-app and LCM checks
during the failed scenario did not list the main component;
the launcher was visible. The observed sequence was only
[1, 2], not a full cycle. The cause of the component's
disappearance is unresolved; neither a crash nor a memory
kill is established. The filtered retrospective package
log returned no useful entries. No further identical
playback attempts were made.

The setting states survived the test runner's fresh
component starts; full persistence/reset, replay, complete
shuffle, natural completion, repeat-on playback, and
hidden-hint runtime behavior remain unverified. No new
PNG capture succeeded. Temporary observation and screenshot
hooks were restored to the committed test file. No app
source change or new build was made.

The hash-verified prior fullscreen build was reinstalled
using the official CLI on the same simulated TV. Installation
and launch returned success, and the main component was
listed as READY, not VISIBLE, on independent inspection
including one further launch. Foreground restoration is
not established. No Appium listener on port 4723 or scoped
fixture mapping on port 18786 remains. Preference loss
or retention across rollback was not verified. Do not
promote the slideshow-options build. Diagnose component
visibility and collect a bounded live package/lifecycle
log before further playback tests; avoid assuming the
new feature is the cause or that the previous package has
failed. Only the Vega emulator was targeted. No production
login, server, trust, memory guard, or Android app changes.

### Lifecycle investigation after the failed slideshow-options test

Read-only inspection on 2026-12-04 confirmed the same
Vega simulator (SDK 2.0.15159, OS 2.0 TV Ship/102687140,
ARM64, emulator-5554) was still running. Its uptime was
over 27 hours; the launcher was VISIBLE and the Immich
component was no longer present. Approximately 3079 MiB
was available after the failures, not a measurement at
failure time. No memory-pressure cause can be excluded
solely from that post-failure reading.

The native LCM crash history is more decisive than the
empty retrospective package log. It retained six entries
for com.manantra.immichvegatv, all AppNotResponding with
Lifecycle Callback and transition Creating surfaces.
UTC times and PIDs:
- 17:45:29.462, 2422395 (new package launch)
- 17:46:00.650, 2422826 (first Appium attempt)
- 17:47:54.116, 2424068 (second attempt)
- 17:48:45.672, 2424628 (third attempt)
- 17:50:22.144, 2427411 (prior fullscreen rollback)
- 17:50:46.967, 2427798 (rollback relaunch)

The latter two PIDs match the READY observations after
rollback. This establishes that LCM killed both package
versions for unacknowledged lifecycle transitions. It
does not establish which thread/service failed to respond,
nor that the new slideshow logic is the initiating cause.
The recorded foreground display backstack contains only
the launcher. The full local crash-history and display
diagnostics are preserved in
.vega-local/slideshow-options-lifecycle-investigation.
No raw diagnostic information was uploaded.

Amazon's official troubleshooting guide specifically
prescribes stopping and restarting the VVD, then launching
the app again when an app freezes after a device service
crash:
https://developer.amazon.com/docs/vega/2.0/kvd-issues
The CLI stop/start commands are documented at
https://developer.amazon.com/docs/vega/2.0/cli-tools
and the AppNotResponding reason at
https://developer.amazon.com/docs/vega/2.0/acr-summary-report.
This is the next reasonable controlled recovery test, not
proof that a device service crashed in this case.
Request approval for restarting the Vega simulator only.
Do not reset, wipe or resize it, or stop the Android
emulator. Verify serial/profile/architecture after startup,
then launch the already installed rollback without
reinstallation and establish VISIBLE state and a bounded
offline smoke test. Only after baseline recovery consider
a separately authorized candidate retest, with bounded
live package/lifecycle logs and screenshots where possible.
No simulator restart, app launch, installation, settings
change or native modification performed during this
read-only investigation.

### Approved Vega Virtual Device restart and baseline recovery

On 2026-12-04 the user explicitly approved an ordinary
Vega simulator restart without reset, followed by testing
the already installed previous fullscreen version. The
official CLI stopped the old VVD (QEMU PID 11838) and
started it with GUI and a 120-second startup bound.
The new QEMU PID was 70613. SDK 2.0.15159 and the Vega
ARM64 TV OS 2.0 identity remained unchanged; guest uptime
was under one minute and emulator-5554 passed the serial
admission check. Android emulator-5556 remained attached
with the same transport ID 7 during stop and after start.
No app reinstallation, wipe, resize or setting modification.

The installed fullscreen rollback component launched
successfully (PID 3221, VISIBLE), remained VISIBLE with
the same PID after a further 12 seconds, and had no
entries in the new boot's LCM crash history. The previous
crash history was preserved before restart. The existing
fullscreen Appium scenario subsequently completed with
exit zero (69.43 seconds including initial launch and
test setup). It opened the expanded offline library,
verified image readiness, fullscreen entry, OK and Back
control reveal, slideshow advance, continued playback,
pause and gallery return. The initial local Appium health
poll preceded server readiness and was retried successfully.
The test runner cold-started the existing component without
clearing preferences. The final component was VISIBLE
(PID 3836); LCM crash history remained empty after the
test and final inspection. No local Appium listener or
scoped memory fixture mapping remained.

The host window capture again succeeded, using the
window identified from the new official VVD QEMU PID
and title. The 2320x1136 actual window image was visually
inspected: synthetic timeline tiles and restored focus
were visible, with virtual remote. ImageMagick reported
a PNG color-profile warning during the copy; raw capture
retained and the resulting image decoded and displayed.
Local logs, before/after crash history and screenshot:
.vega-local/vvd-recovery-20261204/.
This establishes recovery of the previous baseline in
the fresh emulator, not the underlying cause of the
earlier lifecycle timeouts or the new slideshow-options
candidate's stability. No candidate retest, new memory
profile or real-device test performed. Obtain separate
approval for candidate installation and test preference
changes, collect bounded live package/lifecycle logs,
and stop on any renewed ANR. Production login unchanged.

### Controlled slideshow-options retest after simulator recovery

With explicit approval, the unchanged slideshow-options
candidate (5b97eac) was hash-checked and installed on the
verified Vega TV simulator. The fullscreen rollback package
hash also matched. The candidate remained VISIBLE after
12 seconds with no LCM crash entries. Bounded live package
logging was collected during each test; no package logs
or images were uploaded externally.

An initial attempt failed at settings discovery because
the test selected the alternate option before either
option had appeared. The application remained VISIBLE
and its LCM crash history was empty. A real window capture
confirmed the settings screen and default values. The test
now waits for either valid option state before navigating.

Three subsequent scenarios passed:
- slideshow-options (71.32 seconds including setup):
  shuffle on, repeat off, automatic fullscreen on and hint
  on. Six ready images observed in order 1,3,5,4,2,6;
  natural completion revealed controls. Replay, pause and
  return to gallery passed. PID 8984 stayed VISIBLE at
  every checked playback transition.
- slideshow-options-repeat (46.54 seconds): all four
  settings persisted across a fresh component start.
  Repeat on and hint off, with shuffle and auto-fullscreen
  still on. Direct fullscreen, absent hint, OK reveal,
  positions 1-2-1, pause and return passed (PID 10240).
- slideshow-options-default (47.96 seconds): restored
  shuffle off, repeat on, automatic fullscreen off, hint
  on; normal viewer sequential positions 1-2-3, pause
  and return passed (PID 11357).

Every successful run and final inspection showed an
empty LCM crash history. Final component VISIBLE, Android
emulator transport unchanged, no remaining Appium listener
or scoped memory fixture mapping. 204/204 TypeScript tests
passed. Retained the improved three UI scenarios with
lifecycle checks; the temporary host-capture hook was
replaced by the existing optional screenshot helper.
The exact exercised temporary script and local diagnostic
logs remain in .vega-local/slideshow-options-controlled.
Ten actual reviewed 2320x1136 window captures, including
the repeat-wrap return to the same image, are in its
reviewed subdirectory with SHA256SUMS.txt. The underlying
previous lifecycle timeout cause is still not established;
no long-running memory, physical-device, production login
or German fullscreen-option runtime verification was
performed. The reviewed UI is English. No application
source or package changes were needed for the retest.

## Guided server setup (2026-12-04)

The new Server setup / Server einrichten action opens a
two-step TV walkthrough, separate from the existing demos.
Step 1 explains HTTPS and locally validates a selected
fixed reserved-domain example. A valid example displays
the expected normalized API address; HTTP and a query
parameter example show different error feedback and
disable Continue. The result explicitly describes syntax
only, not reachability, certificates, permissions or version.
Step 2 explains a dedicated minimally privileged read-only
API key and offers the offline demo instead of a connection.
Both steps have localized labels and Back navigation.

LIVE_CONNECTIONS_ENABLED remains false. While the gate
is closed, the walkthrough has no editable server or key
field and no Connect action. The existing actual login
fields are prepared behind the same gate, including local
format checks before a future connection. The native
transport remains an independent security boundary.
The helper requires explicit HTTPS, rejects ambiguous
authority, credentials, query, fragment, encoded and
relative path syntax, and checks canonical origin/path
length and syntax against the existing native Session.cpp
policy. Local key admission requires nonempty printable
ASCII after trimming and a maximum of 512 characters.
The checks make no requests and do not verify a real
key or server. No new persistence, external service,
credential storage, trust policy or native change.
The bilingual draft privacy notice was updated.

All 209 TypeScript tests passed (five new setup policy
tests), including normalized example/valid origin syntax,
ambiguous and disallowed address forms, key constraints,
and fail-closed gate/foreground/busy checks. Python UI
scenario syntax, serial admission regression and read-only
simulator preflight passed. The new server-setup Appium
scenario checks example feedback, disabled progression,
absence of real input/connect controls, step navigation
and offline fallback. It has not been run on this build;
D-pad routes, native URL parsing and the German layout
remain to be confirmed in the simulator. The additional
welcome action may require updated focus routes in
existing offline scenarios.

Official SDK-generated candidate:
.vega-local/ImmichVegaTV-server-setup
SDK typecheck, release build and strict VPT validation
passed for all three architectures. Source copies matched;
VPT unpack confirmed byte-identical manifest, native
transport, CA and bundled video, plus unchanged component
identity compared with the installed slideshow-options
candidate.

Candidate SHA-256:
- aarch64: ed8985b873d08c4adbed64d389a5bb51edeb5adf13ac5c10c2bb5b5d12f0ecab
- armv7: c3d77a6efd7c749103c60f1f34f747c80339c9f51c1d72ce428a1a3b69b69f9d
- x86_64: 8d830f185854ff92e79144445bd4fdc8513d616ff1d7b133f2c73bb1e34e0c38

Existing installed slideshow-options rollback ARM64:
43e228738ce8c954b81c86c08db8ad9f8e32c8d3345efaa34024475c8de39270.

The final read-only simulator inspection found the
same QEMU PID 70613, uptime 27 minutes, the installed
component still present in the package list, but neither
the main app nor launcher in the running component list.
LCM crash history remained empty; display 0 reported
currDisplayPowerState=SLEEP, previous ACTIVE, an empty
primary backstack and a resetTimeout of 900000 ms.
LCM status reported BOOTING and systemctl bus errors;
the exact reason for that status is not established.
Do not infer a new crash or blame the uninstalled build.
Before installing, restore the active display via
documented remote/device controls and verify the current
baseline is VISIBLE; stop if lifecycle recovery fails.
Separate approval is needed for app replacement and
possible loss of local preferences. No remote input,
restart, installation, network request to Immich or
actual credential entry in this step. Android emulator
remained attached unchanged. Production login, trust
verification, long-run memory and physical hardware
remain open.

### Guided server setup: bilingual runtime verification

With explicit approval on 2026-12-04 the existing Vega
simulator was woken with one serial-bound KEY_HOME event
using Amazon's documented inputd-cli interface. Display
state changed SLEEP to ACTIVE, launcher became VISIBLE,
and LCM crash history remained empty. No simulator
restart or reset was needed. The installed slideshow
baseline was launched and remained VISIBLE with PID
19213 across a further 12 seconds. Candidate and rollback
ARM64 hashes matched, VPT validation passed and the
server-setup candidate was installed and launched with
the official CLI. PID 19651 was VISIBLE after 12 seconds;
no new LCM crash entries.

The first two English attempts reached the correct HTTP
error, but failed the test's disabled-button assertions.
The driver logged UiObject:enabled=false, while the
client-facing is_enabled and attribute calls did not
produce the expected false value. Both attempts left
the app VISIBLE with empty crash history. The corrected
scenario uses the officially documented UiSelector
enabled=false filter and asserts that enabled=true
matches no Continue button:
https://developer.amazon.com/docs/vega/2.0/appium-locator-strategies
No app source or binary changes or reinstallation
were needed. Both corrected bilingual scenarios completed
with exit zero (English 47.74s; German 44.59s including
test setup). Each deliberately selected its language in
Settings through the remote, checked the HTTPS example
and canonical API address, rejected HTTP and query
examples, checked disabled Continue and absent API-root
on invalid inputs, advanced to read-only-key guidance,
verified absence of live inputs and Connect, navigated
back through both steps, reopened setup, entered the
offline library and returned to welcome within the
same visible component process. Neither test entered
real addresses or credentials or enabled live login.
The screenshot language was confirmed visually rather
than by a localized-text assertion in Appium.

Fourteen actual host window captures (seven per language)
in .vega-local/server-setup-runtime/reviewed were visually
inspected, covering language selection, welcome, all
three example outcomes, key guidance and offline library.
They are 2320x1136 including the verified virtual remote.
The step-two focus scrolls its heading out of view, while
the step marker, guidance and actions are visible.
ImageMagick reported the known PNG profile warning;
originals retained, reviewed PNGs decoded correctly and
their SHA256SUMS.txt passed. Temporary host-window capture
was replaced with the existing optional Appium screenshot
helper in the retained two UI scenarios; use verified host
captures when Appium returns stale frames. Exact exercised
script, raw images and failed test logs are retained locally.
Final LCM state VISIBLE (PID 22408), crash history empty,
no Appium listener or scoped fixture mapping remains.
Android simulator transport ID 7 remained unchanged.
The new app stays installed with German selected.
209 TypeScript tests passed. No general full regression,
real-server connectivity or TLS verification, memory
stress, physical device or remote CI test in this step.
The live-login gate remains closed.

## Diagnostic rollback admission (2026-12-05)

The historical commands in native/transport/README.md for
tests/run_managed_memory_controls.py and
tests/run_scoped_bridge_probe.py are archival observations,
not ready-to-run instructions. Their old fixed main-package
paths no longer match the current installed server-setup
build. Both runners now require the explicit
--allow-main-reinstall, --restore-package and
--restore-sha256 arguments, including memory modes that
previously did not require separate reinstall approval.
There is no default restore path. The Python entry points
also fail before device preflight without these inputs.

Before any future authorized run, independently confirm
the actual installed baseline and obtain approval for the
specific diagnostic installation, main-app restoration and
possible loss of local preferences. A user-supplied digest
does not by itself establish that the package is the current
installed build. The new helper verifies a regular ARM64
package, exact lowercase SHA-256, strict VPT validation,
main component identity, main transport presence, absence
of known diagnostic/key assets and the pinned public CA.
It records the approved digest and rechecks it immediately
before restoration. Both runners require the restored main
component to become VISIBLE and the diagnostic component
to be absent from the installed app set before claiming
successful cleanup. Scoped bridge shell, launch, key input,
log and Appium target selection are explicitly bound to
emulator-5554, like the memory runner. No live server is
involved in these checks.

The previously installed bilingual server-setup ARM64
package was checked read-only using the new helper:
.vega-local/ImmichVegaTV-server-setup/build/aarch64-release/immichvegatv_aarch64.vpkg
SHA-256:
ed8985b873d08c4adbed64d389a5bb51edeb5adf13ac5c10c2bb5b5d12f0ecab
VPT identity, ABI, certificate pin and digest passed.
This is a historical verified local package, not an
automatic selection for any future run.

Three new offline tests cover digest mismatch, missing
approval or explicit rollback inputs, nonregular package,
wrong identity and forbidden diagnostic/credential assets.
All passed; registered in core CI. The 25 existing
memory/scoped/render fixture tests passed (6 + 10 + 2 + 7);
229 TypeScript tests passed. No emulator installation or
diagnostic runtime was performed. Host pressure remained
level 2 and four existing containers remained running.
Other historical runners (including run_native_lifecycle_probe.py
and run_managed_recovery_probe.py) still require separate
review of their rollback targets, approval and target
binding before execution; this change does not certify
them. The live connection gate remains closed.

### Shared diagnostic admission and rollback

Follow-up to the diagnostic rollback admission above
(2026-12-05): all five Python runners that install a
probe and reinstall the main app now require the explicit
approval flag, restore package and SHA-256. In addition
to the memory and scoped bridge runners this includes
run_native_lifecycle_probe.py, run_cares_vega_probe.py
and run_managed_recovery_probe.py. The old invocation
examples in native/transport/README.md remain historical;
do not execute them without reviewing the current scripts
and receiving specific installation/restoration approval.

The common target preflight in run_native_lifecycle_probe.py
validates the serial, the simulated ARM64 Vega TV identity,
expected application set and absence of existing requested
port mappings. Only the known parallel Android TV emulator
is accepted as an additional attached device. All five
Python runners use explicit serial-bound VDA shell and
app-install commands. The old lifecycle probe also now
checks the diagnostic package ABI and component identity
before installation; the existing more detailed probe-specific
certificate/module checks remain in place. The common
restore_main helper rechecks the approved package digest,
restores only to emulator-5554, requires the main app to
be visible and verifies the installed main/probe set.
Owned reverse mappings are checked for absence after
cleanup. No default main rollback package remains in these
five runners.

The extended rollback test suite passed six tests,
including three added tests covering remaining-runner
admission, shared target/mapping rejection, and mocked
restoration and cleanup. Together with the related fixture,
memory, lifecycle, renderer comparison and export tests,
60 Python tests passed. 229 TypeScript tests passed.
All five CLI help outputs expose the three restore options.
The actual shared preflight passed read-only on the
existing simulated Vega TV with the known Android TV
emulator attached, checking all six relevant ports
18783/18784/18785/18786/18788/18790. The complete device
diagnostics and actual restore actions were NOT executed.
A correct hash and preflight cannot prove that a chosen
rollback package is currently installed; that remains
a separate operator verification and approval requirement.

Historical shell CI utilities smoke-vvd.sh and
collect-vvd-crash.sh are not covered by this refactor;
they must not be used as local multi-device diagnostic
runners without separate target review. The live gate,
main application source, trust assets and installed app
remain unchanged. Host memory pressure was still level 2;
all four existing Docker containers were running and the
isolated test project had zero containers. No package
rebuild, emulator input, installation, service startup
or remote CI execution was performed.

## Server setup heading and read-permission guidance (2026-12-05)

The previously reviewed bilingual device screenshots showed
the second setup step scrolling its heading out of view
when the demo action received focus. Reuse the existing
BrowsePane flex layout for the setup title and step indicator
at logical window sizes >=900x480, with fully scrolling
fallback below that threshold. Remount the scroll region
on step transitions so the previous step's scroll offset
does not carry over. The offline notice and form contents
remain scrollable; no platform-specific sticky header,
new focusable control or change to network/image behavior.

The second step now explicitly displays album.read,
asset.read, asset.view and person.read as noninteractive
permission labels, derived from the previously audited
public OpenAPI specifications for the current photo
operations. English and German wording emphasizes no
write, delete or administrator access. Actual account
permission enforcement still requires real-server testing.
No real API key entry, permission grant, request or live
login is enabled.

231/231 TypeScript tests passed (two added for layout
thresholds and exact reviewed permission names), six API
contract-checker tests passed. Actual Vega SDK 2.0.15159
TypeScript check of 29 byte-verified source files plus the
native wrapper passed in a fresh local verification directory
using the existing reviewed dependencies and a 384 MiB
V8 heap limit/45-second deadline/critical pressure guard:
.vega-local/setup-pinned-sdk-typecheck/
The two bilingual Appium scenarios now check the setup
toolbar, title and four permission labels in step two,
including the title after the demo action receives focus.
Python syntax passed; these additional UI assertions have
NOT run on the device. Actual viewport clipping, focus
scrolling, narrow-window behavior and fresh screenshots
are pending an approved new build/install. A selector
visibility assertion alone does not establish screenshot
correctness.

Mac memory pressure remained level 2. Existing four
Docker containers remained running and the isolated
Immich test project still had zero containers. No new
release package, emulator input/install, live connection,
native/trust change or remote CI run was performed.
The installed bilingual setup app remains unchanged.

## Preference reset confirmation (2026-12-05)

The Settings reset action previously reset all preferences
immediately. It now opens a separate bilingual confirmation
view, with Cancel as the preferred TV focus. The ordinary
settings control order is unchanged. Back (including the
header Back button) and Cancel dismiss the confirmation
without writing; opening settings again, disconnecting or
leaving the foreground also clears pending confirmation.
Only the explicit confirm action while preferences are
ready and the component is active can invoke the existing
serialized preference reset. The pending flag is consumed
synchronously before writing to reject repeated callbacks.
Returning from the confirmation remounts the normal
settings view. It requests the existing initial language
focus, not a restored previous scroll position.

The confirmation describes the affected preferences
(language, slideshow options and photo quality), not
server data. Defaults and storage key/allowlist are
unchanged. No additional persistence, network request,
image source or native policy change.

232/232 TypeScript tests passed, including all combinations
of the new reset admission predicate. Actual Vega SDK
2.0.15159 typecheck passed on a byte-verified copy of all
29 source files plus the native wrapper in
.vega-local/reset-confirm-sdk-typecheck/ with the existing
bounded compiler guard (384 MiB V8 old-space, 45-second
deadline, stop on critical memory pressure). Existing
serial target regression and Python/shell syntax checks
passed. New preferences-reset UI scenario covers Cancel,
hardware Back, explicit confirmation and resulting
slideshow defaults; the scenario requires
IMMICH_RESET_APPROVED=1 before the runner does device
work, and admission without approval was refused.
The actual UI scenario has not been run and may need
focus-route adjustment on a real device. Preference
changes during that scenario require separate approval.
No package built, installed, or launched in this step.
Mac pressure remains at level 2; the four existing
containers remain running, and the isolated Immich test
project has no containers. The actual live-login gate
remains false; no remote CI or push.
