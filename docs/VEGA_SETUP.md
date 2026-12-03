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
