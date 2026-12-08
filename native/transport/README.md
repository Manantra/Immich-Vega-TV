# Native transport diagnostic (not a production dependency)

SDK 2.0.15159, Apple Silicon VVD, December 3, 2026.

The pinned libcurl 8.23.0 and OpenSSL 3.5.10 builds are experimental. The SDK-generated basic-turbo-module template, with the CMake additions in this directory, produced libraries for aarch64, armv7 and x86_64. The consumer's actual VPKGs passed the official ABI validation on all three targets, with a dlopen warning that still needs review. No TLS trust source or HTTP implementation has been integrated.

## Reproduce the version check

1. Follow [Amazon's TurboModule guide](https://developer.amazon.com/docs/vega/2.0/create-turbo-module) to generate ImmichTransportProbe (basic-turbo-module) under .vega-local/NativeTransportProbe and install the generated project's dependencies.
2. Run `python3 scripts/stage-transport-sources.py .vega-local/transport-upstream` from the repository root. This verifies the pinned upstream archives.
3. In the generated module's CMakeLists.txt, enable the C language in the project declaration (LANGUAGES CXX C), and append:

       include("${CMAKE_CURRENT_SOURCE_DIR}/../../native/transport/Curl.cmake")

4. In the generated kepler/turbo-modules/ImmichTransportProbe.cpp add `#include <curl/curl.h>` and replace only the body of the generated getString method with `return curl_version();`. Leave getMajorVersion() returning 1, and retain the generated registration and interface.
5. In the native module project, run `vega build -b Release --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)"`, then `npm pack`. Confirm the tarball contains all three native libraries and the generated module manifest. The same source path must remain configured for packaging.
6. Install the tarball in a separate RN 0.83 Hello World consumer project with package ID com.manantra.immichvegatv.netprobe. Use tests/NativeTransportStages.tsx as its App entry (expose both named App and default exports, preserving generated registration). The generated consumer used the package name @amazon-devices/immichtransportprobe; this is a development-only namespace.
7. Run the generated consumer's TypeScript compiler (`npx tsc --noEmit --skipLibCheck`) and `npm run build:release`. Install the matching VPKG using `vega run-app`, on a development VVD only. Select the sole focused button three times. The expected stages are MODULE LOADED, BRIDGE PASS and LIBRARIES PASS. Inspect package-filtered logs using `vega exec vda shell 'loggingctl log -v com.manantra.immichvegatv.netprobe'`. Require begin/returned pairs in order (ready, loaded, bridge), no failed stage, and running-app membership.

## Observed results

The earlier consumer invoked getString during initial rendering and terminated with an ANR report (Lifecycle Callback, Screen Off). A later attempt with the staged consumer also moved to the background when idle. These events do not prove that the linked libraries caused the termination. After relaunching the staged consumer and immediately selecting the button three times, real device logs showed matching begin/returned pairs for all three stages, with no failed stage. The third stage only returns successfully when curl_version() includes both pinned version strings. Subsequent running-app checks still listed the diagnostic component. This is a runtime version-call pass, not a cold-start reliability or network security pass.

The new staged consumer passed actual SDK typechecking, all three package builds and ABI validation. The aarch64 VPKG was inspected using VPT show-contents and included lib/aarch64/libImmichTransportProbe.so. No network request was performed. No real credentials were used. No watchdog settings, privileges or trust configuration were changed. See [Amazon ANR triage](https://developer.amazon.com/docs/vega/2.0/triage-guidelines).

The next gate is a narrowly scoped asynchronous native transport probe: checked libcurl options, explicit trust source, bounded response, cancellation and synthetic HTTPS redirect/cookie/TLS tests. Never call blocking network operations on the JS thread. Production login and private streaming remain disabled.

## Worker-only HTTPS primitive and host security regression (2026-12-03)

HttpsTransport.cpp provides a blocking C++17 primitive intended exclusively for a future dedicated worker, not a JS/UI-thread call. It accepts a configured HTTPS origin and relative-to-origin absolute path, an API key, an explicit CA file, bounded request/response sizes, a timeout and an atomic cancellation flag. The implementation uses one fresh curl easy handle per request, checks each setopt result, refuses redirects (including HTTP downgrades), verifies peer and hostname with TLS >=1.2, does not enable cookies and returns sanitized error categories. Host builds explicitly disable proxy and netrc; the pinned Vega build compiles those features out (all three CMake caches confirmed proxy, netrc and cookies disabled). There is no production trust bundle or public JS interface yet.

Reproduce the host test with `bash scripts/test-native-https.sh` (C++17, pkg-config, libcurl >=7.85.0 with OpenSSL backend, Python 3 and openssl). On the M4 Mac the command used Homebrew libcurl 8.23.0 with OpenSSL 4.1.0 via PKG_CONFIG_PATH=/opt/homebrew/opt/curl/lib/pkgconfig. The test created temporary certificates and bound three local servers to loopback only. 43 host checks passed, including positive controls at both HTTPS origins, 30 redirects (GET/POST, all five statuses, same origin/cross-origin/downgrade) with zero sink requests, a same-process cookie pair, invalid CA and hostname, forbidden URL forms, body-size boundary, timeout and cancellation. The test uses only synthetic credentials. CI now runs the same host matrix with its system OpenSSL-backed libcurl; the CI run has not yet been observed.

Official `vega build -b Release` with SDK 2.0.15159 also compiled and linked the new C++ source for all three target architectures using the pinned libcurl 8.23.0/OpenSSL 3.5.10. This is a compilation result only; the new HTTPS primitive was not executed in the VVD, and no new consumer VPKG has been installed. Next: use the documented asynchronous TurboModule Promise/Callback pattern with bounded worker lifetime and cancellation, select and validate a trusted CA source, and repeat the matrix on the VVD. DNS cancellation latency, resource exhaustion, error mapping, private media transport and physical hardware need additional testing. Keep live login disabled. References: https://developer.amazon.com/docs/vega/2.0/advanced-turbo-module-topics and https://curl.se/libcurl/security.html .

## Asynchronous Vega HTTPS probe — verified on the M4 VVD

The new diagnostic module in `probe/` replaces the version-check interface (keep the older version-check test separate). It follows Amazon's public Promise/threading API: https://developer.amazon.com/docs/vega/2.0/types-in-native-code and https://developer.amazon.com/docs/vega/2.0/advanced-turbo-module-topics . A worker holds shared request state, not a raw module pointer; one request is admitted at a time, cancellation requires the active request ID, and module destruction marks an active request cancelled. It returns only a sanitized error category, HTTP status and body length, not arbitrary server data. This is diagnostic code with fixed loopback endpoints and a synthetic key, not a general production bridge. Runtime teardown with a pending Promise and DNS cancellation latency are not proven.

Reproduce on a disposable development VVD with SDK 2.0.15159:
- Prepare the generated module and consumer projects as above. Copy `probe/ImmichTransportProbe.ts` into the native project's src/turbo-modules directory, run the generated npm run kepler-codegen, then copy our probe .h/.cpp into its kepler/turbo-modules directory. Retain generated registration and spec. The CMake include adds HttpsTransport.cpp and its include path.
- Use the official vega build command above for all targets and npm run build:js. Set the diagnostic package version to 0.0.2 (npm version 0.0.2 --no-git-tag-version in a fresh 0.0.1 generated module), then pack the already-built module with npm pack --ignore-scripts. Install that tarball in the isolated RN 0.83 consumer. Keep the distinct com.manantra.immichvegatv.netprobe package ID. Copy tests/NativeAsyncTransportProbe.tsx as its App entry.
- From the repository root, run python3 tests/vega_https_probe_server.py prepare .vega-local/transport-async-tls (requires a new directory). Copy only transport-probe-ca.pem and transport-probe-wrong-ca.pem into the diagnostic consumer's assets directory. Never package the private keys. Both are temporary test certificates, not production trust anchors. Run the SDK TypeScript check and consumer build. Verify both public certificate assets and lib/aarch64/libImmichTransportProbe.so with vpt show-contents; validate VPKGs with official vpt validate.
- Ensure port 18783 is free and no existing reverse mapping uses it. Start python3 tests/vega_https_probe_server.py serve .vega-local/transport-async-tls on the Mac; the server binds loopback only. Use vega device start-port-forwarding --port 18783 --forward false for development-only reverse forwarding. Install and launch the aarch64 diagnostic VPKG with vega run-app; select Run synthetic HTTPS tests. Inspect package-filtered loggingctl logs and server logs. Require ALL PASS for the current launch and exactly /direct, /redirect, /large, /slow, /direct in fresh server logs, each with synthetic_key=true and cookie_present=false. Stop the test server and reverse mapping (vega device stop-port-forwarding --port 18783 --forward false) when finished. Do not use reverse forwarding in the shipped app.

Observed December 3, 2026 on the actual aarch64 VVD: ALL PASS, valid HTTPS response, 302 rejected with no destination request, untrusted certificate rejected before any HTTP request, body limit enforced, second request rejected while busy, wrong ID rejected, JS timer fired while a native request was pending, correct ID cancelled, and subsequent HTTPS succeeded. Host server logs matched the exact five expected requests. The diagnostic did not test a Set-Cookie response, all redirect statuses, cross-origin or downgrade redirects, hostname mismatch, timeout or repeated app teardown on the VVD. Those remain separate runtime gates; the host matrix covers many of them. The 0.0.2 module and consumer compiled for all three architectures; SDK TypeScript and default strict VPT manifest/ABI validation passed, with the existing dlopen warning. No production trust store or user authentication was enabled. GitHub Actions host regression at 1706ab7 completed successfully (run 47013251189).

## Full VVD HTTPS security matrix — verified December 3, 2026

The diagnostic module version 0.0.3 extends 0.0.2 with a fixed allowlist of test scenarios, without accepting arbitrary URLs, paths or credentials from JavaScript. The consumer now checks 45 assertions. The local fixture runs two TLS listeners with distinct certificate identities (127.0.0.1:18783 and localhost:18784) and a plain HTTP listener (127.0.0.1:18785), all bound to host loopback. The TLS bundle contains the two temporary public test certificates. Positive GET/POST controls and a positive second HTTPS origin control establish reachability; all 30 redirect cases (five statuses, two methods, same origin/cross origin/downgrade) must return the expected redirect result and never contact any sink. The server verifies the synthetic key, exact POST body and absence of cookies, including after a Set-Cookie response. The consumer also checks hostname mismatch, untrusted certificate, rejected HTTP, unknown scenario, exact and excessive body sizes, timeout, cancellation, busy/wrong-ID handling and a subsequent successful request.

Reproduction changes relative to the 0.0.2 instructions above: use module 0.0.3, a fresh fixture directory (e.g. `.vega-local/transport-matrix-tls`), and development-only reverse forwarding on all three ports 18783/18784/18785. Copy only transport-probe-ca.pem (the concatenated test public certificates) and transport-probe-wrong-ca.pem into the diagnostic consumer assets. Never package server.pem, second.pem, private keys or a test certificate in production. After building and launching the separate diagnostic VPKG, select Run synthetic HTTPS tests. Require the current launch's ASYNC_TRANSPORT_MATRIX / MATRIX ALL PASS 45 device log and independently run `python3 tests/vega_https_probe_server.py verify <fresh-server-log>`. The verifier rejects missing, extra or reordered requests and any cookie, unexpected key or request-body failure. Regression tests run through core CI. Stop the fixture and remove all three reverse mappings at completion.

Observed on the actual aarch64 VVD with SDK 2.0.15159: initial expanded run produced all 40 expected server requests but the device log lacked the final app assertion (only 39 per-case success messages were captured). The consumer was rebuilt to retain per-case results in its UI and emit a compact terminal summary, without altering platform log limits or security settings. A fresh repeat produced MATRIX ALL PASS 45 in the device log and an independently verified exact 40-request sequence, including all 30 redirect sources and zero sinks. Both server identities were loopback-only; this is not a public Internet or hardware test. SDK TypeScript, all three native module/consumer builds and the default ABI validation passed. The existing dlopen warning remains unresolved. The old 0.0.2 single-redirect procedure is superseded by this matrix.

Next release gates: select and maintain a legitimate production CA bundle (including license and update policy), verify public trusted HTTPS and failure cases in the VVD, design the general origin-bound production bridge and response handling, test lifecycle teardown and DNS cancellation, and then exercise a dedicated Immich test instance. No real user authentication, private media or production trust bundle is enabled. Prior CI run 47014017303 at 12a7586 completed successfully.

## Public HTTPS trust source — verified December 3, 2026

Selected curl's Mozilla CA extract (https://curl.se/docs/caextract.html), revision 2026-11-05, 118 certificates. The official dated download and its published SHA-256 file matched the current bundle on the Mac at review time. The immutable revision and expected hash are pinned in `scripts/stage-public-ca.py`. The staging script refuses corrupted cached/downloaded data, mismatched certificate counts and private-key markers. It does not silently trust a new upstream hash. No test certificate is merged into the public bundle.

Run `python3 scripts/stage-public-ca.py .vega-local/NetworkProbe/assets/immich-public-ca.pem` in the diagnostic build. Module 0.0.4 adds two fixed anonymous scenarios at https://curl.se/robots.txt. Use `tests/NativePublicHttpsProbe.tsx` as the separate consumer's entry; retain only the public CA asset and the unrelated fixture CA needed for the negative control (other local matrix assets may still be present in this diagnostic build). Build the module and consumer as above, verify the assets and use the official VPT ABI check. Launch on VVD, select Test public HTTPS, and require the current launch's PUBLIC_CA_PROBE results. No reverse mapping, test server, custom network proxy, real account or API key is required. Anonymous mode explicitly rejects a nonempty key; ordinary authenticated mode still rejects a missing key. The diagnostic never accepts caller-provided endpoints.

Observed on the actual ARM64 VVD with SDK 2.0.15159: trusted none 200 66; untrusted tls 0 0; PUBLIC CA ALL PASS 2. The positive request used the pinned public CA file; the negative control used the unrelated fixture CA. The host HTTPS regression now passes 46 cases, including no authentication headers on an anonymous request and refusal of invalid anonymous/authenticated combinations. Four CA staging regressions passed locally. The module and consumer built for all three architectures; SDK TypeScript and build-time official ABI checks passed. The previous full 45-check VVD matrix was at 0.0.3; it has not been rerun with 0.0.4. The existing dlopen warning remains.

### Trust maintenance and distribution requirements

The extract is separately licensed MPL-2.0, not relicensed GPL-3.0 by this project. Source: https://curl.se/ca/cacert-2026-11-05.pem ; Mozilla source location is recorded in its header. License: https://www.mozilla.org/MPL/2.0/. Retain the unmodified upstream file, source availability, applicable notices and full MPL license with any redistributed bundle; review redistribution requirements for all bundled dependencies before Appstore submission. No CA bundle is committed or included in the production app yet. A release must package only the reviewed public bundle, never diagnostic certificates.

Review the upstream CA Extract revision at least monthly and before every release; monitor Mozilla/curl trust changes and security advisories. For updates, review certificate additions/removals and upstream published hashes, pin the dated file and new digest/count, repeat positive and negative trust tests and the security regression suite, then release the updated app. Do not fetch a mutable trust list automatically on a user's device. This is a documented maintenance policy, not an already automated update service. The PEM extraction does not preserve all additional Mozilla browser trust constraints; do not describe it as equivalent to Firefox's entire trust policy. Public certificate revocation behavior, custom/private CAs, native platform trust API availability and release licensing remain to be reviewed. Production login stays disabled pending the general origin-bound bridge, lifecycle/security review, and dedicated Immich integration tests.

## Immich client integration fixture — verified December 3, 2026

Module version 0.0.5 adds an explicitly diagnostic requestFixture method. It rejects every origin except https://127.0.0.1:18786, every key except the fixed synthetic test key, and paths/methods outside the small fixture allowlist. It uses the fixture CA only. The production app must never import this method or package these test certificates. The existing worker and cancellation implementation is shared with the earlier diagnostics. The HTTPS primitive now reports only an allowlisted response media type. Successful bounded response bytes are encoded as base64 in a JSON envelope; HTTP errors do not transfer the response body.

The platform-independent src/immich/nativeTransport.ts adapter binds requests to the configured API root, permits only the known read endpoints (including POST metadata search), requires the strict redirect/credential options, validates the key and request body, sets endpoint-specific byte limits, rejects concurrent requests, forwards cancellation by unique request ID, bounds and decodes the native envelope, and reconstructs the Response consumed by the existing ImmichClient. There is no global fetch fallback. It is not yet enabled in ImmichApp. The fixture bridge is not a general production bridge.

Reproduce with SDK 2.0.15159: build/pack module 0.0.5, install it in the separate NetworkProbe consumer, copy src/immich/client.ts and nativeTransport.ts into that consumer's immich-app/immich directory, and use tests/NativeImmichFixture.tsx as the entry. Use a fresh certificate fixture prepared with tests/vega_https_probe_server.py as described above; copy the public fixture CA into the diagnostic assets. Start tests/vega_immich_fixture.py serve with that fixture directory on the host. The server binds to host loopback only. Enable development-only reverse forwarding on port 18786, launch the matching diagnostic VPKG, and select Run synthetic integration. Require the current process's IMMICH_NATIVE_FIXTURE / CLIENT ALL PASS 6 and IMAGE RENDERED logs, and independently verify the fresh server log with python3 tests/vega_immich_fixture.py verify. Stop the fixture and remove the reverse mapping afterwards. Never use a real API key for this test.

Observed on the actual ARM64 VVD: all six client assertions passed, five authenticated fixture requests matched exactly (version, albums, POST metadata search, thumbnail and preview), and React Native reported IMAGE RENDERED. The request to a different origin and the request with a wrong key were rejected before contacting the fixture. The fixture is a small synthetic API-compatible server, not a real Immich installation; people, favorites, pagination across multiple pages, v2 interoperability and large image memory behavior remain unverified at this layer. The native module and consumer compiled for all three architectures; SDK TypeScript and build-time official ABI checks passed. The host HTTPS suite still passed 46 cases, and 43 core TypeScript tests passed including five adapter tests. The adapter's explicit .ts import was added for Node's native TypeScript test runner after the successful VVD run and passed SDK TypeScript checking; the fixture logic is unchanged.

Next: create a separately named production module with a native origin-bound session and public CA only, explicitly manage session/key disposal and in-flight cancellation, test concurrency and lifecycle on Vega, then integrate with a disposable actual Immich instance. Base64 copies may consume substantial memory at the six MiB preview limit; assess this on device and prefer a documented binary bridge if needed. The 45-case VVD security matrix and public CA tests need rerunning on the refactored 0.0.5 module. Production authentication and private video stay disabled. The dlopen warning and distribution/license review remain open.

## Separate native session module — verified December 3, 2026

The new SDK module ImmichTransport (version 0.0.1) is separate from ImmichTransportProbe. Session.cpp implements a single in-memory session with a fixed HTTPS origin, validated API prefix and API key. Requests specify a session generation, request ID, allowlisted relative API endpoint, method, body and bounded response size; they cannot choose another origin, key or CA path. The native session independently validates the endpoint and permits only read operations including metadata-search POST. At most one job is admitted. Closing invalidates the session and marks active work cancelled; replacement waits for the admitted worker to finish. Native owned key strings are cleansed on close/destruction on a best-effort basis, not guaranteed erased from all JavaScript, SDK or libcurl copies. Session generations isolate stale requests but are not cryptographic security tokens. The adapter in src/immich/nativeSession.ts also invalidates pending responses on close and forwards cancellation with both IDs. The main app still does not activate this adapter.

Reproduce with SDK 2.0.15159: generate a fresh basic-turbo-module project named ImmichTransport in .vega-local/ImmichTransport, install generated dependencies, copy session/ImmichTransport.ts to src/turbo-modules, run npm run kepler-codegen, and copy session/ImmichTransport.{h,cpp} to kepler/turbo-modules. Append the following to the generated CMakeLists.txt:

```cmake
set(IMMICH_TRANSPORT_TARGET ImmichTransport)
include("${CMAKE_CURRENT_SOURCE_DIR}/../../native/transport/Curl.cmake")
target_sources(ImmichTransport PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/../../native/transport/session/Session.cpp")
target_include_directories(ImmichTransport PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/../../native/transport/session")
```

Build with the same staged upstream sources and official Vega Release command as before, run npm run build:js and npm pack --ignore-scripts. Install the new package into a disposable consumer with tests/NativeSessionProbe.tsx as entry and client.ts, nativeTransport.ts and nativeSession.ts under immich-app/immich. Remove the old probe dependency, stage the pinned public CA as assets/immich-public-ca.pem, and do not copy any fixture CA or private key. Use a fresh build directory (move the old generated build and buildinfo.json aside). Incremental builds were observed to retain obsolete native libraries and certificate assets even after uninstalling the old dependency; do not distribute such a package. Inspect each fresh VPKG with official vpt show-contents, require lib/<architecture>/libImmichTransport.so and assets/immich-public-ca.pem, reject ImmichTransportProbe, transport-probe certificate assets and private keys. Run the SDK TypeScript and ABI checks. Launch the aarch64 diagnostic consumer and select Run session checks. The loopback port 18787 must have no listener or reverse mapping; no external endpoint is used. Require SESSION ALL PASS 15 in the current process's device logs. No real API key is used.

Observed: initial native configuration failed because OpenSSL.cmake still referenced the old diagnostic target; both shared dependency files now use the selected module target. All three native and consumer Release builds and official ABI validation passed; a clean consumer build contained only the new library and public CA in each architecture. The initial input produced no test log; repeating the selection produced SESSION ALL PASS 15 on the running ARM64 VVD. The loopback connection failure mapped to a network error, and invalid/closed sessions and disposed adapter were rejected. The native host session policy suite, 47 TypeScript tests (including four session adapter tests) and 46 host HTTPS tests passed. CI includes the new native session test.

Remaining gates: positive authenticated HTTPS against a disposable actual Immich instance with a valid public certificate; active request cancellation and close on the new module in VVD; lifecycle teardown and detached worker/Promise delivery races; concurrency and large-image memory; review key copies in the old ImmichClient and use of native session disposal on disconnect. The previous diagnostic's 45-case matrix is not a runtime test of this new module. The new module has not been linked to the main app; live login, persistence of real keys and private video remain disabled. The dlopen warning remains unresolved. Public CA and upstream license review is still required.

## Main-app integration with live login still gated — December 3, 2026

The main React Native app now accepts an explicit native connection factory. The generated native-session entry uses the separate ImmichTransport module, but loads it lazily only for a live connection. LIVE_CONNECTIONS_ENABLED remains false, so no user server/key fields or network login are exposed. A ConnectionSlot owns pending and established connection handles; disconnect, cancelled/replaced connection attempts and component teardown invalidate the handle and close its native session. An AppState listener is prepared to disconnect live sessions on background/inactive and clear the key input. The existing offline demo remains independent.

The factory constructs the existing ImmichClient with a non-secret internal placeholder; the real API key is passed to the native module at session creation, not retained as the client request key. The React input is cleared when starting a connection. JavaScript/runtime copies are not guaranteed erased, and closing an already shutting-down native bridge is best effort. No credential persistence has been added.

To reproduce the integrated app build, generate the normal project with scripts/prepare-vega.sh, build the separate native module 0.0.1 as above, then before the first app build run:

```bash
bash scripts/stage-native-session-app.sh .vega-local/ImmichVegaTV .vega-local/transport-module-package/amazon-devices-immichtransport-0.0.1.tgz
cd .vega-local/ImmichVegaTV
./node_modules/.bin/tsc --noEmit --skipLibCheck
npm run build:release
cd ../..
bash scripts/verify-native-session-app.sh .vega-local/ImmichVegaTV
```

The staging script refuses existing build output, copies the tracked sources and separate native entry, installs the explicitly supplied locally built module, and stages the pinned public CA. Preserve old build output elsewhere rather than packaging stale artifacts. The verifier uses official VPT ABI validation and checks that every architecture contains the native module, public CA and demo video without diagnostic libraries or certificate/key assets; it extracts and verifies the CA bytes against the pinned hash.

Observed on the M4 Mac with SDK 2.0.15159: TypeScript passed; all three clean Release packages built and passed ABI validation. The ARM64 main app installed and launched. The actual Appium/Kepler offline UI smoke scenario completed successfully (library pagination, rendered photo, next/previous position, favorites, Back and disconnect). Six synthetic screenshots were saved locally, not committed. All 49 core TypeScript tests passed; the previous native module CI was green. No live session was opened through the main app. The AppState/teardown handling for an actual live session, large-image memory, scheduling when a thumbnail request overlaps navigation, and positive real-server compatibility are still unverified. Keep live login disabled until these are resolved; the existing dlopen warning and distribution/license review remain open.

## Bounded request scheduling and navigation cancellation — December 3, 2026

The main app and session adapter now use a bounded single-worker request queue instead of rejecting every overlapping request. Metadata requests and full-size previews take priority over waiting thumbnail/portrait downloads; FIFO order applies within each priority. At most eight jobs wait and only one may enter the native bridge. An active request continues to occupy its slot until the native Promise settles, including after cancellation. A queued abort removes that job without calling native code. Closing a session closes the queue and invalidates pending responses. Existing per-request deadlines include time spent waiting; the queue does not guarantee latency or preempt an already active thumbnail for a foreground request. Viewer, covers, portraits and gallery effects now pass AbortSignals through ImmichClient and abort obsolete image work during effect cleanup. No certificate, origin or native endpoint policy was relaxed.

When reproducing older diagnostic instructions that copy client.ts/nativeTransport.ts/nativeSession.ts separately, also copy requestQueue.ts into the same directory. The regular staging script already copies all tracked app sources.

Observed: 56 TypeScript tests passed, including priority, capacity, queue disposal, cancellation while waiting/active, client viewer cancellation without fallback and failure recovery. These queue tests use fake bridge responses; they are not proof of active cancellation with the production module on the VVD. Actual SDK TypeScript and three app Release builds passed, and the official package verifier passed for all three architectures. ARM64 installed and launched; the offline Appium remote-navigation scenario completed, including pagination, viewer position changes, favorites and disconnect. Live connections remain gated. The known dlopen warning remains.

### Actual Immich test instance preflight

The Mac has Docker Desktop and Docker Compose v5.6.1 installed, but the Docker API socket was not available at inspection. No existing Docker workload was started or modified. Free disk space was approximately 210 GiB; RAM availability for simultaneous emulator and Immich workloads has not been verified. Use the official Immich Compose deployment instructions at https://docs.immich.app/install/docker-compose/ and requirements at https://docs.immich.app/install/requirements/. A dedicated test deployment must use a pinned supported release, separate project name, isolated database and upload directories, synthetic images only, a separate read-only API key and a TLS endpoint with a matching hostname trusted by the pinned public CA. See https://docs.immich.app/administration/reverse-proxy/ for HTTPS configuration. Do not expose a test deployment to the public Internet simply to obtain a certificate, disable TLS verification, add diagnostic trust to the production bundle, or reuse a personal library/key. No suitable authorized TLS test endpoint has been established. No actual Immich server was installed or queried during this step. Next runtime gate: test active request cancellation and queued dispatch/close using the real native module, then positive authenticated reads against an isolated actual Immich instance.

## Active cancellation on the production module in VVD — December 3, 2026

The separate NativeActiveCancelProbe.tsx consumer uses the unchanged production ImmichTransport 0.0.1 and the current nativeSession/nativeTransport/requestQueue/client sources. The loopback-only tests/vega_cancel_fixture.py fixture accepts TCP and reads a bounded TLS ClientHello without responding or completing TLS. It uses no test CA, no external endpoint and no actual API key. It reports only whether TLS began, the connection closed, and whether the synthetic credential was present. TLS verification remains enabled.

Reproduce in the separate NetworkProbe consumer, with only the production native module and pinned public CA, by copying the four current TypeScript client/adapter sources into immich-app/immich and tests/NativeActiveCancelProbe.tsx as the entry. Run SDK TypeScript and the release build. Ensure port 18788 is free on the host and has no existing reverse mapping. Start python3 -u tests/vega_cancel_fixture.py serve on the host; use the official development-only vega device start-port-forwarding --port 18788 --forward false. Install/launch the diagnostic consumer on the ARM64 VVD and select Run cancellation checks. Allow up to 30 seconds for the current process's IMMICH_ACTIVE_CANCEL_V2 terminal result; do not terminate the fixture while tests are pending. Require ALL PASS 15 and independently verify the fresh fixture log with python3 tests/vega_cancel_fixture.py verify LOG. Stop the fixture, remove the reverse mapping and uninstall the diagnostic consumer when finished.

Observed: SDK TypeScript and all three diagnostic consumer builds passed; ABI validation passed with the existing dlopen warning. The first run used a fixed nine-second observation window and ended prematurely, with three connections observed and a failed final queued-dispatch assertion. That run does not establish a production defect or a pass. A fresh run using terminal-log polling passed all 15 assertions, with exactly four closed TLS handshakes and no observed synthetic key. It verified real native busy and ID checks, active cancellation, cancellation settling within the test's 2.5-second bound, close cancelling a pending request, stale token rejection, opening a replacement session, and queued dispatch/close via the real production module. No successful TLS or HTTP exchange occurred in this test. Cancellation after successful TLS during response streaming, application teardown, DNS latency, real Immich compatibility and large-image memory remain unverified. Live login remains gated. No existing Docker service, real server, certificate trust configuration or private media was modified.

## Lifecycle diagnostic and ABI investigation — December 3, 2026

The separate tests/NativeLifecycleProbe.tsx consumer uses the unchanged production ImmichTransport 0.0.1 and the current client/session/queue adapters. It starts an authenticated-mode request with a synthetic key to the loopback-only stalled TLS fixture on port 18788, closes the session on a React Native AppState background/inactive event, and checks that the disposed client cannot be reused and that a replacement session can be created. It is not the main app and does not change the live-login gate. Build it in the separate NetworkProbe project as for NativeActiveCancelProbe.tsx, keeping only the production native module and pinned public CA. The test should be considered inconclusive unless the background event demonstrably occurs during active native work and all assertions and independent fixture observations agree.

Observed with SDK 2.0.15159: TypeScript and three diagnostic consumer builds passed; official ABI validation passed with the existing dlopen warning. The actual ARM64 VVD run started the request at device-log time 08:50:52.054885 and reported the request ending before lifecycle close at 08:50:55.066162. The platform reported movedToBackground at 08:50:56.126976, after the three-second connection timeout. The loopback server saw one closed TLS handshake and no synthetic key. This is a failed/inconclusive lifecycle test, not evidence that the production AppState close path works or is defective. Do not loosen connection timeouts or trust verification merely to pass this diagnostic. A controlled, correctly trusted HTTPS endpoint that can delay its response after the TLS handshake is needed for a reliable lifecycle/streaming cancellation test. Actual app teardown remains unverified.

Read-only ABI investigation: using the SDK's llvm-nm, the ARM64 OpenSSL libcrypto.a archive has undefined dlopen, dlclose, dlsym, dladdr and dlerror references in libcrypto-lib-dso_dlfcn.o. The final libImmichTransport.so imports all five functions on ARM64, ARMv7 and x86_64. The ARM64 ELF dynamic dependency list contains libkeplerscript.so, libapmf.so, libc.so.6 and ld-linux-aarch64.so.1. OpenSSL's bundled INSTALL.md documents no-dso as disabling support for loading dynamic shared objects, whereas no-module prevents building dynamically loadable engines. This explains why the existing no-module configuration does not remove all DSO imports. The documented no-dso option is a candidate for a subsequent isolated build and complete TLS/security regression, not a verified fix. No OpenSSL build options, certificate trust, main-app source or production native module were changed in this step. Previous GitHub CI at 8794cf4 was green.

## OpenSSL without dynamic loading — verified December 3, 2026

OpenSSL 3.5.10 is now configured with its documented no-dso option in addition to the existing static/no-module configuration. Both the separate diagnostic module (0.0.6) and production module (0.0.2) were built from fresh SDK build directories on the M4 Mac, with the original pinned OpenSSL/libcurl archives and explicit --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON. Specify the upstream source path in its own separate --cmakeFlags argument, as documented by vega build --help. The default is now ON; OFF is retained only to reproduce older builds. Old output and 0.0.1 production tarball remain local for comparison. No TLS option, certificate validation, protocol restriction, or SDK ABI policy was relaxed.

Run scripts/verify-no-dso.sh with the generated module directory, absolute path to the selected official SDK llvm-nm, and module name. On all three architectures, the new binaries import none of dlopen/dlsym/dlclose/dlerror. The additional dladdr introspection import is reported, not suppressed or modified; the ARM64 SDK libunwind.a archive contains it in libunwind.cpp.o, and the newly built OpenSSL/libcurl archives have no such imports. The earlier verifier initially rejected dladdr; the revised policy distinguishes address introspection from actual loading and the shell regression verifies that dlopen is still rejected. Official VPT ABI validation independently passed on all architectures without the prior dlopen warning. No changes were made to SDK libraries or validator settings.

On the actual ARM64 VVD the 0.0.6 diagnostic passed MATRIX ALL PASS 45 (40 expected HTTP requests, 30 redirects and zero sink requests, no cookies), followed by PUBLIC CA ALL PASS 2 (HTTP 200 using the pinned CA, TLS failure with the unrelated test CA). The new 0.0.2 production module passed the 15 active cancellation/session/queue checks; the stalled TLS fixture independently observed four closed handshakes and no synthetic key. The 56 core TypeScript tests and verifier shell regression passed. The main app was staged from the 0.0.2 tarball into fresh build output and all three VPKGs passed the stricter package check:

```bash
IMMICH_REQUIRE_NO_DSO=1 bash scripts/verify-native-session-app.sh .vega-local/ImmichVegaTV
```

This optional additional package gate rejects the SDK dlopen warning and was demonstrated to reject the old app; it also retains all existing CA hash, library and diagnostic-asset checks. The new packages contain only the production transport and public CA, no fixture certificates/keys. Keep live login gated: positive authenticated reads from a real Immich server, cancellation during a trusted HTTP response, lifecycle teardown, memory and physical hardware remain unverified. Neither a real server nor the Mac's Docker service was changed.

The actual main-app ARM64 installation and Appium/Kepler offline remote-navigation smoke scenario also passed, including library pagination, preview rendering, next/previous position, favorites, Back and disconnect. The diagnostic app and all four temporary reverse mappings were removed. The no-dso change is a tested configuration improvement, not a declaration of Appstore readiness.

## Actual component background cancellation — verified December 3, 2026

The revised disposable NativeLifecycleProbe uses the public
useKeplerAppStateManager API, matching the main application's component
lifecycle mechanism. It retains the unchanged production native module
0.0.2, pinned public CA, client, adapter and queue. A synthetic albums
request starts a stalled TLS handshake; a second albums request is
queued. The background callback closes the session. The probe requires
native close acceptance, the actual native cancelled result, both
client requests rejecting, exactly one dispatched request, rejection
of the disposed client and stale native token, and creation/closure
of a fresh session only after return to the foreground. This is a
diagnostic consumer, not an enabled live-login path.

Copy tests/NativeLifecycleProbe.tsx into the separate NetworkProbe
consumer as NativeModuleCheck.tsx, and the current four client/adapter
sources into its immich-app/immich directory. Use only the production
module archive and pinned public CA asset. SDK typechecking, all three
release builds and official VPT ABI validation passed without the
former dlopen warning. VPT inspection of ARM64 confirmed the production
module and public CA, not private keys or test trust anchors.

From the repository root, with the main app installed and exactly one
connected device (emulator-5554, simulated TV), the test harness owns
the separate probe installation, local fixture and temporary reverse
port mapping. It refuses to overwrite an existing mapping or probe
installation. Provide a fresh local output directory.

```bash
python3 tests/run_native_lifecycle_probe.py .vega-local/native-lifecycle-warm-new
```

The host starts the loopback stalled-TLS fixture using its optional
--observe-start mode. After a confirmed visible probe, it selects the
test button with the documented development input tool. The independent
fixture observes the TLS ClientHello, triggering the official Vega CLI
launcher immediately. The test checks NOT_VISIBLE and then VISIBLE
with the same LCM PID, using the documented orpheus:// warm-return
route. It requires the ordered scoped lifecycle messages and exact
fixture events (one TLS handshake, closed connection, no synthetic
credential observed). The 3-second connection timeout and TLS
verification are unchanged. No completed TLS or authenticated HTTP
exchange is attempted.

Three runs reached all required native/client assertions and matching
fixture observations. The first exploratory run stopped before sending
a request because an early READY log was missing. The first successful
assertion run (PID 516481) closed the session about 1.05 s after the
request-start log; its CLI log wrapper left child processes, which
were subsequently stopped. A repeated successful assertion run (PID
518089) encountered a cleanup error when signalling an exited input
process; the owned log stream, fixture, reverse mapping and diagnostic
were explicitly cleaned and the main app restored. The revised
harness checks already-exited processes, owns separate subprocess
sessions and attempts all cleanup operations even if one fails.

The final end-to-end harness run (PID 519618) passed and exited zero.
Request start was 11:54:16.576652, background close 11:54:17.443174,
cancelled/disposed 11:54:19.589324 and ALL PASS 11:54:19.889029 in
device logs. The background close preceded the original connection
timeout; the native result was cancelled, not timeout. JS settlement
was observed after the warm return and must not be interpreted as
native cancellation latency. The fixture independently confirmed the
single terminated handshake with no synthetic key. Four verifier unit
tests passed. The normal main app was restored and confirmed running;
the diagnostic was uninstalled, reverse mapping absent, and no
fixture listener or diagnostic log-stream process remained.

This resolves the stalled-handshake component-background cancellation
gate on the ARM64 VVD. It does not prove cancellation after successful
TLS during HTTP response streaming, worker lifetime on native module
destruction, DNS cancellation, real authenticated Immich compatibility,
or physical device behavior. The main app binary and live-login gate
remain unchanged. No real server, credential or trust policy was
modified. Raw logs remain local under .vega-local/.

## Background cancellation after successful TLS — verified December 3, 2026

A separate ResponseCancelProbe consumer reuses the already-built
diagnostic module 0.0.6 and its fixed requestFixture endpoint
(https://127.0.0.1:18786). It exercises the shared HttpsTransport
implementation and diagnostic worker, NOT the production Session
admission/close implementation. The fixture accepts only the fixed
synthetic key and GET paths /api/albums and /api/server/version.
Neither production CA assets nor production code are changed.

Reproduce on the same disposable simulated ARM64 TV with the main
app installed. Generate a fresh test certificate directory using
the existing fixture helper; it must not already exist. Create
a new diagnostic consumer using the official template and retain
the distinct diagnostic component ID (never the main app ID).

```bash
python3 tests/vega_https_probe_server.py prepare .vega-local/response-cancel-tls
vega project generate --template helloWorld --name ResponseCancelProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/ResponseCancelProbe
(
  cd .vega-local/ResponseCancelProbe
  mkdir -p assets
  cp ../response-cancel-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeResponseCancelProbe.tsx NativeModuleCheck.tsx
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.6.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release
)
python3 tests/run_native_lifecycle_probe.py .vega-local/response-cancel-run-new --response
```

The generated template already declared the network manager want; an
initial redundant assertion stopped before dependency installation.
The existing manifest declaration was retained. A fresh diagnostic
build passed SDK typechecking, all three release builds and VPT ABI
validation. ARM64 package inspection showed only the diagnostic native
library and public fixture certificate, not the production transport or
a private key. The certificate is temporary and must never be copied
into the main app, a device trust store or the public CA bundle.
Refresh expired fixture certificates and rebuild only the diagnostic.

The independent loopback server completes TLS, accepts the synthetic
key without cookies, sends HTTP 200 with Content-Length 65536, writes
and flushes the first 1024 bytes, then waits for peer closure without
sending the remainder. The host launches the installed Vega launcher
on the fixture's partial-body marker. Actual LCM visibility and a
same-PID orpheus warm return are required. The diagnostic requires
cancelProbe to accept the active ID at background, the exact cancelled
result with zero status and empty body/MIME, and a subsequent exact
successful JSON response after foreground return. The five-second
diagnostic request timeout remains unchanged.

Observed run PID 524550: REQUEST STARTED at 12:04:38.757834,
CANCEL ACCEPTED background at 12:04:39.644728, PARTIAL DISCARDED at
12:04:39.830241 and ALL PASS at 12:04:42.051827. The independent
fixture observed successful TLS/HTTP, exactly 1024 bytes written
of 65536 declared, peer closure after approximately 1.046 seconds
from its partial write, and the recovery request without cookies.
The host harness exited zero. This confirms cancellation of an
incomplete response after successful TLS, rather than a timeout.
The fixture counts bytes written by the server, not an instrumented
client receive count. No exact native cancellation latency or
allocation reclamation is inferred. The four new response verifier
tests and four existing lifecycle verifier tests passed. The normal
app was restored, the diagnostic uninstalled, the reverse mapping
removed and the fixture/logstream stopped.

This resolves the shared diagnostic HTTPS primitive's partial-response
background cancellation gate on the VVD. Actual production Session
behavior during a trusted HTTP body transfer remains unverified
(the previous production diagnostic covered the stalled TLS handshake).
Module destruction, real-server compatibility and physical hardware
remain separate gates. The live-login restriction remains unchanged.
No user server or credential was accessed.

## Production session cancellation during a trusted response — verified December 3, 2026

The separate SessionResponseProbe uses the exact production native
module 0.0.2, the tracked session/client/adapter/queue code, and a
synthetic key. The only trust difference is an isolated, temporary
fixture certificate in the diagnostic package at the native module's
fixed CA asset path. The normal main-app public CA asset and native
module are unchanged. This diagnostic is not a distributable app.

Create a new fixture directory and generated consumer (never overwrite
or use the main app project). With the existing pinned production
module archive, reproduce using the public Vega CLI:

```bash
python3 tests/vega_https_probe_server.py prepare .vega-local/session-response-tls
vega project generate --template helloWorld --name SessionResponseProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/SessionResponseProbe
(
  cd .vega-local/SessionResponseProbe
  mkdir -p assets immich-app/immich
  # Diagnostic ONLY. Never copy this asset into the main project.
  cp ../session-response-tls/server.pem assets/immich-public-ca.pem
  cp ../../tests/NativeSessionResponseProbe.tsx NativeModuleCheck.tsx
  cp ../../src/immich/{client,nativeTransport,nativeSession,requestQueue}.ts immich-app/immich/
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransport-0.0.2.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release
)
python3 tests/run_native_lifecycle_probe.py .vega-local/session-response-run-new --session-response
```

The preflight validates both packages for all three architectures
with VPT, checks the extracted manifests against their distinct
component/package IDs, rejects diagnostic probe libraries and extra
certificate/key assets, verifies the pinned public CA in each main
package, compares each diagnostic CA to the fixture certificate, and
requires byte-identical native session libraries in each pair.
All three architecture comparisons and the six VPT validations passed.
No private key was included, no device trust store was modified, and
neither CA verification nor hostname verification was disabled.
Only the local test consumer uses the temporary fixture certificate.

The independent server completes TLS, writes 1024 bytes of a declared
65536-byte HTTP response, then waits for peer closure. The real
component background callback closes the native session; the probe
requires acceptance of close, exactly one dispatched request, the
exact native error-only cancelled envelope, rejection of both the
active and queued client requests, rejection of the disposed client
and stale token, and a successful version request from a fresh session
after a same-PID warm return. The production 12-second request
deadline remains unchanged. The fixture uses a stricter five-second
observation bound, not a modified native timeout.

Observed PID 527658: REQUEST STARTED at 12:10:17.720045,
CLOSED background at 12:10:18.620722, CANCELLED AND DISPOSED at
12:10:18.797568, ALL PASS at 12:10:21.018579. The independent
fixture recorded a single partial response, closure after
1.046565 seconds from the partial write, and a subsequent version
response; no cookies were observed. This is measured server-side
elapsed time, not an instrumented native cancellation latency or
client byte count. The harness exited zero. The normal main app
was restored, the diagnostic uninstalled, the reverse mapping removed,
and no fixture listener or scoped diagnostic log stream remained.
The existing verifier tests plus the new identity-isolation case passed.

The production session/queue cancellation gate during a trusted
incomplete HTTP response is now demonstrated on the ARM64 VVD.
The distinct trust asset means this is not a successful authenticated
request against a real publicly trusted Immich installation. Native
worker lifetime on module destruction, physical device behavior,
and real-server compatibility remain separate release gates. The
main app binary and live-login restriction remain unchanged.

## Forced process termination during a trusted response — December 3, 2026

The existing SessionResponseProbe and main packages from the previous
test were reused without rebuilding or changing any native code. The
new termination control runs the same preflight (six package validations,
three native-library byte comparisons, distinct component IDs, pinned
main CA and separate fixture CA). It uses the official Vega CLI
terminate-app rather than a custom signal or device-internal command.

```bash
python3 tests/run_native_lifecycle_probe.py .vega-local/session-terminate-new --terminate
```

Only run on the isolated simulated TV with a valid temporary fixture
certificate, as described above. The harness requires an independent
partial HTTP response marker before stopping the probe, absence from
both LCM and the running-app list, and a new visible PID before the
second cycle. The server must see exactly two ordered partial-response
and peer-closure pairs, no recovery request and no cookies. Both peer
closures must occur within the five-second observation bound; the
production request deadline remains unchanged at twelve seconds.

Observed ARM64 VVD results:

| Cycle | Probe PID | Server elapsed from partial write to closure |
| --- | --- | --- |
| 1 | 531191 | 0.747978 s |
| 2 | 531494 | 0.685060 s |

Both cycles used successful TLS and HTTP with 1024 bytes written of
65536 declared. The harness exited zero. The probe was uninstalled,
the reverse mapping removed, the fixture and log stream stopped, and
the main app restored. All ten lifecycle/response verifier tests passed.

The official CLI explicitly reports Force stopping. These observations
demonstrate process-level socket closure and a fresh process, NOT that
the native module destructor ran, joined threads or cleansed every key
copy. The SDK's documented threading model permits background workers
and promise settlement from those workers:
https://developer.amazon.com/docs/vega/2.0/advanced-turbo-module-topics
https://developer.amazon.com/docs/vega/2.0/types-in-native-code

The host C++ session test now uses two promise barriers and a real
worker thread to exercise owner shutdown during an admitted request.
It verifies permanent session invalidation, cancellation flag, refusal
of stale admission and delivery, and retention of the session object
until the worker finishes, even after the owning reference is dropped.
This is a deterministic session ownership test, not a TurboModule
destructor, network-I/O or runtime-unload test.

The remaining native architecture concern is explicit: the current
module destructor signals shutdown, but request workers are detached.
Shared Session/Job/Promise ownership alone does not establish that
the module's executable code remains loaded until every worker exits.
A managed worker lifetime with a shutdown barrier should be evaluated
without blocking ordinary JS requests or introducing a teardown
deadlock. The SDK runtime's actual unload/Promise teardown ordering
remains unverified. No production code, trust policy, live-login gate
or release status was changed in this test commit.

## Host-only managed worker experiment — December 3, 2026

A test-only C++ prototype in tests/managed-worker-test.cpp replaces
detached work with a single owned joinable thread. The owner thread
starts work, cancels it, pulls a completed native Response from a
one-slot mailbox, or shuts down. The worker does not hold a JS
Promise, JS handle or runtime callback, and shutdown sets the
cancellation flag before joining without holding the mailbox lock.
Cancellation also discards a completed but unread response. Once
shut down, the owner cannot start new work. This prototype is not
linked into the production native module.

```bash
bash scripts/test-managed-worker.sh
```

Six deterministic host cases passed: single-slot ownership and
reuse, cancellation of an unread result, cancellation of running work
and recovery, sanitized exception handling, shutdown and capture
release, and scope destruction. A host test using the unchanged
HttpsTransport implementation then establishes local TLS and receives
an incomplete HTTP response. The independent loopback fixture writes
1024 of 65536 declared bytes and signals the owner to cancel or shut
down. The cancel case requires an empty cancelled response and a
successful subsequent request; the shutdown case joins without
consuming a result and rejects future work. Both require observed
peer closure within five seconds against the unchanged twelve-second
request deadline. Temporary test keys and certificates are scoped to
the host fixture directory, which is removed after testing.

After an initial passing run, three repeated full runs passed all
eight cases (24 case executions); independent peer closure took
approximately 1.001–1.002 seconds in the six repeated HTTPS cases.
The existing session tests and 66 TypeScript tests also passed.
The new host test is included in the native HTTPS CI job.

Limitations: this is a synchronous owner-thread model, not an actual
TurboModule/runtime destruction test. Pulling a ready result joins
the worker after dropping the mailbox lock; it is not a proven
strictly nonblocking JS-facing method. The test only covers loopback
TLS and cooperative cancellation, not blocking DNS, runtime unload,
or native library thread-local cleanup. Amazon's public documentation
supports separate worker threads and Promise settlement from those
threads, but does not establish a safe destructor/join ordering
during runtime teardown:
https://developer.amazon.com/docs/vega/2.0/advanced-turbo-module-topics
https://developer.amazon.com/docs/vega/2.0/types-in-native-code

A pull-based native result API is a candidate alternative to
worker-side Promise ownership, not a decision to change the shipped
API. It would require public codegen API validation, bounded result
polling with lifecycle/cancellation handling, and evidence that
joining cannot stall runtime shutdown (including resolution of DNS
and native I/O cancellation). Do not replace the detached worker
in production solely on these host results. No app, credential,
device trust, native module or release gate changed.

## Resolver and worker teardown audit — December 3, 2026

Before moving the managed worker prototype into the Vega runtime,
audit the actual production native build. No new resolver dependency,
device DNS setting, module or main application change is needed for
this read-only check.

```bash
nm="$HOME/vega/sdk/vega-sdk/main/2.0.15159/workspace/App/NativeRuntime/build/private/toolchain/aarch64/mac/bin/llvm-nm"
python3 scripts/audit-vega-resolver.py .vega-local/ImmichTransport "$nm" \
  > .vega-local/license-review/resolver-audit.json
```

The audit requires exactly one build and libcurl link input per
architecture. It cross-checks the actual CMake cache and generated
curl_config.h and requires threaded-resolver archive symbols when
that backend is selected. It records file digests and selected ELF
imports, not source contents or local paths. The selected SDK LLVM
tool supports all three target ELF formats. Five verifier unit tests
passed; CI now includes them.

All three current native builds have ENABLE_THREADED_RESOLVER=ON,
ENABLE_ARES=OFF, USE_RESOLV_THREADED defined and USE_RESOLV_ARES
undefined. Each actual linked libcurl archive defines
Curl_async_thrdd_multi_destroy and Curl_thrdpool_destroy. Each
native module imports getaddrinfo, freeaddrinfo, pthread_create,
pthread_join and pthread_detach. The final modules are stripped;
these imports alone do not identify their callers or establish
runtime activity. Independent VPT extraction and byte comparison
confirmed that all three audited native libraries are identical
to the corresponding main-app package members.

Read-only review of the exact pinned curl 8.23.0 archive (SHA-256
8dadd7d2536a314f982ad05a651b713f426bf7d02cc2c76cffb9796f2218e6c5,
matching Curl.cmake) adds an important distinction. In lib/url.c
Curl_init_userdefined initializes quick_exit to zero. lib/easy.c
copies that setting to its owned multi handle. lib/multi.c calls
Curl_async_thrdd_multi_destroy with !multi->quick_exit during multi
cleanup; lib/vdns/asyn-thrdd.c passes the join flag through the thread
queue to Curl_thrdpool_destroy in lib/thrdpool.c. With joining enabled,
the latter waits for active slots to drain. HttpsTransport.cpp uses
curl_easy_cleanup via its unique_ptr and does not enable QUICK_EXIT.
Thus the pinned default requests resolver joining, rather than
intentionally detaching remaining resolver threads. This is source
inspection, not a measured DNS stall on the VVD. The request deadline
alone does not establish a bound on the subsequent cleanup wait.

Upstream public API guidance:
- https://curl.se/libcurl/c/curl_global_cleanup.html
- https://curl.se/libcurl/c/CURLOPT_QUICK_EXIT.html
- https://curl.se/libcurl/c/threadsafe.html
- https://curl.se/docs/todo.html

Do not enable QUICK_EXIT to make module shutdown appear fast:
it can leave resolver work behind. Do not disable the threaded
resolver without providing a suitable alternative: a synchronous
resolver with NOSIGNAL enabled cannot enforce DNS lookup timeouts
through libcurl. A c-ares backend is a candidate for bounded
asynchronous resolution, not yet an approved dependency or a
guarantee of compatibility with the Vega network environment,
local DNS/search domains or dynamic module unloading. Verify the
public SDK networking contract, dependency source/license,
cross-architecture builds, cancellation and address-resolution
semantics before selecting it. Do not substitute public DNS servers
for the user's configured resolver or modify system trust.

The host managed-worker results remain valid for cooperative
cancellation but do not cover the resolver cleanup wait. The
production managed-worker migration is blocked on this teardown
constraint and the SDK runtime/module lifetime contract. No new
Vega worker prototype was installed, no DNS failure was induced
on the device, and no production code, credential, trust or live
login gate changed. The previous managed-worker commit's two
GitHub CI workflows completed successfully; the main app remained
running on the emulator.

## Isolated c-ares candidate evaluation — December 3, 2026

This is a host-only experiment to investigate the resolver teardown
constraint, not a dependency change to the Vega app. The official c-ares
release API for tag v1.34.9 reports a non-draft, non-prerelease published
2026-10-20T02:37:54Z. The downloaded release archive matches its published
SHA-256 digest:

- Release: https://github.com/c-ares/c-ares/releases/tag/v1.34.9
- Metadata: https://api.github.com/repos/c-ares/c-ares/releases/tags/v1.34.9
- Source: https://github.com/c-ares/c-ares/releases/download/v1.34.9/c-ares-1.34.9.tar.gz
- SHA-256: 9364b70a12eb59a06830fb488d9357f90100dff0d98b23ea3593a183d43e6f2f
- Extracted LICENSE.md SHA-256: 460f5e768fda3752ca2169a95df062578a10fb126bfd65f3b9b1a1bed2f84807

The release contains the MIT license. Keep copyright and permission
notices if the candidate is ever distributed. The archive digest was
checked against GitHub release metadata; neither its detached signature
nor its SLSA attestation has been independently verified. No claim of
release clearance or full dependency license review is made.

The following host build uses the upstream CMake static library target,
an explicit fresh directory under .vega-local and no package-manager
installation, global install, production build changes or device DNS
configuration changes. Obtain the exact official archive using HTTPS,
then use the script, which checks its fixed digest before extracting.

```bash
bash scripts/build-cares-evaluation.sh \
  .vega-local/cares-evaluation/c-ares-1.34.9.tar.gz \
  .vega-local/cares-evaluation-reproduction-new

# Repeat tests against an already-built isolated prefix:
bash scripts/test-cares-resolver.sh \
  "$PWD/.vega-local/cares-evaluation-reproduction-new/prefix"
```

The test links the actual static candidate archive and checks its runtime
version. It uses documented c-ares socket-state callbacks and
ares_process_fds (no ARES_OPT_EVENT_THREAD). The DNS channel is configured
only for the ephemeral loopback UDP fixture; the temporary hosts file,
search suffix, and DNS server port are explicitly test-only. No real
hostname or configured/public DNS server is queried by the test. The
eight cases cover IPv4, IPv6, dual-stack, search-domain expansion,
hosts-file precedence over DNS, NXDOMAIN, cancellation and destruction
during an unanswered query. The independent fixture checks the expected
queries, including the absence of DNS queries for the hosts-file case.
The last two cases wait for the fixture to observe the query before
signalling the owner, require exactly one callback with the respective
cancel/destruction error and no returned addresses, and require an
empty socket-state callback registry after cleanup. The cancel case
also checks the channel's active-query count. The socket registry is
not an OS-wide descriptor or thread trace.

The initial six-case run passed. During the extension to IPv6 and
dual-stack an incorrect string/tuple comparison caused the fixture to
report an extra error for its expected stalled name. It was corrected;
three subsequent eight-case runs passed (24/24). The six cancellation
and destruction process-completion measurements ranged from 1.1 to
2.9 milliseconds after sending the host control message, well inside
the two-second test bound. These timings include host process exit,
not exclusively native cleanup, and do not predict Vega performance.

Pinned curl 8.23.0's lib/vdns/asyn-ares.c creates channels with
ARES_OPT_SOCK_STATE_CB, not ARES_OPT_EVENT_THREAD, and calls ares_cancel
or destroys channels during cleanup. c-ares 1.34.9's Unix configuration
code (src/lib/ares_sysconfig_files.c) interprets standard DNS/search
and hosts-file sources. Its config_lookup implementation recognizes
DNS and files tokens but ignores other NSS tokens, so it is not a
general replacement for OS NSS modules, mDNS or platform-specific
network selection. Public reference:
- https://curl.se/docs/faq.html
- https://c-ares.org/docs/ares_init_options.html
- https://c-ares.org/docs/ares_process.html
- https://c-ares.org/license.html
- https://developer.amazon.com/docs/vega-native/2.0/api-reference

Next validate the candidate against the actual pinned curl build and
official Vega toolchain in a separate diagnostic target. Test platform
resolver configuration, local addressing, IPv4/IPv6, cancellation and
TLS hostname validation without replacing the user's DNS or requiring
network-admin privileges. The direct host c-ares test does not establish
curl integration, actual Vega network namespace compatibility, dynamic
module teardown or support for mDNS names. The candidate remains out of
production CMake, shipped packages and regular CI dependency setup;
the optional host harness requires the explicit pinned source archive.
The main app and live-login gate are unchanged.

## Vega c-ares cross-build evaluation — December 3, 2026

A separate disposable SDK native project CaresTransportProbe was staged
from the existing generated NativeTransportProbe source/configuration,
without copying its build outputs, installed dependencies or SDK-generated
absolute-path CMake presets. The staging script copies the current
transport primitive and pinned OpenSSL configuration byte-for-byte, and
derives a diagnostic-only Curl.cmake with explicit ENABLE_ARES=ON,
ENABLE_THREADED_RESOLVER=OFF and absolute cross-built c-ares include and
static archive paths. The original shared build files and production
module remain untouched. The extra CMake fragment refuses non-probe
targets. This uses the documented Vega TurboModule cross-build and
upstream c-ares/libcurl CMake configuration rather than a host library.

Reproduce from the repository root with the original generated
NativeTransportProbe and all three existing hash-pinned archives
available. Use fresh diagnostic directories; the staging script refuses
an existing target. Do not copy the candidate package into the main app.

```bash
python3 scripts/stage-vega-cares-evaluation.py
(
  cd .vega-local/CaresTransportProbe
  npm ci --no-audit --no-fund
  npm version 0.0.7 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
```

All three native builds and npm packaging succeeded. In each target's
actual immich_curl-build/CMakeCache.txt, ENABLE_ARES=ON,
ENABLE_THREADED_RESOLVER=OFF, and CARES_INCLUDE_DIR and CARES_LIBRARY
point to that target's private c-ares installation. The generated
curl_config.h defines USE_RESOLV_ARES and leaves USE_RESOLV_THREADED
undefined. LLVM nm confirms Curl_async_ares_destroy in each libcurl
archive, and not Curl_async_thrdd_multi_destroy. The existing strict
verify-no-dso.sh passed all three modules (dladdr address introspection
is still reported). Neither private loader APIs nor alternate DNS
servers are introduced. The diagnostic runtime version scenario
requires curl 8.23.0, c-ares 1.34.9 and CURL_VERSION_ASYNCHDNS.

Prepare the separate consumer using the already built diagnostic
archive; the fixture certificates are temporary and belong only in the
diagnostic app. Fresh directories are required.

```bash
vega project generate --template helloWorld --name CaresNetworkProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresNetworkProbe
python3 tests/vega_https_probe_server.py prepare .vega-local/cares-vega-tls
python3 scripts/stage-vega-cares-evaluation.py --consumer
(
  cd .vega-local/CaresNetworkProbe
  mkdir -p assets
  cp ../cares-vega-tls/transport-probe-ca.pem assets/
  cp ../cares-vega-tls/transport-probe-wrong-ca.pem assets/
  cp ../ImmichVegaTV/assets/immich-public-ca.pem assets/
  python3 ../../scripts/stage-public-ca.py assets/immich-public-ca.pem
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.7.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release
)
python3 tests/run_cares_vega_probe.py .vega-local/cares-vega-matrix-new
```

The consumer generator extends the existing 45-case matrix with the
native resolver version and two anonymous curl.se HTTPS controls
(public trust success, unrelated trust failure). SDK typechecking and
all three consumer release builds succeeded. The preflight required a
single simulated TV, absent diagnostic installation, unused reverse
mappings, strict VPT validation, the distinct diagnostic component,
byte-identical native module members and the three expected certificate
assets (including pinned public CA), with no production transport
library or private-key assets. All three package checks passed.

Runtime attempt: the CLI reported installation and launch success, and
the diagnostic PID 546425 generated surface mounting and rendering logs.
However, LCM never confirmed VISIBLE within the required window. The
test stopped before input or any HTTPS request. The fixture log contains
only READY. No runtime version, DNS, HTTP or cancellation assertion is
claimed for the candidate. The harness removed its probe, fixture and
all three reverse mappings and reinstalled the unchanged main app.
Post-cleanup, the main app also failed to remain in a confirmed visible
state: ordinary CLI launch and documented orpheus warm route produced
a transient READY state while the system launcher remained VISIBLE.
This does not establish a candidate-native crash or a DNS failure.
Do not relax the visibility guard or alter the emulator system to
force a pass. Resolve the emulator foreground issue before retrying.

Raw build and run logs are local under .vega-local/. The c-ares source
signature/attestation, Vega resolver configuration, actual runtime
network matrix, DNS cancellation, mDNS compatibility and dynamic
module teardown are still open. The production library and binary
remain unchanged; the live-login restriction remains in place.

### Runtime retry after regular virtual device restart — December 3, 2026

Both GitHub CI workflows for f8d911f completed successfully. The VVD
was stopped at the beginning of the next session. The official SDK
2.0.15159 CLI command vega virtual-device start --timeout 90 booted
the existing instance successfully (no reset, reinstall or system
configuration change). The unchanged main component was confirmed
VISIBLE before retrying the isolated diagnostic. Both fixture server
certificates were checked for at least 600 seconds of remaining validity.

The already-built CaresNetworkProbe packages were reused unchanged:

```bash
python3 tests/run_cares_vega_probe.py .vega-local/cares-vega-matrix-restart
```

All three architecture preflight validations, package identity checks,
native module comparisons and certificate checks passed again. The
ARM64 VVD diagnostic PID 3834 reported CARES_TRANSPORT_MATRIX,
MATRIX ALL PASS 48 at device log time 13:01:17.352639. This includes
the explicit curl 8.23.0 / c-ares 1.34.9 / ASYNCHDNS runtime check,
the original 45 HTTPS safety checks, and both anonymous public HTTPS
controls. The independent loopback fixture recorded exactly 40
expected HTTP requests including 30 redirect responses, no requests
to redirect sinks and no cookies. Host harness exit code was zero.
The test did not require a change to the emulator's resolver, system
trust, native production module or main application.

The diagnostic was uninstalled, all three owned reverse mappings
removed and fixture/logstream stopped. The unchanged main component
was reinstalled and confirmed running and VISIBLE (PID 4508).
The prior visibility failure was not reproduced after the regular
boot; its underlying cause is not established.

The result establishes a working c-ares-backed HTTPS diagnostic on
the simulated ARM64 Vega runtime, including public hostname
resolution sufficient for the anonymous HTTPS controls. It does NOT
measure an outstanding DNS lookup's cancellation or module teardown,
nor verify actual local DNS/search domains, mDNS, DNS failure cases,
all physical-device network configurations or IPv6 connectivity on
Vega. The slow-request cancellation in the matrix is an HTTP response
test, not DNS cancellation. The host-only c-ares resolver experiments
remain separate evidence. For a next isolated DNS cancellation
experiment, evaluate a diagnostic-only loopback resolver override
through documented APIs and supported development networking; do not
alter the system resolver or direct real-user hostnames/credentials
to a test server. Production adoption remains blocked on resolver
compatibility and safe worker lifetime. No production dependency or
live-login gate changed.

## Actual c-ares TCP DNS background cancellation — December 3, 2026

The public Vega development reverse socket mapping supports TCP, not
UDP. Use the documented c-ares ARES_FLAG_USEVC mode in an isolated
diagnostic instead of changing the device or host system resolver.
The initial candidate port 18789 was occupied by an unrelated host
service; it was not stopped or modified. Port 18790 was confirmed
unused. The fixture accepts only two fixed synthetic names under
.invalid, is bound to host loopback, and never forwards DNS queries.
The c-ares channel sets its explicit loopback server before requesting
either name. ARES_FLAG_NOSEARCH prevents search suffix expansion.
No HTTP or real credential is involved.

Public API references:
- https://c-ares.org/docs/ares_init_options.html
- https://c-ares.org/docs/ares_set_servers_csv.html
- https://c-ares.org/docs/ares_process_fds.html
- https://developer.amazon.com/docs/vega/2.0/cli-tools

The native helper uses public socket state and processing callbacks,
a 25 ms poll interval, one attempt, 12-second DNS timeout, and a
10-second diagnostic watchdog. It does not enable the c-ares event
thread. It requires exactly one cancellation callback with
ARES_ECANCELLED, zero returned addresses and zero active queries,
then destroys the channel and requires an empty socket registry.
The recovery request uses a fresh channel, exactly one successful
IPv4 loopback result and the same cleanup checks. The host fixture
independently requires the stalled TCP connection to close within
five seconds and a subsequent exact recovery query. Neither a DNS
timeout nor the generic diagnostic worker's cancellation envelope
can be mistaken for successful resolver cleanup.

The exact helper can be exercised against the already built pinned
host static archive (ensure no listener on port 18790):
```bash
bash scripts/test-cares-dns-tcp.sh "$PWD/.vega-local/cares-evaluation/host-prefix"
```
Both the initial smoke test and the tracked reproduction passed
(peer EOF after 0.026 and 0.032 seconds respectively). These include
host control and poll latency, not exclusive resolver cleanup time.

Build a new disposable SDK module from the previously staged
CaresTransportProbe 0.0.7 source/configuration. The staging script
refuses an existing target and verifies the pinned c-ares archive.
It retains the existing HTTP safety matrix project and package
unmodified, and adds only two fixed diagnostic resolver scenarios to
the new project. No production transport file is modified.

```bash
python3 scripts/stage-vega-dns-probe.py
(
  cd .vega-local/CaresDnsTransportProbe
  npm ci --no-audit --no-fund
  npm version 0.0.8 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresDnsProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresDnsProbe
(
  cd .vega-local/CaresDnsProbe
  cp ../../tests/NativeDnsCancelProbe.tsx NativeModuleCheck.tsx
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.8.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release
)
python3 tests/run_cares_vega_probe.py .vega-local/cares-dns-background-new --dns
```

All three native builds, the strict dynamic-loader-import check,
SDK typechecking, all three consumer builds and VPT preflight
validations passed. Package extraction verified exact diagnostic
identity, byte-identical embedded modules and no certificate or
private-key assets. Four new verifier unit tests, 13 existing
related Python verifier tests and all 66 TypeScript tests passed.
The new verifier tests are included in CI.

The runtime diagnostic requires the exact curl/c-ares version check
first. The independent TCP DNS fixture observes the unanswered query,
triggering the normal launcher transition. The harness requires the
same LCM PID to become NOT_VISIBLE, the peer closure marker and
continued invisibility before issuing the warm return route. The
ordered JS log is checked without allowing a generic failure marker
to satisfy the test. The actual ARM64 VVD run exited zero:
PID 8634, VERSION PASS and DNS STARTED at 13:10:54.473,
CANCEL ACCEPTED background at 13:10:55.317529,
DNS CANCELLED AND DESTROYED at 13:10:55.366284,
ALL PASS at 13:10:57.343770 (device log timestamps).
The fixture recorded one stalled query, peer EOF after
0.862167792 seconds from the query marker and one recovery lookup.
The roughly 49 ms between JS cancellation acceptance and completion
messages is app-side observation, not an instrumented native
cancellation latency. The fixture EOF marker includes reverse relay
and lifecycle latency. The normal main app was restored and confirmed
VISIBLE (PID 9330). The diagnostic was removed; its mapping, fixture
listener and log stream were absent.

Limitations: this tests the actual c-ares channel directly in a
diagnostic native worker, with DNS-over-TCP forced for the development
fixture. It is not a test of libcurl's DNS cancellation through its
own asynchronous resolver integration or default UDP DNS. The
existing 48-case HTTPS matrix separately verifies the integrated
candidate under normal network configuration. The diagnostic uses
the existing detached worker/Promise mechanism, not the experimental
owned-worker design, and does not demonstrate SDK module unload or
global resolver cleanup. The empty socket-state registry is not an
OS-wide descriptor/thread trace. Platform-specific resolver selection,
mDNS and physical hardware remain unverified. Do not infer production
readiness or use a fixed DNS override in the main app. No production
dependency, system DNS, trust policy or live-login gate changed.

## Integrated libcurl UDP DNS cancellation — December 3, 2026

The public curl CURLOPT_DNS_SERVERS option can select a resolver for
an individual request, but does not provide a public force-TCP switch
for its internal c-ares channel. The documented Vega TCP reverse
mapping cannot forward UDP. Rather than patching libcurl's internals,
changing the system resolver, or directing traffic to a public DNS
service, the disposable CurlDnsProbe helper binds an ephemeral UDP
socket on loopback inside the diagnostic process. Its separate
fixture thread accepts only a fixed A question for the synthetic
stall.lab.invalid. or immich.lab.invalid. name, never forwards a
query, and is joined before the result is reported. The diagnostic
uses CURLOPT_DNS_SERVERS with that loopback port and rejects every
actual connection using CURLOPT_OPENSOCKETFUNCTION. It sends no
HTTP request, key, or TLS traffic; no trust-verification option is
disabled. No port mappings or real DNS names are needed.

Public interfaces used:
- https://curl.se/libcurl/c/CURLOPT_DNS_SERVERS.html
- https://curl.se/libcurl/c/curl_multi_remove_handle.html
- https://curl.se/libcurl/c/curl_multi_poll.html
- https://curl.se/libcurl/c/libcurl-multi.html
- https://developer.amazon.com/docs/vega/latest/vda-tools

A host comparison builds the exact pinned curl 8.23.0 archive
against the previously isolated static c-ares 1.34.9 host prefix,
using the existing host OpenSSL 3.6.2 installation. This is not
the Vega OpenSSL build or an installation of a new host dependency.

```bash
base="$PWD/.vega-local/cares-evaluation"
# Fresh host evaluation directory only.
test ! -e "$base/curl-host-dns"
mkdir "$base/curl-host-dns"
printf '%s  %s\n' 8dadd7d2536a314f982ad05a651b713f426bf7d02cc2c76cffb9796f2218e6c5 \
  .vega-local/transport-upstream/curl-8.23.0.tar.xz | shasum -a 256 -c
tar -xf .vega-local/transport-upstream/curl-8.23.0.tar.xz -C "$base/curl-host-dns"
cmake -S "$base/curl-host-dns/curl-8.23.0" -B "$base/curl-host-dns/build" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$base/curl-host-dns/prefix" \
  -DBUILD_CURL_EXE=OFF -DBUILD_SHARED_LIBS=OFF -DBUILD_STATIC_LIBS=ON -DBUILD_TESTING=OFF \
  -DBUILD_LIBCURL_DOCS=OFF -DBUILD_MISC_DOCS=OFF \
  -DENABLE_ARES=ON -DENABLE_THREADED_RESOLVER=OFF -DCARES_USE_STATIC_LIBS=ON \
  "-DCARES_INCLUDE_DIR=$base/host-prefix/include" "-DCARES_LIBRARY=$base/host-prefix/lib/libcares.a" \
  -DCURL_USE_OPENSSL=ON -DOPENSSL_ROOT_DIR=/opt/homebrew/opt/openssl@3 \
  -DCURL_USE_LIBPSL=OFF -DUSE_LIBIDN2=OFF -DCURL_ZLIB=OFF -DCURL_BROTLI=OFF -DCURL_ZSTD=OFF \
  -DUSE_NGHTTP2=OFF -DCURL_USE_LIBSSH2=OFF -DCURL_USE_LIBSSH=OFF \
  -DCURL_DISABLE_PROXY=ON -DCURL_DISABLE_NETRC=ON -DCURL_DISABLE_COOKIES=ON
cmake --build "$base/curl-host-dns/build" --parallel 4
cmake --install "$base/curl-host-dns/build"
bash scripts/test-cares-curl-dns.sh "$base/curl-host-dns/prefix" "$base/host-prefix" /opt/homebrew/opt/openssl@3
```

The initial easy-interface test failed: its expected immediate
callback cancellation did not occur, and the fixture observed a
repeated stalled query. Enhanced diagnostics returned curl code 28
(timeout), two received queries before the first fixture version
stopped on a duplicate, and 8000 ms elapsed. A dedicated baseline
then permitted bounded repeated questions for the same stalled
name, never answered them, and reported curl=28, progress_aborts=0,
queries=3 and elapsed_ms=8005. This demonstrates that the existing
progress-callback approach did not promptly cancel this real DNS
lookup in the tested host configuration. The baseline is an
observation, not a requirement that every environment time out.

The alternative uses the public libcurl multi interface, owned by
the driving thread. It checks the atomic fixture cancellation flag
around curl_multi_poll (25 ms maximum requested wait), removes the
active easy handle outside callbacks, then cleans the easy and
multi handles. The fixture marks cancellation only after observing
the actual unanswered DNS question. The test requires active removal,
one observed question, zero replies and zero connection attempts,
not a timeout or a manufactured CURLE_ABORTED_BY_CALLBACK result.
A fresh request receives a positive DNS answer and must deliver
127.0.0.1:443 to the socket-open callback, which deliberately
refuses the connection. Expected recovery code is CURLE_COULDNT_CONNECT,
not successful HTTPS. Three host cancel/recovery pairs passed,
with 27, 26 and 26 ms between the fixture's query observation and
completion of the cancellation path including fixture joining.

Use a separate generated Vega project from the preceding staged
CaresDnsTransportProbe 0.0.8. The first easy-only diagnostic version
0.0.9 was built for all three architectures but not installed;
the final tested multi diagnostic version is 0.0.10. Preserve the
earlier archives. To reproduce the final source in a fresh directory:

```bash
python3 scripts/stage-vega-curl-dns-probe.py
(
  cd .vega-local/CaresCurlDnsTransportProbe
  npm ci --no-audit --no-fund
  npm version 0.0.10 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresCurlDnsProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresCurlDnsProbe
(
  cd .vega-local/CaresCurlDnsProbe
  cp ../../tests/NativeCurlDnsProbe.tsx NativeModuleCheck.tsx
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.10.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release
)
python3 tests/run_cares_vega_probe.py .vega-local/cares-curl-dns-multi-new --curl-dns
```

All three final native and consumer release builds passed, including
the strict loader-import check, SDK typecheck, VPT validation,
distinct package identity, exact embedded native library comparison,
and absence of certificate/key assets. ARM64 VVD PID 14428 reported
STARTED at 13:23:16.262188, PASS 1 26ms, PASS 2 51ms, PASS 3 25ms,
and ALL PASS 3 at 13:23:16.423299. The driver exited zero, with the
same visible probe PID throughout. Each reported value includes
per-request cleanup and fixture join; it is not an exclusive DNS
socket cleanup measurement. The test owns its local fixture thread
and UDP socket but does not independently trace OS descriptors or
all c-ares global state. The separate probe was uninstalled, the
scoped log stream stopped and unchanged main app restored and
confirmed VISIBLE (PID 14972). No mapping was needed or created.
All 18 related Python verifier cases and 66 TypeScript cases passed.
The added log verifier runs through the existing CI test file.

This result demonstrates actual integrated c-ares/libcurl UDP DNS
cancellation via the multi interface on the ARM64 simulated device,
and a controlled resolution after cancellation. Unlike the prior
TCP fixture, the UDP fixture is in the same process, and the
cancellation is initiated by the fixture rather than app background.
No claim of a successful HTTPS response is made for this test.
The previous 48-case HTTPS matrix separately covers the existing
easy-based candidate. A production migration still requires a
multi-driven HTTPS implementation to pass that security matrix,
host/target cancellation and failure-path tests, actual background
and managed-worker shutdown tests. The SDK module destruction
contract, platform DNS/mDNS compatibility, real Immich server,
hardware and licensing gates remain open. No production transport
code or dependency, trust policy, live-login gate or system resolver
has changed.

## Multi-driven HTTPS candidate and safety regression — December 3, 2026

The previous DNS cancellation experiments motivate a diagnostic-only
multi-driven HTTPS implementation. The generator scripts/stage-multi-https.py
copies the tracked HttpsTransport.h and derives HttpsTransport.cpp from
the production file with exactly two substitutions: inclusion of
MultiTransfer.h and replacement of curl_easy_perform with the candidate
transfer driver and explicit cancellation/setup-result checks. The
staging tests reconstruct the original source byte-for-byte, require
unique replacement anchors, and reject existing output directories.
The production source and package remain untouched.

The candidate creates a fresh multi handle for each request and drives
the easy handle from its owning worker. It checks the atomic stop flag
before and after curl_multi_perform and requests at most 25 ms wait in
curl_multi_poll. It reads a matching completion message, removes the
easy handle outside callbacks, then cleans the multi handle. A detached
easy handle retains its response metadata for the unchanged HTTPS result
validation. Setup, drive, removal or cleanup failure is not accepted
as a successful response. No shared handle, cookie engine, redirect
following, relaxed trust setting or DNS override is introduced. Public
API references:
https://curl.se/libcurl/c/curl_multi_remove_handle.html
https://curl.se/libcurl/c/curl_multi_cleanup.html
https://curl.se/libcurl/c/curl_multi_poll.html

Host tests (the static-prefix variant uses the previously built pinned
curl 8.23.0 and c-ares 1.34.9 archives, with the local OpenSSL 3.6.2):
```bash
PKG_CONFIG_PATH=/opt/homebrew/opt/curl/lib/pkgconfig bash scripts/test-multi-https.sh
base="$PWD/.vega-local/cares-evaluation"
bash scripts/test-multi-https.sh "$base/curl-host-dns/prefix" "$base/host-prefix" /opt/homebrew/opt/openssl@3
```
An initial host run with the default macOS libcurl 8.7.1 failed the
positive IP-address certificate control; this is not counted as a pass
and the underlying cause was not independently isolated. An initial
ad-hoc static-link command also failed because zsh did not split the
library flags; the tracked bash harness resolves that issue. With
Homebrew libcurl 8.23.0, both the original and new HTTPS primitives
passed all 46 tests. With the pinned static curl/c-ares build, the
candidate passed all 46 tests repeatedly. The extended harness also
runs the existing managed-worker partial-response cancel and shutdown
controls; both variants passed, with all four independent server-side
peer closure measurements approximately 26 ms. These are host-only
measurements and include scheduling and fixture observation. The
managed-worker prototype is not a TurboModule destructor test and can
mask a late native result after cancellation. The new stage verifier
and portable host regression are included in GitHub CI.

Build from the existing isolated CaresTransportProbe 0.0.7 project
and verified source archives. Use fresh diagnostic directories:
```bash
python3 scripts/stage-multi-https.py
(
  cd .vega-local/CaresMultiTransportProbe
  npm ci --no-audit --no-fund
  npm version 0.0.11 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresMultiNetworkProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresMultiNetworkProbe
python3 tests/vega_https_probe_server.py prepare .vega-local/cares-multi-tls
python3 scripts/stage-vega-cares-evaluation.py --multi-consumer
(
  cd .vega-local/CaresMultiNetworkProbe
  mkdir -p assets
  cp ../cares-multi-tls/transport-probe-{ca,wrong-ca}.pem assets/
  cp ../ImmichVegaTV/assets/immich-public-ca.pem assets/
  python3 ../../scripts/stage-public-ca.py assets/immich-public-ca.pem
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.11.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release
)
python3 tests/run_cares_vega_probe.py .vega-local/cares-multi-https-new --multi-https
```

All three native builds, the strict dynamic-loader-import check,
SDK typechecking, all three consumer builds and VPT preflight
validations passed. The new matrix source was byte-identical to
the previous 48-case c-ares consumer. Preflight checked package
identity, native library bytes and the three expected certificate
assets, including the pinned public CA, without private-key assets.
ARM64 VVD PID 18757 reported MATRIX ALL PASS 48 at device log time
13:32:11.715963. The independent loopback fixture observed all 40
expected HTTP requests including 30 redirect responses, no requests
to redirect sinks and no cookies. The harness exited zero. All 21
related Python verifier cases and 66 TypeScript cases passed.
The unchanged main app was restored and confirmed VISIBLE (PID 19367);
the probe was uninstalled, all three owned reverse mappings removed
and fixture/logstream stopped.

Limitations: this is an isolated candidate using c-ares and the
existing diagnostic detached worker/Promise bridge. The 25 ms poll
request is not a guarantee of total cancellation or teardown latency.
The separate UDP DNS experiment tested the multi interface directly;
the full HTTPS matrix does not repeat the outstanding DNS cancellation
with this new helper. Cleanup failure branches need independent fault
tests; the actual background transition during DNS or partial HTTPS,
managed-worker lifecycle on Vega, runtime module unloading and
platform DNS/mDNS compatibility remain open. No production transport
or dependency, live-login gate, system resolver or trust policy was
changed. The previous commit b85c568 had both CI workflows green.

### Linux CI fixture regression

Both GitHub Actions runs for 007779a passed the 46-case host
HTTPS matrix but failed the subsequent managed-worker partial-response
fixture on Python 3.14/Linux. The TLS read raised BrokenPipeError
(errno EPIPE) rather than EOF, reset or SSLEOFError, so the handler
did not publish its terminal-connection event and the verifier
timed out waiting for it. This is a fixture portability problem;
the original failed CI results remain part of the record.

The shared fixture now classifies that specific terminal socket
condition alongside the already handled EOF/reset cases. It does
not accept arbitrary OSError or TLS protocol failures, unexpected
bytes or timeouts. EPIPE is evidence that the connection is unusable,
not proof of a clean TLS shutdown. Exact client cancellation and
recovery assertions, event counts and the five-second observation
bound are unchanged. Four new unit tests cover terminal and
non-terminal/error outcomes. No production transport code or
candidate transfer driver was changed. The Mac host regressions
and pinned static-candidate regressions were repeated before pushing.

## Owned worker lifecycle with the multi HTTPS candidate — December 3, 2026

After correcting the Linux fixture regression (both Actions runs for
d3f55bd succeeded), the host-only WorkerPrototype was extracted
unchanged into tests/cares-vega/ManagedWorker.h. The host tests now
compile this same class. The isolated ManagedProbe SDK module uses
the previously tested multi HTTPS implementation and pinned c-ares
backend. Its generated interface exposes only synchronous string
and boolean control operations; the worker does not hold a JS
Promise, JS handle or runtime callback. The owner serializes
control calls separately from the worker mailbox. Only two fixed
synthetic requests are accepted. Explicit destruction cancels and
joins the owned worker and discards unconsumed results. A weak
reference to a task capture must expire before success is reported.
Polling a ready result joins the worker before consuming it; this
is not a guaranteed nonblocking production interface.

Reproduce in fresh diagnostic directories with the verified
source archives and the prior CaresMultiTransportProbe project:
```bash
python3 scripts/stage-vega-managed-probe.py
(
  cd .vega-local/CaresManagedTransportProbe
  npm ci --no-audit --no-fund
  npm run kepler-codegen
  cp ../../tests/cares-vega/ManagedProbe.h kepler/turbo-modules/ImmichTransportProbe.h
  cp ../../tests/cares-vega/ManagedProbe.cpp kepler/turbo-modules/ImmichTransportProbe.cpp
  cp ../../tests/cares-vega/ManagedWorker.h kepler/turbo-modules/
  npm version 0.0.12 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresManagedProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedProbe
python3 tests/vega_https_probe_server.py prepare .vega-local/cares-managed-tls
(
  cd .vega-local/CaresManagedProbe
  mkdir -p assets
  cp ../cares-managed-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedWorkerProbe.tsx NativeModuleCheck.tsx
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.12.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release
)
python3 tests/run_native_lifecycle_probe.py .vega-local/cares-managed-background-new --managed
```

All three native builds, the dynamic-loader-import check and SDK
typecheck succeeded. The first consumer build and retry with
--reset-cache failed Metro resolution of react/jsx-runtime even
though the file existed and was byte-identical to the previous
successful consumer. Watchman reported 51 recrawls. The documented
Metro resolver.useWatchman setting was changed to false only in the
disposable CaresManagedProbe/metro.config.js (const config =
{resolver: {useWatchman: false}};), and the build was repeated
with npm run build:release -- --reset-cache. All three release
packages then built successfully. No React package was patched,
no global Watchman watch was removed, and the main consumer
configuration was untouched.

The existing lifecycle runner gained a separate --managed mode,
requiring an exact diagnostic package identity, all three VPT
validations, byte-identical embedded candidate modules, one isolated
fixture certificate and no private-key or production module assets.
The host fixture initiates the launcher transition only after a
successful TLS connection and partial response write. Peer closure
must be observed while the same process is still NOT_VISIBLE,
before requesting the warm return. The app asserts single-slot
admission and wrong-ID rejection, explicit owned-worker destruction,
release of a task capture, stale result rejection, and an exact
successful version response from a fresh worker after foreground.

ARM64 VVD PID 4520 reported REQUEST STARTED at 13:48:39.345442,
WORKER DESTROYED background 28ms at 13:48:40.179696, and ALL PASS
at 13:48:42.027441. The independent fixture sent 1024 of 65536
declared bytes, recorded connection closure after 0.817490333 s
from the partial write, and observed one subsequent recovery
request without cookies. The 28 ms measures the synchronous
worker object's destruction/join path, not a general bound on
module teardown or all DNS/OS scheduling. Harness exit code was
zero; main app PID 5268 was restored and confirmed VISIBLE.
The diagnostic package, owned reverse mapping and test processes
were removed. The six native host worker cases, both host HTTPS
controls, both 46-case host multi matrix variants, the related
Python verifier tests, and all 66 TypeScript cases passed.

Limitations: explicit worker-object destruction within a live
TurboModule is not proof of actual SDK module unloading or native
global cleanup. The probe tests partial HTTPS over loopback, not
an outstanding DNS lookup during owned-worker destruction. The
synchronous test shutdown intentionally measures blocking time on
the owner; the observed 28 ms is not a guaranteed maximum or an
approval of a synchronous production JS teardown API. Production
session/queue integration, platform resolver compatibility,
real-server/hardware tests and distribution review remain open.
No production transport, credentials, trust policy or live-login
gate was changed.

### Owned worker with pending c-ares UDP resolution — host control

The pinned host DNS test script now also compiles
`managed-dns-host-runner.cpp`. Its test-only adapter
`ManagedDnsTransfer.h` combines the existing loopback UDP DNS fixture,
the exact MultiTransfer driver and the same WorkerPrototype used by
the Vega owned-worker diagnostic. Unlike the preceding DNS probe,
the fixture does not initiate cancellation: the owner observes one
unanswered DNS query, checks that the worker has no completed result,
then destroys the worker. After joining, it verifies the actual
transfer cancellation code, no connection attempt, no DNS reply and
expiration of the captured object. A fresh worker must resolve the
other fixture name, with one validated connection attempt deliberately
refused by the socket hook. No real hostname, HTTPS endpoint or
credential is contacted.

The existing pinned test invocation documented above was repeated
twice on the M4 Mac. Both runs passed the easy baseline, three prior
multi DNS cases and three new destruction/recovery cycles. Final
destruction measurements were 23, 21 and 22 ms (previous run:
21, 20 and 21 ms). The 1000 ms test threshold is a diagnostic
assertion, not a platform guarantee. The easy baseline timed out
at about eight seconds; the final multi controls took 26–28 ms.
The linker reported duplicate library arguments, not a build failure.

This is host evidence only; it is not the missing Vega background
DNS worker test or proof of SDK module unloading. No production
transport, system resolver, trust policy or live-login gate changed.

### Owned pending DNS worker — separate Vega lifecycle probe

The diagnostic consumer now has an isolated DNS mode using exactly the
host-tested ManagedDnsTransfer adapter, pinned resolver, MultiTransfer
driver and WorkerPrototype. The native owner keeps its loopback UDP
fixture and observations alive until the worker has joined. No host
port mapping, TLS CA asset, real DNS server, real HTTPS connection or
credentials are needed. The native owner checks that one DNS question
has arrived without an answer or completed worker result, and checks
again immediately before destruction during the actual background
event. After joining, it verifies the multi cancellation code, absence
of a connection attempt or DNS reply, expiration of the captured
object, and rejection of stale/wrong IDs. A new worker must resolve the
other fixture name and reach the deliberately refusing socket hook.

The runner requires an exact diagnostic package ID, VPT validation
and byte-identical native module for each architecture, no certificate
or private key assets and a sole simulated TV. It drives the background
transition only after the pending-query log, requires the same PID
and NOT_VISIBLE state with a destruction log before the warm return,
then requires VISIBLE with the same PID and the exact recovery logs.
The log verifier has positive and negative regression tests in CI.

Reproduce from the previously verified 0.0.12 diagnostic:
```bash
python3 scripts/stage-vega-managed-dns-probe.py
(
  cd .vega-local/CaresManagedDnsTransportProbe
  npm ci --no-audit --no-fund
  npm run kepler-codegen
  cp ../../tests/cares-vega/ManagedDnsProbe.h kepler/turbo-modules/ImmichTransportProbe.h
  cp ../../tests/cares-vega/ManagedDnsProbe.cpp kepler/turbo-modules/ImmichTransportProbe.cpp
  cp ../../tests/cares-vega/{ManagedWorker,ManagedDnsTransfer,CurlDnsProbe}.h kepler/turbo-modules/
  npm version 0.0.13 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresManagedDnsProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedDnsProbe
(
  cd .vega-local/CaresManagedDnsProbe
  cp ../../tests/NativeManagedDnsProbe.tsx NativeModuleCheck.tsx
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in the prior HTTPS probe.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.13.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_cares_vega_probe.py .vega-local/cares-managed-dns-background-new --managed-dns
```

All three native release builds and the dynamic-loader-import check
passed; the existing SDK libunwind dladdr introspection import is
reported separately. All 66 TypeScript cases and the new log-verifier
and related regression tests passed locally.

The generated consumer passed SDK typechecking, all three release
package builds and VPT package/module/asset verification. Its Metro
configuration uses the documented useWatchman=false setting only
in the disposable diagnostic consumer. The ARM64 VVD run succeeded:
PID 16673 reported DNS QUERY PENDING at 14:18:45.604222,
DNS WORKER DESTROYED background 7ms at 14:18:46.703103, and
ALL PASS at 14:18:48.457342. The runner independently confirmed
NOT_VISIBLE and then VISIBLE with the same PID. It observed the
destruction log before initiating warm return. The 7 ms measures
the worker destruction/join, not the additional fixture shutdown,
total transition latency or a hardware performance guarantee.
There was no external UDP observer; the in-process fixture checked
query/reply counts and the transfer checked cancellation and socket
attempts. Exit code was zero; the diagnostic was uninstalled, and
the main app PID 17397 was restored and confirmed VISIBLE.

This establishes the combined owned-worker/multi/c-ares cancellation
path on the simulated TV, not SDK module unloading, platform resolver
compatibility or real-server/hardware readiness. The production
transport, trust policy and live-login gate are unchanged.

### Owned session and worker integration — host candidate

The separate test-only ManagedSession candidate now composes the existing
native Session policy with the tested WorkerPrototype and multi HTTPS
driver. It is not yet a production TurboModule. Owner calls are serialized;
the worker holds only the admitted job and a transport callable, not a
JavaScript runtime object or SDK Promise. Session cancellation sets the
actual transfer's cancellation flag. The owner joins before releasing the
job and accepting another request; close and shutdown first invalidate
the session and cancel the job, then synchronously join and discard its
result. Shutdown permanently closes the owner.

The polling interface checks both session token and request ID. IDs must
use the existing JS adapter's canonical immich-N format, strictly
increasing within a session, to reject a reused/stale request ID without
an unbounded history. A new session may reuse an ID but the previous
token cannot consume or cancel that request. This is a candidate interface
decision, not a change to the current production API. An exception while
copying the task after admission rolls back the admission; task exceptions
are converted to sanitized setup errors. No new origin or endpoint
permissions are added. Existing Session origin, credential, allowlist
and response-size policy is reused without modification.

The existing test-multi-https.sh now also compiles and runs the session
candidate and reuses the independent partial HTTPS fixture with the
actual allowed /api/albums and /api/server/version endpoints. The only
test trust override is an injected transport callable using a generated
loopback fixture certificate and synthetic key. The production CA
path, transport, TLS policy and live-login gate are unchanged.

Both the regular host and pinned c-ares/libcurl host runs passed the
46-case HTTPS matrix, two original worker TLS cases, five new session
unit scenarios and two new session TLS cases. The new TLS tests verify
close/reopen and permanent shutdown during an incomplete authenticated
response. The independent peer observed termination in approximately
26 ms in each final session run. That observation is not a join-time
measurement, hard deadline or real-device performance claim. The pinned
linker emitted the previously observed duplicate-library warnings but
both builds and tests completed with exit code zero.

Next: validate the same session owner in a separate Vega TurboModule
with a Promise-free control interface, including real app background
events, then validate the JS queue adapter and module lifecycle.
Synchronous join is still an evaluation choice, not a proven general
production lifecycle contract. No production login or real-server
validation was performed.

### Owned session lifecycle — separate Vega TurboModule

The disposable ManagedSessionProbe composes the unchanged host-tested
ManagedSession candidate, the actual Session policy, the tested multi
HTTPS driver and pinned c-ares/libcurl dependencies. SDK codegen
generates synchronous control methods. The worker never owns an SDK
Promise or runtime object. The probe opens only a fixed loopback
origin with a synthetic credential and GET requests; the injected
transport checks the origin, credential and two allowed test paths
before using its isolated fixture CA. The production CA and
authentication configuration are not modified.

The probe checks invalid endpoint and token rejection, single-slot
admission and a pending response before closing the session on the
actual background event. It then verifies invalidation of the old
token and request. After a same-PID warm return it opens a fresh
session, reuses immich-1 and confirms the old token cannot take,
cancel or close the new request. The exact recovery response and
reused-ID rejection are required. The independent host fixture
observes the authenticated partial response and peer closure before
warm return, then verifies one successful authenticated recovery
request without cookies. The extended harness also checks the
background session-close log and the actual LCM state before return.

Reproduce from the previously verified 0.0.12 module:
```bash
python3 scripts/stage-vega-managed-session-probe.py
(
  cd .vega-local/CaresManagedSessionTransportProbe
  npm ci --no-audit --no-fund
  npm run kepler-codegen
  cp ../../tests/cares-vega/ManagedSessionProbe.h kepler/turbo-modules/ImmichTransportProbe.h
  cp ../../tests/cares-vega/ManagedSessionProbe.cpp kepler/turbo-modules/ImmichTransportProbe.cpp
  cp ../../tests/cares-vega/{ManagedWorker,ManagedSession}.h kepler/turbo-modules/
  npm version 0.0.14 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresManagedSessionProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedSessionProbe
python3 tests/vega_https_probe_server.py prepare .vega-local/cares-managed-session-tls
(
  cd .vega-local/CaresManagedSessionProbe
  mkdir -p assets
  cp ../cares-managed-session-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedSessionProbe.tsx NativeModuleCheck.tsx
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in the previous probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.14.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_native_lifecycle_probe.py .vega-local/cares-managed-session-background-new --managed-session
```

All seven lifecycle verifier tests, two DNS verifier tests, five
response-fixture tests and 66 TypeScript regressions passed locally.

The native release build, SDK typecheck, all three consumer builds,
VPT package validation and module/isolated CA identity checks passed.
The dynamic-loader import check passed for all three architectures
(with the SDK's dladdr introspection import reported separately).
The ARM64 VVD run succeeded: PID 26386 reported REQUEST STARTED
at 14:42:03.636428, SESSION CLOSED background 9ms at
14:42:04.426414 and ALL PASS at 14:42:06.294650. The harness
confirmed the same PID NOT_VISIBLE and then VISIBLE, with the
closure log and independent peer end observed before warm return.
The local fixture sent 1024 of 65536 declared bytes and observed
peer closure 0.784 seconds after the partial write; one recovery
request followed with the synthetic credential and no cookies.
Exit code was zero; the diagnostic was uninstalled and the main
app PID 27102 was restored and confirmed VISIBLE.

The 9 ms measures synchronous session close in this particular
simulation, not a hardware guarantee or SDK module-unload proof.
No production module, live-login gate, system resolver or trust
policy changed. The disposable consumer uses the documented Metro
useWatchman=false setting. Next: test a JS queue adapter with the
Promise-free start/take/cancel/close contract, before integrating
this candidate in the actual app.

### Promise-free native session / JavaScript queue adapter

The new createManagedSession adapter in src/immich/managedSession.ts
is an evaluation candidate, not wired to the main app. It reuses the
existing native transport validation, bounded priority request queue,
response envelope and ImmichClient. The proposed synchronous native
control contract is openSession, startRequest, takeRequest, cancel
and closeSession. Start returns "none" only on admission; polling
returns "pending" or "done:" followed by the existing JSON envelope.
The terminal prefix distinguishes completed requests from an uncertain
native slot. Only terminal consumption permits a new queued request;
the existing transport validates the response content and size.

Cancellation forwards the token and request ID and retains the active
slot until the native terminal result is consumed. Cancelled results
are discarded even if the native result is successful. Closing
invalidates local ownership, stops the timer and rejects active and
queued work before asking native to close. A final token check after
awaiting the validated transport prevents delivery in the gap between
native terminal consumption and JS continuation. Unknown start/poll
state, cancellation refusal or control exceptions close the adapter
rather than allowing another request into an uncertain native slot.
A native close failure cannot revive this adapter; native cleanup
after such a failure is not established by the JS tests.

Polling uses 50 ms scheduled callbacks with a 15-second admission
deadline and a separate 300-poll cap. The SDK typecheck initially
rejected the browser performance global; the adapter now uses the
supported Date.now and the independent poll-count cap. These bounds
are evaluation choices, not guaranteed deadlines during suspension
or proof of real-device scheduling/energy performance. The queue
retains its existing foreground priority and size limits.

Fourteen deterministic unit tests with a simulated clock and fake
native module cover the control protocol, queue ordering, cancellation,
stale timers and results, close races, error paths and watchdog.
All 80 TypeScript tests passed. The adapter and imported source files
also passed noEmit typechecking against the generated
CaresManagedSessionProbe project's actual Vega SDK types. This check
used an isolated temporary copy, not a change to the main app.

Next: implement the exact tagged response contract in an isolated
native consumer and exercise this JS adapter with the real
ManagedSession on VVD, including authenticated fixture responses
and background close. The current native probe is not yet a full
implementation of this JS-facing contract. No production transport,
trust policy or live-login gate has changed.

### Full managed JavaScript adapter / native session — Vega diagnostic

The new ManagedAdapterProbe implements the exact start/take/cancel/close
contract of createManagedSession using the host-tested ManagedSession.
The worker uses the same pinned c-ares and libcurl candidate. Only the
synthetic loopback origin, API prefix, credential and two GET endpoints
are permitted. The native terminal result uses the tagged JSON envelope
and OpenSSL base64 encoding; the real JavaScript transport and
ImmichClient decode and validate it. No arbitrary origin or credential
can reach the diagnostic transport.

The disposable app submits one partial albums request and queues a
version request. The independent fixture confirms the first request
and sends an incomplete HTTPS body before the harness backgrounds
the app. Closing through the JavaScript adapter must invalidate the
active and queued promises, cancel the pending timer and close the
native session. Both JS rejections must be network errors; no queued
request may enter native. After same-PID warm return, old token and
adapter access and additional stale polling must fail, and a fresh
adapter must retrieve and parse the exact version response. The
existing lifecycle verifier requires the session-close log and
independent peer closure before return.

Reproduce from the previously verified 0.0.14 native probe:
```bash
python3 scripts/stage-vega-managed-adapter-probe.py
(
  cd .vega-local/CaresManagedAdapterTransportProbe
  npm ci --no-audit --no-fund
  npm run kepler-codegen
  cp ../../tests/cares-vega/ManagedAdapterProbe.h kepler/turbo-modules/ImmichTransportProbe.h
  cp ../../tests/cares-vega/ManagedAdapterProbe.cpp kepler/turbo-modules/ImmichTransportProbe.cpp
  npm version 0.0.15 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresManagedAdapterProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedAdapterProbe
python3 tests/vega_https_probe_server.py prepare .vega-local/cares-managed-adapter-tls
(
  cd .vega-local/CaresManagedAdapterProbe
  mkdir -p assets
  cp ../cares-managed-adapter-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedAdapterProbe.tsx NativeModuleCheck.tsx
  cp -R ../../src/immich immich
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in the previous probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.15.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_native_lifecycle_probe.py .vega-local/cares-managed-adapter-background-new --managed-adapter
```

All 80 TypeScript regressions, seven lifecycle-verifier cases and
five response-fixture tests passed locally.

The native release build, SDK typecheck, all three consumer builds,
VPT package/module/isolated CA identity checks and dynamic-loader
import checks passed. The SDK's dladdr introspection import is
reported separately. The ARM64 VVD run succeeded: PID 31028
reported REQUEST STARTED at 14:51:44.890869, SESSION CLOSED
background 13ms at 14:51:45.730136 and ALL PASS at
14:51:47.706791. The harness independently verified the same PID
NOT_VISIBLE and then VISIBLE, with the session closure and peer
end observed before warm return. The fixture sent 1024 of 65536
declared bytes and observed peer closure 0.811 seconds after the
partial write. Exactly one successful recovery request followed,
using the synthetic credential and no cookies. The app verified
active and queued rejection, no additional native request or
stale poll before recovery, native close acceptance, old token
rejection and the new version response. Exit code was zero; the
diagnostic was uninstalled and the main app PID 31745 was
restored and confirmed VISIBLE.

The 13 ms is the JS adapter close-call duration in this particular
simulation, not a physical hardware performance guarantee. This
test exercises the full adapter with the two synthetic JSON GET
endpoints, not real-server authentication, image responses,
module unloading or platform DNS compatibility. Only the disposable
consumer uses the documented Metro useWatchman=false setting.
No production module, live-login gate or trust policy was changed.

### Managed adapter image data — separate Vega diagnostic

The disposable image probe extends the previously verified 0.0.15
adapter only for two fixed synthetic asset IDs and their thumbnail
and preview paths. It accepts PNG as well as JSON, uses the same
native Session endpoint limits (2 MiB thumbnails, 6 MiB previews),
and retains the fixed loopback origin, test CA and synthetic key.
No production trust or admission rules are changed.

The local fixture generates valid RGB PNGs with CRC-checked chunks:
32x24 (2396 bytes), 1024x1024 (3147060 bytes), and 1536x1536
(7080032 bytes) on this host. Generated test constants describe the base64 length
and a non-cryptographic FNV-1a checksum; these check transfer integrity,
not authentication. The app uses the real ImmichClient image methods,
requires the larger allowed preview without downgrade, requires one
native limit error for the oversized preview followed by a thumbnail
fallback, checks the returned data URIs, and requires a React Native
Image onLoad callback for the small image. The fixture verifies the
exact authenticated request order: first thumbnail, navigation,
queued thumbnail, preview, oversized preview, fallback thumbnail,
after the earlier partial-response background and recovery sequence.

Reproduce from the previously verified 0.0.15 module:
```bash
python3 scripts/stage-vega-managed-image-probe.py
(
  cd .vega-local/CaresManagedImageTransportProbe
  npm ci --no-audit --no-fund
  npm run kepler-codegen
  cp ../../tests/cares-vega/ManagedAdapterProbe.h kepler/turbo-modules/ImmichTransportProbe.h
  cp ../../tests/cares-vega/ManagedImageProbe.cpp kepler/turbo-modules/ImmichTransportProbe.cpp
  npm version 0.0.16 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresManagedImageProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedImageProbe
python3 tests/vega_https_probe_server.py prepare .vega-local/cares-managed-image-tls
python3 tests/vega_managed_image_fixture.py constants .vega-local/CaresManagedImageProbe/ImageFixtureExpected.ts
(
  cd .vega-local/CaresManagedImageProbe
  mkdir -p assets
  cp ../cares-managed-image-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedImageProbe.tsx NativeModuleCheck.tsx
  cp -R ../../src/immich immich
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.16.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_native_lifecycle_probe.py .vega-local/cares-managed-image-background-new --managed-image
```

All 80 TypeScript regressions, seven lifecycle-verifier cases and
two new image-fixture tests passed locally. Fixture tests verify PNG
dimensions, decompression, CRC, size bounds and rejection of incorrect
request ordering, bytes or cookie flags. The new fixture tests are
included in CI.

The native release build, SDK typecheck, all three consumer builds,
VPT package/module/isolated CA identity checks and dynamic-loader
import checks passed. The SDK's dladdr introspection import is
reported separately. The ARM64 VVD run succeeded: PID 49679
reported REQUEST STARTED at 15:42:22.767667, SESSION CLOSED
background 20ms at 15:42:23.639873 and ALL PASS at
15:42:26.904342. The harness independently verified the same PID
NOT_VISIBLE and then VISIBLE, with session closure and peer end
observed before return. The partial-response fixture observed peer
closure after 0.860 seconds. The image fixture verified all six
subsequent requests in exact order after the first recovery,
with the synthetic credential and no cookies. The JS probe
confirmed both thumbnail fingerprints, the 3147060-byte preview
fingerprint, the native limit error for the 7080032-byte preview,
fallback thumbnail integrity and the small PNG Image onLoad event.
The test did not require rendering the large preview or measure
peak memory. The VVD reported network-manager/security-manager
diagnostic warnings near Image initialization; they did not prevent
the required onLoad event or the successful test.

Exit code was zero; the diagnostic was uninstalled and the main
app PID 50427 was restored and confirmed VISIBLE. The 20 ms is
the JS close-call duration in this simulation, not a hardware
guarantee. Only the disposable consumer uses the documented Metro
useWatchman=false setting. Production login, trust policy and
module are unchanged. JPEG/WebP, real-server DNS and authentication,
large-preview rendering/memory and module unloading remain outside
the evidence of this test.

### Managed image formats and scoped memory — separate Vega diagnostic

The disposable formats probe extends the previously verified 0.0.16
image module only for two more fixed fixture preview endpoints and
the JPEG/WebP MIME types. Existing transport, session, response-size
and origin policies remain in force. The synthetic PNG and the JPEG
and WebP generated from a 1920x1080 RGB pattern use no personal data.
Fixture generation uses the installed libjpeg-turbo cjpeg/djpeg and
libwebp cwebp/dwebp tools; both encoded files must independently
decode to the expected dimensions on the host. The Mac's FFmpeg
binary currently cannot load its x265 dependency; no system package
or library was modified to work around that unrelated problem.

The app repeats the image lifecycle/priority/fallback test, then
validates JPEG and WebP data URI fingerprints through the real
ImmichClient. It requires Image onLoad for the large PNG, JPEG and
WebP and checks reported dimensions against the source aspect ratio and display size. The official Vega Memory
Monitor is scoped to the diagnostic package and exact PID; five
five-second median windows (baseline, PNG, JPEG, WebP, cleared)
are checked against the app's phase logs. Each display phase is
held for twelve seconds. These windows measure steady samples, not
guaranteed transient peaks, isolated codec allocation or leak
behavior across repeated cycles. PNG and JPEG/WebP sizes and
dimensions differ, so this is not a controlled codec comparison.
Only the fixed diagnostic component was added to the existing
memory collector's allowlist.

Reproduce from the previously verified 0.0.16 native probe:
```bash
python3 scripts/stage-vega-managed-formats-probe.py
(
  cd .vega-local/CaresManagedFormatsTransportProbe
  npm ci --no-audit --no-fund
  npm run kepler-codegen
  cp ../../tests/cares-vega/ManagedAdapterProbe.h kepler/turbo-modules/ImmichTransportProbe.h
  cp ../../tests/cares-vega/ManagedFormatsProbe.cpp kepler/turbo-modules/ImmichTransportProbe.cpp
  npm version 0.0.17 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresManagedFormatsProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedFormatsProbe
python3 tests/vega_https_probe_server.py prepare .vega-local/cares-managed-formats-tls
python3 tests/vega_managed_formats_fixture.py prepare .vega-local/cares-managed-formats-tls
python3 tests/vega_managed_formats_fixture.py constants .vega-local/cares-managed-formats-tls .vega-local/CaresManagedFormatsProbe/ImageFixtureExpected.ts
(
  cd .vega-local/CaresManagedFormatsProbe
  mkdir -p assets
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedFormatsProbe.tsx NativeModuleCheck.tsx
  cp ../../tests/managedFormatDimensions.ts .
  cp -R ../../src/immich immich
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.17.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_native_lifecycle_probe.py .vega-local/cares-managed-formats-background-new --managed-formats
```

All 80 TypeScript regressions, seven lifecycle-verifier cases,
six memory-collector tests, two PNG fixture tests and two formats
verifier tests passed. The formats verifier tests are included
in CI; real encoding/decoding and display require the local tools
and VVD.

The initial memory run rejected insufficient baseline samples while
Perf CLI initialized. The harness now requires at least three samples
of the diagnostic PID before starting input, then measures each
phase against same-PID visibility and exact ordered markers.

The next diagnostic run demonstrated an overly strict source-size
assertion: JPEG onLoad reported 1200x675 and WebP onLoad reported
1280x720, with complete original encoded bytes and exact aspect
ratios. Failed measurement labels are kept distinct and cannot
produce an overall pass. Amazon documents automatic image resizing:
https://www.developer.amazon.com/docs/react-native-vega/0.83/image
The corrected probe checks positive integral dimensions, sufficient
resolution for the contain-mode 640x360 test view, no enlargement
beyond the original and an aspect-ratio match within pixel rounding.
The original data fingerprint checks are unchanged. Two added
TypeScript tests cover accepted downsampling and rejected missing,
tiny, distorted or oversized dimensions. All 82 TypeScript tests
passed after this correction.

The final ARM64 VVD run succeeded: PID 129073 reported session
closure in 21 ms on the background transition, then the same PID
returned to the foreground. All three render callbacks and integrity
checks passed: PNG 1024x1024, JPEG 1200x675, WebP 1280x720.
The fixture verified the complete authenticated request sequence,
including priority and oversized-preview fallback. The SDK
typecheck, native and consumer builds for all three architectures,
VPT package/module/CA identity and dynamic-loading checks passed.

Official Vega Perf CLI 2.0.0, same PID 129073, phase medians
(raw monitor units, no assumed unit conversion):

| Phase | Samples | TOTAL_Pss | OTHER_Uss | OTHER_Rss | TOTAL_NativeHeap |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline | 15 | 78755 | 56028 | 150684 | 3002 |
| PNG | 14 | 185568 | 162484 | 258196 | 19410 |
| JPEG | 14 | 197476.5 | 174332 | 270168 | 19414 |
| WebP | 13 | 201330 | 178148 | 274048 | 19466 |
| Cleared | 14 | 201328.5 | 178152 | 274052 | 19466 |

The PSS median after clearing remained 122573.5 raw units above
baseline (+155.6%). The large PNG alone raised it by 106813 units;
a similar increase occurred in the preceding diagnostic runs.
This is substantial retained process memory in this diagnostic,
not proof of a leak or a codec-specific allocation. The diagnostic
includes the transport, base64 conversion, JS data URIs, rendering
and platform caches; the image phases are sequential and do not
isolate their individual contributions. The cleared phase unmounts
the Image but does not force GC or establish that all references
or caches have been released. Further repeated-cycle and separate
transport-only/render-only controls are required before enabling
the production path. No hardware memory limit is inferred.

The final harness exited zero, uninstalled the diagnostic and
restored the main app (PID 154631, VISIBLE). Only disposable probes
use the documented Metro watchman setting. Production module,
authentication gate and trust policy remain unchanged.

### Isolating retained image memory: transport vs packaged renderer controls

The prior full formats run retained 122573.5 PSS raw units above
baseline after unmounting the image. Two disposable controls now
use the exact same 3147060-byte, 1024x1024 PNG in separate app
processes, with the same SDK-generated consumer and the previously
validated 0.0.17 native module. The transport control initializes
the managed session and retrieves a version response before its
baseline. It then uses the actual ImmichClient.viewerImage path
twice, verifies each returned URI fingerprint, holds the URI for a
measurement window, and drops its reference without mounting an
Image. The asset control mounts the byte-identical packaged PNG
twice, requires Image onLoad and sufficient proportional dimensions,
and unmounts it without invoking the native transport bridge or
converting to a JS data URI. VPT checks the packaged PNG against
the server fixture for all three architectures in addition to the
existing package, module and isolated CA checks.

Each phase is held for nine seconds (final idle: fifteen seconds).
The same-PID scoped Vega Memory Monitor must be ready before input.
The harness checks exact phase ordering and actual visibility before
and after each five-second measurement window. An independent host
fixture requires exactly one version and two preview requests in
transport mode and zero requests in asset mode, where no reverse
mapping is created. Both controls use synthetic data only. The
first combined two-button probe did not start on remote input, so
the final controls use a build-time mode and a single start button.
The failed run did not yield comparable phase measurements.

Reproduce with the previously verified 0.0.17 native module and
the existing isolated formats TLS fixture:
```bash
vega project generate --template helloWorld --name CaresManagedMemoryProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedMemoryProbe
(
  cd .vega-local/CaresManagedMemoryProbe
  mkdir -p assets
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedMemoryProbe.tsx NativeModuleCheck.tsx
  cp ../../tests/managedFormatDimensions.ts .
  cp -R ../../src/immich immich
  PYTHONPATH=../../tests python3 -c 'from pathlib import Path;from vega_managed_image_fixture import png,fingerprint;import json;data=png(1024,1024);Path("ControlImage.png").write_bytes(data);Path("ImageFixtureExpected.ts").write_text("export const expected="+json.dumps({"preview":fingerprint(data)})+" as const;\n")'
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.17.tgz
)
for mode in transport asset; do
  (
    cd .vega-local/CaresManagedMemoryProbe
    printf "export const controlMode: 'transport' | 'asset' = '%s';\n" "$mode" > ControlMode.ts
    ./node_modules/.bin/tsc --noEmit --skipLibCheck
    npm run build:release -- --reset-cache
  )
  python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-memory-new "$mode"
done
```

All 82 TypeScript tests, seven lifecycle-verifier cases, six
memory-collector tests and two new control-verifier tests passed.
The controls do not individually isolate libcurl, native base64,
JS decode/re-encode or platform allocation; they compare the full
network-to-URI route without rendering to packaged asset rendering
without that route. The asset load path differs from rendering a
data URI. Within-process deltas are more informative than absolute
cross-process memory values; no forced GC, peak or physical hardware
limit is established by these controls.

Both final controls completed with exit code zero in distinct
ARM64 VVD processes (transport PID 231986; packaged asset PID
259683). All expected independent fixture events and on-device
phase markers passed. The transport fixture saw exactly two
authenticated PNG preview transfers and one version request;
the asset fixture saw no requests. The main app was restored
and confirmed VISIBLE (PID 282870).

Official Vega Perf CLI phase medians (raw PSS monitor units):

| Phase | Transport PSS | Samples | Packaged asset PSS | Samples |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 78238 | 15 | 70806 | 14 |
| Held 1 | 124492 | 14 | 80694 | 15 |
| Cleared 1 | 124508 | 14 | 80844.5 | 14 |
| Held 2 | 144196 | 14 | 81038 | 15 |
| Cleared 2 | 144206 | 14 | 81107 | 14 |
| Final idle | 144217.5 | 14 | 81168 | 15 |

The transport retained 65979.5 units (+84.3%) and the packaged
asset retained 10362 units (+14.6%) above their respective
baselines. The second transport cycle increased the held median
by 19704 units; the second asset cycle increased it by 344.
Native-heap medians rose only from 2894 to 2946 (transport) and
2890 to 2958 (asset). These measurements establish that substantial
retained process memory occurs before the renderer is invoked.
They do not identify a specific allocator, establish a leak, or
exclude additional costs of data URI rendering. Allocator caches,
JS heap growth and multiple base64/byte representations remain
possible explanations. Next evaluate direct reuse of the validated
base64 envelope for image responses, with separate JS heap and
transport controls; do not bypass endpoint, MIME, byte-length,
cancellation or stale-session validation. Production login and
transport selection remain unchanged.

### Encoded image fast path — explicit managed-session evaluation option

The native bridge already returns canonical base64 from OpenSSL.
Previously the JS adapter decoded it to a byte array, constructed a
Response, read the arrayBuffer and encoded it again for a data URI.
The new opt-in encoded image capability shares the exact same
native request admission, endpoint limit, queue, cancellation and
terminal-envelope parsing with the ordinary Response transport.
Only allowlisted GET image paths may use it. The bridge envelope is
checked for its maximum encoded and decoded length, strict alphabet
and padding (including zero discarded pad bits and no trailing
line terminator), MIME, status, and nonempty body. The client also
checks MIME and decoded byte length and constructs the data URI
from the already validated base64 string. Ordinary Response bodies
remain real byte responses, not empty placeholders. Metadata and
JSON continue through that ordinary transport. HTTP errors retain
their mapping, and only server/response errors permit thumbnail
fallback. Both methods have the same guarded session lifetime and
the client checks cancellation again after its decode callback.

The option is enabled only explicitly through createManagedSession's
encodedImages option, default false. No native binary or fixture
trust changes were required. The current production app still uses
its existing selection and live-login gate. The new shared base64
validator also rejects noncanonical padding in the ordinary path;
this is intentional, since the native producer emits canonical
base64. Seven additional unit cases cover the opt-in path, MIME,
malformed/padded/oversize input, exact thumbnail bound, disallowed
endpoints, errors/fallback, queue priority, abort and session close.
All 89 TypeScript regressions and the 17 related Python verifier
cases passed. Both diagnostic consumers passed SDK typechecking
and release builds for ARM64, ARMv7 and x86_64.

The memory control now supports a third build-time mode, encoded.
To reproduce from the staged CaresManagedMemoryProbe:
```bash
(
  cd .vega-local/CaresManagedMemoryProbe
  cp ../../tests/NativeManagedMemoryProbe.tsx NativeModuleCheck.tsx
  cp ../../src/immich/{client,nativeTransport,managedSession}.ts immich/
  printf '%s\n' "export const controlMode: 'transport' | 'encoded' | 'asset' = 'encoded';" > ControlMode.ts
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-memory-encoded-new encoded
```
The exact fixture PNG and native module are unchanged. The encoded
control (ARM64 VVD PID 323684) completed with exit code zero; the
independent fixture observed one version and two preview requests,
and each URI fingerprint matched. The official same-PID PSS phase
medians compared to the prior transport control were:

| Phase | Prior transport PSS | Encoded transport PSS |
| --- | ---: | ---: |
| Baseline | 78238 | 78411 |
| Held 1 | 124492 | 104194 |
| Cleared 1 | 124508 | 104202 |
| Held 2 | 144196 | 123927 |
| Cleared 2 | 144206 | 123938 |
| Idle | 144217.5 | 123952.5 |

The remaining idle delta falls from 65979.5 (+84.3%) to 45541.5
(+58.1%), approximately 31% less additional PSS in raw monitor units.
The second held cycle still increases by about 19733 units, similar
to the prior control. This is a useful reduction, not a resolution
of retained memory or proof of a leak. Separate runs are not
controlled allocator measurements and do not guarantee physical
device performance. No peak or GC measurements are inferred.

The full formats diagnostic also explicitly opts into encodedImages
for both initial and recovery sessions. Rebuild the existing
CaresManagedFormatsProbe from the updated source:
```bash
(
  cd .vega-local/CaresManagedFormatsProbe
  cp ../../tests/NativeManagedFormatsProbe.tsx NativeModuleCheck.tsx
  cp ../../src/immich/{client,nativeTransport,managedSession}.ts immich/
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_native_lifecycle_probe.py .vega-local/cares-managed-formats-encoded-new --managed-formats
```

The full encoded formats run also completed with exit code zero
(ARM64 VVD PID 350435). All three image fingerprints, renderer
callbacks and expected display dimensions passed (PNG 1024x1024,
JPEG 1200x675, WebP 1280x720). The independent fixture confirmed
request priority, authentication, oversized-preview fallback and
background cancellation. Session close took 24 ms on this run;
the same PID returned to the foreground. All three architecture
packages passed identity and ABI validation. The diagnostic was
removed and the main app restored (PID 374636, VISIBLE).

| Phase | Prior full formats PSS | Encoded full formats PSS |
| --- | ---: | ---: |
| Baseline | 78755 | 78826 |
| PNG | 185568 | 162252 |
| JPEG | 197476.5 | 174170 |
| WebP | 201330 | 161845 |
| Cleared | 201328.5 | 161834 |

The cleared delta was 83008 raw units (+105.3%), compared with
122573.5 (+155.6%) previously: about 32% less additional PSS.
Native-heap medians decreased late in the encoded run from 19418
to 3294, but the reason for this timing is not established.
The remaining process-memory increase warrants longer repeated
cycles and JS heap profiling before enabling the production path.
No physical-device result or guaranteed memory budget is inferred.

### Extended encoded transport and Hermes heap controls

The encoded-long memory control reuses the same 0.0.17 native
module and the opt-in validated encoded-image path. Six sequential
transfers of the identical synthetic 3147060-byte PNG are checked
against the existing fingerprint and then discarded without
mounting an Image. The independent fixture must see exactly one
version request and six authenticated preview requests, without
cookies. After the last cycle, the adapter closes and the app
remains idle for two fifteen-second phases. Phase medians use
five-second sample windows near the beginning of each phase,
not the last instant of the full 30-second idle period.

Run process memory and the official Hermes JS heap monitor in
separate processes, never simultaneously:
```bash
(
  cd .vega-local/CaresManagedMemoryProbe
  cp ../../tests/NativeManagedMemoryProbe.tsx NativeModuleCheck.tsx
  cp ../../src/immich/{client,nativeTransport,managedSession}.ts immich/
  printf '%s\n' "export const controlMode = 'encoded-long' as const;" > ControlMode.ts
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-memory-long-pss-new encoded-long
python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-memory-long-heap-new encoded-long --heap
```

The PSS harness stops if a phase median exceeds the baseline
by more than 150000 raw units or exceeds three times baseline.
This is a chosen diagnostic guard, not an Amazon hardware budget
or a continuous peak monitor. The separate heap run followed only
after the PSS run completed below that guard. The official SDK
Perf CLI supplies allocated bytes, external bytes and GC counts.
Its heap records have no PID; the harness independently checks
the actual component PID and visibility before and after each
window, without inventing a PID for the heap samples. No forced
GC or undocumented profiling mechanism is used.

The SDK typecheck, release packages for all three architectures
and VPT package/module/CA/asset identity checks passed. All 89
TypeScript tests and the nine control/collector unit tests passed.
Both ARM64 VVD runs completed with exit code zero; the PSS
control PID was 511954 (433 total samples, 208 in 15 phase
medians); the separate heap control PID was 583341 (145 total
samples, 72 in 15 phase medians). Each fixture verified all
seven requests. The diagnostic was removed and the main app
was restored and confirmed VISIBLE (PID 649405).

| Phase | PSS raw units | JS allocated bytes | JS external bytes | GC events |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 78219.5 | 1429504 | 661 | 0 |
| Cleared 1 | 104287.5 | 999952 | 25176645 | 5 |
| Cleared 2 | 124011 | 955952 | 29372706 | 12 |
| Cleared 3 | 144534 | 959072 | 33568849 | 18 |
| Cleared 4 | 160151 | 961328 | 29372706 | 25 |
| Cleared 5 | 151995 | 962684 | 29372706 | 31 |
| Cleared 6 | 156141.5 | 964152 | 29372706 | 37 |
| Idle early | 156162 | 997240 | 29372706 | 37 |
| Idle late | 156159.5 | 1030820 | 29372706 | 37 |

The PSS increase at the late idle window is 77940 raw units
(+99.6%); the highest phase median was 160151 (+104.7%). Native
heap medians rose only from 2894 to 3062. In the separate
Hermes run, allocated JS bytes decreased below baseline while
reported external bytes remained about 28.0 MiB after 37 GC
events. The external count decreased from about 32.0 MiB at
cycle 3 to about 28.0 MiB at cycle 4 and remained there through
idle. This suggests external runtime storage deserves targeted
investigation; it does not identify a particular object or
allocator, and the independent PSS and heap runs cannot be
subtracted for exact attribution. A plateau over the observed
cycles is not proof of bounded long-term memory or absence of
a leak. The test repeatedly transfers one identical PNG, not
navigation among different personal images. No renderer,
production authentication, hardware or peak-memory validation
was part of this control.

The remaining retained process memory is a release risk. Keep
the production transport and live-login gate unchanged. Next
isolate the large native-to-JS string/envelope delivery from
network transfer and the URI construction using bounded
synthetic controls and documented SDK interfaces.

### Fixed-size native string delivery vs JavaScript string control

The previous extended image test observed roughly 28 MiB of
externally accounted Hermes memory after six images and an idle
phase. The next isolated diagnostic compares a large synchronous
TurboModule return with an equivalent string created directly
in JavaScript. Both initialize the same native module before their
baseline, then create, check, hold and drop two independent
strings. Each contains the same 4196080-character canonical
base64 pattern and the same JSON prefix/suffix as the native image
envelope. Its decoded length (3147060 bytes) matches the prior
PNG control; the repetitive synthetic bytes are deliberately
not a valid PNG. The app checks every character on delivery and
again before releasing its sole explicit held reference. Neither
mode parses JSON, constructs a data URI, opens a session, starts
a network request, or mounts an Image. The independent loopback
fixture must see zero requests and no reverse mapping is created.

The diagnostic adds one no-argument, fixed-size synchronous method
through the official SDK code generator; no arbitrary length,
destination or credential can be supplied. The native implementation
constructs a fresh std::string per call. JavaScript uses repeat
and concatenation. Their runtime string representations can differ;
the comparison includes allocation/construction and delivery, not
just the cost of crossing the interface. It does not isolate a
specific runtime allocator or prove a memory leak. Host tests check
independent native results, exact envelope size/content and the
JavaScript verifier, including rejection of invalid input. These
tests run in CI. The previous production module is unchanged.

Reproduce from the verified 0.0.17 formats module:
```bash
python3 scripts/stage-vega-managed-bridge-probe.py
(
  cd .vega-local/CaresManagedBridgeTransportProbe
  npm ci --no-audit --no-fund
  npm run kepler-codegen
  cp ../../tests/cares-vega/ManagedBridgeProbe.h kepler/turbo-modules/ImmichTransportProbe.h
  cp ../../tests/cares-vega/ManagedBridgeProbe.cpp kepler/turbo-modules/ImmichTransportProbe.cpp
  cp ../../tests/cares-vega/SyntheticBridgeEnvelope.h kepler/turbo-modules/
  npm version 0.0.18 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresManagedBridgeProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedBridgeProbe
(
  cd .vega-local/CaresManagedBridgeProbe
  mkdir -p assets
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedBridgeMemoryProbe.tsx NativeModuleCheck.tsx
  cp ../../tests/syntheticBridgeEnvelope.ts .
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.18.tgz
)
for mode in bridge-raw js-raw; do
  (
    cd .vega-local/CaresManagedBridgeProbe
    printf "export const controlMode = '%s' as const;\n" "$mode" > ControlMode.ts
    ./node_modules/.bin/tsc --noEmit --skipLibCheck
    npm run build:release -- --reset-cache
  )
  python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-bridge-pss-new "$mode" pss
  python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-bridge-heap-new "$mode" heap
done
```

All 91 TypeScript tests, ten control/lifecycle verifier tests
and the native synthetic envelope host test passed. The native
release build and dynamic-loading import check passed for all
three architectures (the SDK dladdr introspection import is
reported separately). The two profilers operate sequentially;
the PSS phase guard is applied before the corresponding heap
run, and heap PID continuity is checked externally, because
the official heap JSON does not expose a PID.

The initial four process-memory controls completed successfully,
but the command invocation omitted the optional --heap argument in
the two intended heap runs. Those directories contain PSS samples,
not heap samples, and are preserved as such. Also, a prior failed
formats run had left one orphaned Perf CLI process (PID 25762,
parent PID 1, exact prior diagnostic output directory). No
unrelated processes were stopped. After the four controls were
finished, only that identified orphan was terminated normally.
The harness now refuses to run when an actual Perf CLI process
for the exact diagnostic component already exists, requires an
explicit positional pss/heap profile for either bridge mode, and
records the selected profile in profile.json. The two additional
verifier tests cover those protections. All five memory-control
verifier tests, seven lifecycle verifier tests, six collector
tests, 91 TypeScript tests and the C++ host test passed.

The four initial PSS runs (including the two mislabelled runs)
had idle deltas of 13303 and 13314 raw monitor units for native
return, and 25586.5 and 25614 for JS generation. All four clean
repetitions using the explicit profile and the scoped preflight
completed with exit code zero in fresh ARM64 VVD processes.
The independent fixture saw zero requests in every run.
The SDK typechecks and all architecture package validation
and byte-identity checks also passed.

| Phase | Native PSS | JS-generated PSS | Native external bytes | JS-generated external bytes |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 73653 | 73503.5 | 628 | 628 |
| Held 1 | 78473 | 90647 | 4196138 | 25176704 |
| Cleared 1 | 78545 | 90860.5 | 4196138 | 25176704 |
| Held 2 | 86780 | 99204 | 8392276 | 25176704 |
| Cleared 2 | 86788 | 99219.5 | 8392276 | 25176704 |
| Idle | 86808 | 99236 | 8392276 | 25176704 |

The clean PSS measurements used PIDs 1194759 and 1182222
(89 and 85 phase samples respectively). The independent native
and JS heap measurements used externally verified PIDs 1207212
and 1169503 (29 phase samples each; heap JSON PID remains null).
Native idle allocated JS bytes were 1001080 after two GC events;
JS-generated idle allocated bytes were 942880 after five GC events.
The clean PSS deltas were 13155 (+17.9%) and 25732.5 (+35.0%),
respectively, closely reproducing the preliminary absolute deltas.
The native external-memory counter retained about 8 MiB after
two deliveries, while the JS construction control retained about
24 MiB. The native return alone does not reproduce the prior
full encoded transport's 45541.5-unit idle PSS delta. Large
string creation/representation and subsequent processing deserve
separate investigation. The evidence does not establish a causal
allocator breakdown: the synthetic content is repetitive, the
two construction strategies can use different representations,
and the heap and PSS series are from separate processes. No
forced collection, renderer or real-server test was performed.
Next isolate JSON parsing and URI construction on the same
native synthetic string, before evaluating alternate documented
data-transfer interfaces. The release gate remains closed.

After the final run, no scoped monitor or diagnostic app remained;
the main app was restored and confirmed VISIBLE (PID 1219215).
No production transport, credentials or trust settings were changed.

### Isolating JSON parsing and data URI construction

Two additional offline bridge controls reuse the identical 0.0.18
native module and its fixed synthetic envelope. In bridge-parse,
the app validates the raw envelope, parses it using JSON.parse,
checks the expected metadata and every base64 character, and
explicitly retains only the body string. In bridge-uri it also
prepends the same data:image/png;base64, prefix used by the
client and retains only that result. The raw and parsed
intermediates are confined to a synchronous helper, not held
across the asynchronous measurement windows. The retained result
is checked before and after each hold and its explicit reference
is cleared. Runtime-internal references, representations, caches
and collection timing are not controlled. The two cycles and
six measurement phases are unchanged from bridge-raw. No session,
network connection, renderer or real image is used. The fixture
must record zero requests, with no reverse mapping. The new
modes require explicit pss/heap selection and no other scoped
monitor may be active before a run.

The checks in the additional processing modes also read the
parsed string and, where applicable, the prefixed URI; therefore
the measurements include validation and possible string
materialization, not exclusively the cost of JSON.parse or
concatenation. The previous native raw control is a historical
comparison, not a simultaneous measurement. Synthetic repetitive
content and separate processes limit allocator attribution.
No production parser, transport, limits or trust settings change.

Reproduce from the previously staged CaresManagedBridgeProbe:
```bash
(
  cd .vega-local/CaresManagedBridgeProbe
  cp ../../tests/NativeManagedBridgeMemoryProbe.tsx NativeModuleCheck.tsx
  cp ../../tests/syntheticBridgeEnvelope.ts .
)
for mode in bridge-parse bridge-uri; do
  (
    cd .vega-local/CaresManagedBridgeProbe
    printf "export const controlMode = '%s' as const;\n" "$mode" > ControlMode.ts
    ./node_modules/.bin/tsc --noEmit --skipLibCheck
    npm run build:release -- --reset-cache
  )
  python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-bridge-processing-pss-new "$mode" pss
  python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-bridge-processing-heap-new "$mode" heap
done
```

All 93 TypeScript tests and five memory-control verifier tests
passed, including new checks for wrong metadata, truncated JSON,
wrong base64 contents and malformed synthetic URIs.

Both new controls passed SDK typechecking and release builds
for all three architectures; VPT validation, module identity,
isolated CA and manifest checks passed before each run. All four
ARM64 VVD runs completed with exit code zero and zero fixture
requests. The actual component remained visible with the same
PID through each sample window. The PSS runs used PIDs 1223355
and 1248594 (86 and 87 phase samples), the separate heap runs
used externally verified PIDs 1235832 and 1261072 (29 and 27
phase samples; heap JSON PID remains null).

| Phase | Parse PSS | URI PSS | Parse external bytes | URI external bytes |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 73480 | 73537 | 628 | 628 |
| Held 1 | 86496 | 94748 | 12588298 | 20980502 |
| Cleared 1 | 86738 | 94971 | 12588298 | 20980502 |
| Held 2 | 111416 | 107347.5 | 25176596 | 20980502 |
| Cleared 2 | 111428 | 107359.5 | 25176596 | 20980502 |
| Idle | 111444 | 107375.5 | 25176596 | 20980502 |

The retained PSS deltas were 37964 (+51.7%) for parse and
33838.5 (+46.0%) for URI, compared with the earlier clean native
raw delta of 13155 (+17.9%). The external-byte medians at idle
were approximately 24 MiB and 20 MiB, versus 8 MiB for native
raw. The allocated JS bytes at idle were 1002544 and 944024,
with four and seven GC events respectively. The URI mode had
a larger first-cycle increase but a lower idle median than
parse, so these independent measurements do not support
additive attribution or a claim that URI creation reduces
memory. Collection timing and validation differ, and the
test is not a controlled allocator or leak measurement.

The results motivate evaluating a documented native return
contract that keeps the large payload outside JSON parsing,
for example separate small metadata and a one-shot string
delivery, or a codegen-supported typed return. First validate
the SDK-supported interface and lifetime/ownership semantics
in an isolated probe; do not weaken endpoint, status, MIME,
length, cancellation, stale-session or trust checks. The
production release gate remains closed pending further evidence.

The final regression rerun passed all 93 TypeScript tests,
18 Python control/lifecycle/collector tests and the C++ host
envelope test. The diagnostic was removed; no scoped Perf CLI
process remained and the main app was confirmed VISIBLE
(PID 1273419).

### Split image metadata and one-shot body — evaluation candidate

Vega 2.0 documents native string return values and SDK codegen:
https://developer.amazon.com/docs/vega/2.0/types-in-native-code
https://developer.amazon.com/docs/vega/2.0/codegen-faq
The split contract deliberately uses two ordinary synchronous
string-returning methods, not an undocumented JSI API, arbitrary
filesystem path, generic object serializer or custom library.
It keeps large encoded image data outside JSON.parse.

SplitImageSession owns the previously tested ManagedSession
and one additional bounded delivery slot. It does not duplicate
network requests. The same slot belongs to the admitted worker
until completion; then, for a successful image, it stores the
encoded payload and returns small image: JSON metadata containing
status, MIME and decoded byte length. The one-shot takeImageBody
method moves the encoded string out only for the matching session
token and request ID. No new request is admitted while delivery
is outstanding. A second read, stale token, wrong ID or read
before metadata returns an empty string. Cancellation or session
close discards pending delivery; an active worker still uses
the previously tested cancel/join path. The endpoint admission
and byte budget remain enforced by the existing Session.
Metadata-only responses and HTTP errors retain their prior
small JSON envelope. Invalid image MIME/status/empty body and
oversize data are rejected. The fixture-only native origin,
credential, allowlist and test CA are unchanged.

The JS adapter enables the split capability only when both
encodedImages and splitImages are explicitly true and the
module exposes takeImageBody. It checks the metadata tag and
256-character bound, status, MIME and decoded length before
reading the body synchronously with the same token/ID, without
an await or queue release between reads. It rechecks ownership
and cancellation after the native call; any uncertain state
closes the adapter. The ordinary queue/transport independently
validates canonical base64, the decoded length against both
metadata and endpoint bounds, and the MIME/status. In split
mode a successful legacy JSON image envelope is rejected
instead of silently taking the expensive route. A legacy image
terminal message is bounded to 1024 characters. The original
metadata transport and default production selection remain
unchanged. No real credentials or external server are used.

Host tests verify one-shot read, slot admission, cancellation,
stale IDs and sessions, size limit and metadata behavior. Ten
new TypeScript cases test explicit admission, ownership and
queue ordering, invalid tags, missing/throwing body, malformed
base64/length, late cancellation, close races, endpoint gating
and rejection of legacy successful image envelopes. All 103
TypeScript tests and the native host test passed. The native
test is included in CI.

Reproduce from the previously verified 0.0.18 bridge module:
```bash
bash scripts/test-split-image-session.sh
python3 scripts/stage-vega-managed-split-probe.py
(
  cd .vega-local/CaresManagedSplitTransportProbe
  npm ci --no-audit --no-fund
  npm run kepler-codegen
  cp ../../tests/cares-vega/ManagedSplitProbe.h kepler/turbo-modules/ImmichTransportProbe.h
  cp ../../tests/cares-vega/ManagedSplitProbe.cpp kepler/turbo-modules/ImmichTransportProbe.cpp
  cp ../../tests/cares-vega/SplitImageSession.h kepler/turbo-modules/
  npm version 0.0.19 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresManagedSplitProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedSplitProbe
(
  cd .vega-local/CaresManagedSplitProbe
  mkdir -p assets
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedFormatsProbe.tsx .
  cp ../../tests/NativeManagedSplitProbe.tsx NativeModuleCheck.tsx
  cp ../../tests/managedFormatDimensions.ts .
  cp -R ../../src/immich immich
  python3 ../../tests/vega_managed_formats_fixture.py constants ../cares-managed-formats-tls ImageFixtureExpected.ts
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.19.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_native_lifecycle_probe.py .vega-local/cares-managed-split-formats-new --managed-split
```

The native release builds and dynamic-loader import checks
passed for all three architectures; SDK dladdr introspection
is reported separately. The formats probe reuses the established
authenticated fixture, lifecycle and rendering checks and
requires exactly six split metadata/body pairs. The real native
method must reject duplicate and stale-token body reads. The
test-only wrapper explicitly enables the split capability.

The consumer SDK typecheck, all three release packages and VPT
ABI/module/CA identity checks passed. The full ARM64 VVD run
completed with exit code zero (PID 1276437). The fixture observed
the partial response and peer closure (0.987 s after partial
write); app session close was measured at 4 ms on the background
transition and the same PID returned to the foreground. All six
split metadata/body pairs and duplicate/stale-token rejection
checks passed, along with image data fingerprints, priority,
oversized-preview fallback and the exact authenticated request
sequence. PNG, JPEG and WebP onLoad callbacks reported 1024x1024,
1200x675 and 1280x720 respectively. The diagnostic was removed,
no scoped monitor remained and the main app PID 1288613 was
confirmed VISIBLE. The expanded native host test also passed
invalid MIME/status/empty body and HTTP 403 without image
delivery. All 103 TypeScript and 20 relevant Python tests
passed on the final regression rerun.

The memory comparison is mixed. Same fixture and phase design
as the earlier encoded full-formats test, separate processes:

| Phase | Encoded JSON PSS | Split PSS | Split native heap |
| --- | ---: | ---: | ---: |
| Baseline | 78826 | 79108 | 3006 |
| PNG | 162252 | 154102 | 19414 |
| JPEG | 174170 | 166020 | 19418 |
| WebP | 161845 | 169867 | 19470 |
| Cleared | 161834 | 169868 | 19470 |

Raw monitor units, no assumed unit conversion. The split path
reduces the baseline-relative PNG and JPEG phase medians by
about 10.1% and 8.8%, respectively, but the cleared delta is
90760 (+114.7%) instead of 83008 (+105.3%), about 9.3% higher.
The earlier JSON run had a native-heap median drop from 19418
to 3294 in its WebP phase; the split run did not show that drop
in its observation windows. This does not establish a causal
allocation difference or a reliable overall memory improvement.
The split contract has passed functional tests, not the
memory-release gate. Next compare the identical transport-only
two-cycle control, and if PSS permits, separate Hermes monitoring
with the actual split module before deciding whether to adopt it.
The chosen two synchronous calls avoid the large JSON parser
but still allocate base64 and data URI strings. Production login,
transport selection, credential policy and public trust remain
unchanged. All timings and memory observations are emulator
measurements, not guarantees on physical Fire TV devices.

### Matched two-cycle transport-only comparison: encoded JSON vs split delivery

The full formats comparison had lower PNG/JPEG medians with
split delivery but a higher cleared median. To reduce renderer
and format-related confounding, the transport-only control now
supports split mode with the existing byte-identical synthetic
3147060-byte PNG, two preview requests, and the same phase
durations, content fingerprint checks, explicit reference
release, session close and idle window as encoded mode.
No Image is mounted in either network control. The prior
encoded control was rebuilt with the same current JS sources.
Encoded uses the validated 0.0.17 formats module and split uses
the validated 0.0.19 split module, so this compares complete
candidate paths, not two identical native binaries. The SDK,
pinned curl/c-ares, loopback HTTPS fixture, trust, size budget
and app test logic are unchanged. Split mode cannot silently
accept a successful legacy JSON image envelope.

Both variants can select the official PSS or Hermes profile
explicitly. Run each PSS control first, and only proceed to
its separate heap control if it passes the existing conservative
phase-median guard (150000 raw units above baseline or three
times baseline). The heap records have no PID; component PID
and visibility are independently checked in each sample window.
The fixture must observe exactly one version and two preview
requests per run. VPT verifies all three architectures, the
exact native module and isolated CA, and the unused packaged
control PNG is checked byte-for-byte against the server fixture.
No concurrent scoped monitor or pre-existing reverse mapping
is allowed. Production code is unchanged in this comparison.

Reproduce from the staged memory consumer and verified native
module packages 0.0.17 and 0.0.19:
```bash
(
  cd .vega-local/CaresManagedMemoryProbe
  cp ../../tests/NativeManagedMemoryProbe.tsx NativeModuleCheck.tsx
  cp ../../src/immich/{client,nativeTransport,managedSession}.ts immich/
  printf '%s\n' "export const controlMode = 'encoded' as const;" > ControlMode.ts
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
vega project generate --template helloWorld --name CaresManagedSplitMemoryProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedSplitMemoryProbe
(
  cd .vega-local/CaresManagedSplitMemoryProbe
  mkdir -p assets
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedMemoryProbe.tsx NativeModuleCheck.tsx
  cp ../../tests/managedFormatDimensions.ts .
  cp -R ../../src/immich immich
  PYTHONPATH=../../tests python3 -c 'from pathlib import Path;from vega_managed_image_fixture import png,fingerprint;import json;data=png(1024,1024);Path("ControlImage.png").write_bytes(data);Path("ImageFixtureExpected.ts").write_text("export const expected="+json.dumps({"preview":fingerprint(data)})+" as const;\n")'
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  printf '%s\n' "export const controlMode = 'split' as const;" > ControlMode.ts
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.19.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
for mode in encoded split; do
  python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-compare-pss-new "$mode" pss || break
  python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-compare-heap-new "$mode" heap || break
done
```

All 103 TypeScript tests, five memory-control and seven lifecycle
verifier tests passed. The encoded profile selection remains
backwards compatible with its original default PSS invocation;
split requires explicit pss or heap. Both consumers passed
SDK typechecking and release builds for ARM64, ARMv7 and x86_64.

All four ARM64 VVD controls completed with exit code zero.
Each observed exactly one version and two authenticated
preview requests, matched every image fingerprint and passed
the ordered phase/PID visibility checks. The PSS controls used
PIDs 1293065 (encoded, 84 phase samples) and 1318350 (split,
86 phase samples). Separate Hermes controls used externally
verified PIDs 1306044 and 1330788, respectively (28 phase
samples each). Each recorded the explicit profile.

| Phase | Encoded PSS | Split PSS | Encoded external bytes | Split external bytes |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 78260 | 78363.5 | 661 | 661 |
| Held 1 | 104297 | 87976 | 25176645 | 8392182 |
| Cleared 1 | 104315 | 88012 | 25176645 | 8392182 |
| Held 2 | 124027 | 103202 | 29372706 | 16784364 |
| Cleared 2 | 124018.5 | 103239 | 29372706 | 16784364 |
| Idle | 124051.5 | 103296 | 29372706 | 16784364 |

PSS is in raw monitor units. The encoded idle delta is 45791.5
(+58.5%), reproducing the earlier 45541.5-unit result. The
split idle delta is 24932.5 (+31.8%), 45.6% lower than the
encoded delta. The split path also reduces the idle externally
accounted Hermes bytes from about 28 MiB to about 16 MiB
(42.9% lower, after subtracting the identical 661-byte baseline).
Idle allocated JS bytes were 992792 and 1064424; GC event
counts were 12 and 6. Native heap medians in both PSS controls
were 2894 at baseline and 2946 at idle. The split control
still accumulates additional process memory and external bytes
in its second cycle. These four runs establish a transport-only
improvement in this specific workload, not bounded long-term
memory, a peak measurement, allocator attribution or an
overall renderer/application benefit. The full-format result
remains mixed. Next exercise the split path over six transfers
and longer idle windows using the same PSS guard, followed by
independent Hermes measurement only if the PSS test passes.
No production transport or live-login gate changes are made.

The final regression rerun passed all 103 TypeScript tests,
18 Python control/lifecycle/collector tests and the C++ split
session test. No diagnostic app or scoped monitor remained;
the main app was confirmed VISIBLE (PID 1343175).

### Extended split delivery control

The split-long mode extends the matched transport-only test to
six sequential transfers of the same synthetic 3147060-byte
PNG. It uses the previously verified 0.0.19 split module, the
same image fingerprint and the same nine-second held/cleared
phases as the earlier encoded-long control. Only the data URI
is explicitly retained during each held phase. After the sixth
cycle the managed session closes and two fifteen-second idle
phases follow. The harness requires exactly one version and
six authenticated preview requests and all 15 ordered phase
markers. No renderer is mounted. PSS and Hermes profiles
are selected explicitly and run in separate processes, with
the second run conditional on the first passing the existing
conservative phase-median guard. This guard is not a device
memory budget or a continuous peak measurement.

From the staged split memory consumer:
```bash
(
  cd .vega-local/CaresManagedSplitMemoryProbe
  cp ../../tests/NativeManagedMemoryProbe.tsx NativeModuleCheck.tsx
  cp ../../src/immich/{client,nativeTransport,managedSession}.ts immich/
  printf '%s\n' "export const controlMode = 'split-long' as const;" > ControlMode.ts
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-split-long-pss-new split-long pss &&
python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-split-long-heap-new split-long heap
```

All 103 TypeScript regressions and 18 Python memory-control,
lifecycle and collector tests passed. The verifier now covers
the long split phase sequence, rejects too few or too many
fixture requests, and requires explicit profile selection.
This is a repeated transport control, not navigation among
different images, a renderer stress test or real-server login.
Production selection and the live-login gate are unchanged.

Both ARM64 VVD runs completed with exit code zero. PSS PID
1344847 supplied 215 phase samples, and the separately verified
Hermes PID 1371389 supplied 71 phase samples. VPT validation
and asset/module/CA byte identity passed for all three architectures
before both runs. The independent fixture confirmed all seven
requests in each run, and the memory guard never triggered.

| Phase | Earlier encoded PSS | Split PSS | Split external bytes |
| --- | ---: | ---: | ---: |
| Baseline | 78219.5 | 78265 | 661 |
| Cleared 1 | 104287.5 | 87905 | 8392182 |
| Cleared 2 | 124011 | 103141 | 16784364 |
| Cleared 3 | 144534 | 104432.5 | 25176546 |
| Cleared 4 | 160151 | 112945 | 20980466 |
| Cleared 5 | 151995 | 112973 | 12588284 |
| Cleared 6 | 156141.5 | 113009 | 20980466 |
| Idle early | 156162 | 113020 | 20980466 |
| Idle late | 156159.5 | 113019.5 | 20980466 |

The idle-late PSS delta is 34754.5 raw units (+44.4%),
compared with 77940 (+99.6%) in the earlier encoded-long run,
a 55.4% reduction in additional PSS. From cleared cycle four
to cleared cycle six, PSS rose by only 64 raw units. This
observed plateau does not establish a permanent bound. The
separate split Hermes run reported approximately 20 MiB external
bytes at idle versus 28 MiB in the earlier encoded run (28.6%
less after subtracting the identical 661-byte baseline).
External bytes fell from 24 MiB at cycle three to 12 MiB at
cycle five, then rose to 20 MiB; the allocated JS bytes at idle
were 1053016 after 20 GC events, versus 1030820 after 37 events
in the earlier encoded run. These are separate process-level
observations, not simultaneous allocator measurements or a
proof of absence of a leak. The test deliberately reuses the
same image, does not render it, and does not simulate browsing
distinct assets.

Next validate the split path against a bounded repeated rendering
workload with distinct synthetic images and verify lifecycle,
cache/release and memory behavior. The full-format comparison
remains mixed. No production transport selection, trust policy
or live-login gate has changed. The main app was restored and
confirmed VISIBLE (PID 1397219); no diagnostic app or scoped
Perf CLI monitor remained.

### Repeated rendering of distinct synthetic images — guard-triggered stop

The split-render control exercises direct replacement of one Image
using three distinct synthetic RGB PNG patterns, each 1024x1024
and exactly 3147060 bytes. They are generated with valid PNG
chunks and uncompressed DEFLATE, not personal photos. Reusing the
existing three fixed preview endpoints avoids changing the
verified 0.0.19 module or its origin/credential/endpoint policy.
Despite two existing fixture IDs previously serving JPEG/WebP,
all three endpoints serve PNG in this specific independent
fixture to keep dimensions, encoded format and length constant.
The order is A, B, C, A, B, C. The app verifies the full encoded
fingerprint, preview quality, and sufficient Image onLoad
dimensions before each display phase. Stale callbacks are
ignored using the image generation ID. No large response is
explicitly retained across the measurement loop other than the
current Image state.

After measuring the third displayed image, the harness performs
an actual launcher/background transition. The app closes the
session and clears the image state, verifies that the closed
adapter cannot deliver a new request, and opens a fresh session
on warm return. The runner requires the same component PID,
a closure marker before return, and a fresh version request.
The test requires two authenticated version requests and six
preview requests in exact order. The intended terminal checks
also require six split metadata/body pairs, no replay, two
accepted session closes, final image removal and two idle
windows. All sample windows are checked for ordered phase
markers and same-PID visibility. The existing diagnostic PSS
guard (delta >150000 raw units or >3x baseline) applies
unchanged. This is a conservative test limit, not a physical
Fire TV memory specification.

Reproduce from the staged split memory consumer, using the
previously verified native 0.0.19 module:
```bash
(
  cd .vega-local/CaresManagedSplitMemoryProbe
  cp ../../tests/NativeManagedRenderProbe.tsx NativeModuleCheck.tsx
  python3 ../../tests/vega_managed_render_fixture.py constants RenderFixtureExpected.ts
  # The constants generator refuses to overwrite an existing file.
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-split-render-pss-new split-render pss
```

The existing ControlImage.png remains in the disposable consumer
and passes its package identity check but is not mounted by this
probe. To reproduce the earlier transport-only test, restore the
NativeManagedMemoryProbe.tsx entrypoint and appropriate ControlMode.
The new fixture verifier validates PNG CRCs, decompressed pixel
length, distinct fingerprints and equal sizes, exact requests,
phase order and explicit profile selection. Its three Python
tests are included in CI. The SDK typecheck, all three release
packages and VPT module/CA/asset identity checks passed.

The ARM64 VVD run (PID 1398840) deliberately terminated with
exit code 1 when the memory guard fired at the sixth display.
All six preview requests and two version requests were independently
confirmed; all six fingerprints and load callbacks passed before
their display markers. Background closure reported 0 ms at
Date.now resolution (not a claim of instantaneous closure), and
the same PID recovered with a new session. The intended final
clear/idle measurements and terminal ALL PASS marker were NOT
reached. Do not classify this as an overall successful run.

| Phase | PSS raw units | Native heap raw units | Samples |
| --- | ---: | ---: | ---: |
| Baseline | 78592 | 2898 | 14 |
| Display 1 | 149802 | 19402 | 14 |
| Display 2 | 189254 | 19402 | 14 |
| Display 3 | 193662 | 19402 | 14 |
| Resumed | 177472 | 3170 | 13 |
| Display 4 | 202193 | 19430 | 13 |
| Display 5 | 211485 | 23622 | 13 |
| Display 6 | 235821 | 19522 | 14 |

At the sixth display, PSS was 157229 raw units (+200.06%)
above baseline, exceeding both guard thresholds (228592 and
235776 raw units respectively). The prior transport-only
split-long test reached an idle delta of 34754.5, but its
workload differs (one repeated image, no renderer). The
background transition reduced the native-heap median from
19402 to 3170 raw units, while PSS remained substantially
above baseline. These observations motivate investigation
of data URI rendering, platform image caches and allocation
reuse, not attribution of the entire increase to one allocator
or a proven memory leak. No final idle measurement, peak
bound or hardware memory limit can be inferred.

The separate Hermes run was intentionally NOT started after
the PSS guard failure. The harness removed its probe, stopped
its reverse mapping and monitor, and restored the main app,
confirmed VISIBLE (PID 1415434). Production transport,
trust and live-login gate are unchanged. Keep the release
gate closed. The next safe investigation is a bounded
renderer-only comparison using distinct packaged PNGs and
the documented Vega Image lifecycle/cache interfaces, with
no increase to the diagnostic guard.

### Matched local asset renderer control

Amazon's Vega React Native 0.83 Image documentation supports local
resources and data URIs, and describes cache policies for network
loads. Its FlatList optimization guidance explicitly describes
built-in native image memory and disk caching. The installed SDK
Image declaration has optional queryCache, but no public
clearMemoryCache method on the standard Image class. Do not assume
network cache policies govern bundled resources or data URIs.
No cache inspection, flush or undocumented API is used in this
control; the plateau alone cannot prove a particular cache hit.
References:
https://www.developer.amazon.com/docs/react-native-vega/0.83/image
https://www.developer.amazon.com/docs/react-native-vega/0.83/optimizing-flatlist-configuration

The asset-render control uses the same three distinct 1024x1024
PNG byte sequences from split-render, packaged using the standard
Metro require() asset mechanism. It directly replaces one Image
in order A/B/C/A/B/C, requires a valid onLoad callback for each
image generation, clears the Image state during actual background
transition after display 3, then resumes in the same process.
The timing, viewport, phase labels and PSS guard are unchanged.
No native session is opened, no Data URI or large JS image string
is created, and no reverse mapping is installed. The independent
fixture must record zero requests. The existing native module
package is retained for package verification, but the control
does not call it. Before installation, VPT checks all nine image
members (three images across three architectures) byte-for-byte
against the exact network fixture, in addition to the prior
ABI/module/CA/manifest checks. The original split-render control
remains available after restoring its entrypoint.

Reproduce from the staged CaresManagedSplitMemoryProbe:
```bash
cp tests/NativeManagedAssetRenderProbe.tsx .vega-local/CaresManagedSplitMemoryProbe/NativeModuleCheck.tsx
PYTHONPATH=tests python3 - <<'PY'
from pathlib import Path
from vega_managed_render_fixture import picture
for i,name in enumerate(('RenderA.png','RenderB.png','RenderC.png')):
    p=Path('.vega-local/CaresManagedSplitMemoryProbe')/name
    assert not p.exists()
    p.write_bytes(picture(i))
PY
(
  cd .vega-local/CaresManagedSplitMemoryProbe
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-asset-render-pss-new asset-render pss
```

The ARM64 VVD control completed with exit code zero (PID 1417090,
145 phase samples); all six onLoad checks, the ordered phase
sequence, actual same-PID background/warm return and zero fixture
requests passed. The PSS guard never triggered. The clear state
callback reported 0 ms at Date.now resolution; this measures
scheduling the state update, not completed native disposal.

| Phase | Prior split-render PSS | Asset-render PSS | Asset native heap |
| --- | ---: | ---: | ---: |
| Baseline | 78592 | 70563 | 2886 |
| Display 1 | 149802 | 77351 | 2914 |
| Display 2 | 189254 | 85587 | 2930 |
| Display 3 | 193662 | 92995 | 2946 |
| Resumed | 177472 | 93208 | 2970 |
| Display 4 | 202193 | 93388 | 2998 |
| Display 5 | 211485 | 93539 | 3014 |
| Display 6 | 235821 | 93695.5 | 3034 |
| Cleared | not measured | 93768 | 3038 |
| Idle late | not measured | 93828 | 3042 |

Raw PSS/heap monitor units. At display 6, the asset delta was
23132.5 (+32.8%) versus 157229 (+200.1%) in split-render.
The idle-late asset delta was 23265 (+33.0%). PSS rose by
only 700.5 units from display 3 to display 6. This is a
successful renderer-only control, not a proof of permanent
bounded memory, an isolated data URI allocator measurement,
or a guarantee that writable local files behave like packaged
assets. No additional Hermes run was needed for this PSS
comparison. The separate processes differ in initialized
network state and source representation. Cache contents and
physical device performance remain unverified.

Next evaluate a temporary local file source with the existing
authenticated transport and explicit lifecycle cleanup, using
only synthetic data. Amazon documents app-private writable
/tmp and local file Image sources:
https://developer.amazon.com/docs/vega-api/2.0/README.amazon-devices_kepler-file-system
A successful packaged-resource test is not sufficient to
adopt temporary files for personal photos. Verify file lifetime,
permissions, bounded size/count, stale sessions, cache behavior,
cleanup on background/termination, and memory with the same
guard before any production change. No new dependency or
production trust/authentication change was made.

All 103 TypeScript and 21 Python regression tests and the
C++ split session test passed. The diagnostic was removed,
no scoped monitor or reverse port remained, and the main app
was confirmed VISIBLE (PID 1439118). The release gate stays
closed.

### Native private-file delivery — isolated evaluation candidate

Amazon documents the app-specific writable /tmp sandbox (not shared
with other apps or services, removed on reboot) and local file
Image sources:
https://developer.amazon.com/docs/vega-api/2.0/README.amazon-devices_kepler-file-system
https://www.developer.amazon.com/docs/react-native-vega/0.83/image

The new diagnostic uses the SDK's native C++ build and codegen
with standard POSIX file operations, rather than a JS base64 file
writer. PrivateImages owns a unique mkdtemp directory under /tmp.
The directory must be mode 0700. Files use an exclusive create
with O_NOFOLLOW, O_CLOEXEC and mode 0600; fstat checks a regular
file, a single hard link, the expected mode and exact written
length. Names come only from the canonical request ID and a fixed
MIME-to-extension mapping. No arbitrary path is accepted from JS
or the server. At most two files (6 MiB each, also constrained
by the actual endpoint/request limit) may be retained, so the
currently displayed file and its replacement can coexist.
Releasing an owned ID unlinks the file. Close unlinks all owned
files and removes the unique directory; a failed cleanup blocks
reuse of the store. Unknown directory contents are not recursively
removed. The destructor attempts cleanup, but this is not a
guarantee on forced termination, crash or power failure.

FileImageSession wraps the existing ManagedSession, preserving
its origin/key, endpoint, single-worker, monotonic request ID
and session-token policy. The fixture-only module additionally
retains the fixed loopback origin, test key, allowlist and test
CA. The native worker downloads a bounded response, validates
successful image status, MIME and size, writes the bytes, and
returns only a small file: metadata string containing status,
MIME, decoded byte length, path and SHA-256 of the response bytes.
Successful write/fstat and close are checked; the SHA-256 is
computed from the input bytes, not a separate readback on VVD.
The host test reads the resulting file to check its content.
There is no image base64 encoding or large JS image payload.
This is buffered download followed by native file write, not
streaming directly into a file during the network transfer.
The worker owns the file store during the request; owner release
is disallowed until it joins. If a completion is cancelled or
suppressed, any unpublished file is removed. Close cancels/joins
the worker before removing all files. The write loop is bounded
by file size, but cancellation during slow or blocked file I/O
and physical-device latency are not established by this prototype.

Host tests exercise file permission/size checks, known contents,
invalid names/MIME/limits, two-lease admission, stale sessions,
release and destruction, cancellation during a pending request
and cancellation after a file is created but before delivery.
The two tests are included in CI. The new isolated app calls
the test module directly (not the production client), verifies
the small response tag, expected hash and size, strict local path
and replay rejection, and passes a file:// URI to standard Image.
The independent fixture serves the identical three synthetic PNGs
as the earlier split-render test. No real photos are written.
Only after successful replacement onLoad is the previous file
released. Actual background transition clears Image state and
closes the native session; warm return requires a new token
and successful version request. Terminal success also requires
four individual releases, two session closes and eight exact
fixture requests, plus the same ordered PSS phases and guard.
Image state changes do not prove immediate renderer/cache
disposal, and unlink is not forensic secure erasure.

Reproduction from the verified 0.0.19 split module:
```bash
bash scripts/test-private-images.sh
bash scripts/test-file-image-session.sh
python3 scripts/stage-vega-managed-file-probe.py
(
  cd .vega-local/CaresManagedFileTransportProbe
  npm ci --no-audit --no-fund
  npm run kepler-codegen
  cp ../../tests/cares-vega/ManagedFileProbe.h kepler/turbo-modules/ImmichTransportProbe.h
  cp ../../tests/cares-vega/ManagedFileProbe.cpp kepler/turbo-modules/ImmichTransportProbe.cpp
  cp ../../tests/cares-vega/{PrivateImages,FileImageSession}.h kepler/turbo-modules/
  npm version 0.0.20 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresManagedFileProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedFileProbe
(
  cd .vega-local/CaresManagedFileProbe
  mkdir -p assets
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedFileRenderProbe.tsx NativeModuleCheck.tsx
  cp ../../tests/managedFormatDimensions.ts .
  python3 ../../tests/vega_managed_render_fixture.py file-constants FileFixtureExpected.ts
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.20.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-file-render-pss-new file-render pss
```

All 103 TypeScript and 21 relevant Python tests and both new
C++ host tests passed. The native release builds and dynamic-loader
import checks passed for all three architectures; SDK dladdr
address introspection is reported separately. Production code,
trust configuration and the live-login gate are unchanged.

The SDK consumer typecheck, release packages for ARM64, ARMv7
and x86_64, and VPT ABI/module/CA/manifest checks passed. The
ARM64 VVD file-render run (PID 1442528) completed with exit
code zero. All six file:// Image load callbacks, expected
response SHA-256/size, four individual releases, stale-session
rejection, both session closes and the ordered terminal
ALL PASS marker passed. The independent fixture confirmed all
eight expected authenticated requests. The same PID returned
after actual background transition, with closure reporting 0 ms
at Date.now resolution (not a claim of instantaneous cleanup).
The PSS guard never triggered.

| Phase | Prior Data-URI PSS | Private-file PSS | Private-file native heap |
| --- | ---: | ---: | ---: |
| Baseline | 78592 | 78049 | 2894 |
| Display 1 | 149802 | 94547 | 2930 |
| Display 2 | 189254 | 109987 | 2942 |
| Display 3 | 193662 | 114268.5 | 2966 |
| Resumed | 177472 | 114475 | 2986 |
| Display 4 | 202193 | 118759 | 3022 |
| Display 5 | 211485 | 123015 | 3034 |
| Display 6 | 235821 | 127275 | 3046 |
| Cleared | not measured | 127328.5 | 3050 |
| Idle late | not measured | 127407 | 3058 |

Raw monitor units, 141 samples across ten private-file phases.
The sixth-display delta is 49226 (+63.1%) instead of 157229
(+200.1%) in split-render, 68.7% lower additional PSS. Idle
delta is 49358 (+63.2%), and reported native heap changes only
from 2894 to 3058. The private-file path continues to increase
by about 4260 PSS units per later display, rather than the
plateau seen in packaged asset rendering. Unique session/file
names and cache identity differ from the packaged asset test;
neither the cause nor long-term upper bound of that remaining
increase is established. This is one matched synthetic PSS
control, not an allocator isolation, peak-memory measurement
or real-device guarantee. No additional Hermes run was performed.

The diagnostic was removed, no scoped monitor or reverse port
remained and main app PID 1464376 was confirmed VISIBLE.
Production integration remains blocked on privacy/lifecycle
validation. In particular, the app-private /tmp directory is
not documented as being cleared on every process termination.
Before using real photos, verify behavior after forced
termination and design bounded startup cleanup of only this
app's owned image artifacts, plus cache behavior and a longer
distinct-image rendering workload. The prototype intentionally
does not scan or delete unrelated /tmp entries. No credentials,
personal photos, or production trust settings changed.

### Bounded startup recovery of private image files

Amazon's documented app-specific /tmp sandbox is not shared
with other apps or services, but its documentation does not
guarantee that every process termination deletes it:
https://developer.amazon.com/docs/vega-api/2.0/README.amazon-devices_kepler-file-system

The new test-only 0.0.21 module wraps the existing private file
store in RecoverablePrivateImages. Its fixed native root is
/tmp/immich-probe-store-v1; there is no JS/server-supplied root.
An ImageRecoveryRoot owns a 0700 directory and an empty 0600
owner.lock, checking effective UID, regular file type and link
count before acquiring an exclusive nonblocking flock. The lock
remains held during the whole file-store lifetime, including
worker writes, release and session close. Neither root nor lock
inode is removed in normal cleanup: removing either could allow
a concurrent process to acquire a different lock inode. The
lock is released by descriptor close or process death.

On each successful open, inspect only this dedicated root, at
most one strictly named session directory and two strictly
named image files. Use openat/fstatat/unlinkat, no-follow
checks, exact ownership/modes, single link, and bounded size.
Allow a zero-length incomplete file so interrupted writes can
be recovered. Validate all allowed entries in the directory
before deleting any; reject unknown entries, symlinks,
hardlinks, wrong modes or excess counts rather than recurse.
After successful recovery, create a fresh uniquely named
session directory using the existing store. On normal close,
remove the files/session and release the lock; a cleanup
failure blocks further sessions in this process. This design
assumes the app's own trusted code is the only writer to the
dedicated namespace; file names and metadata are not a
cryptographic ownership proof against another same-UID writer.
The historical /tmp/immich-probe-* diagnostic directories
outside this root are deliberately not scanned or removed.
Unlink is not a guarantee of forensic erasure or eviction of
renderer-managed caches.

The host regression uses an isolated random test root, starts
a child holding its lock and one file, checks a competing owner
is refused, then sends SIGKILL only to that child. It verifies
that the file remains after death, and that recovery deletes
it without touching the foreign sibling file. It also exercises
real two-lease store writes followed by child _exit without
destructors, fresh admission after recovering both files, and
refusal of unknown contents, symbolic links, hardlinks and
too many files. No third-party or user files are used. The
child wait has a bounded timeout. Existing private-image and
file-session host tests remain unchanged in behavior. The
recovery test and strict process/fixture verifier run in CI.

The disposable Vega app opens the same fixed synthetic HTTPS
session, validates two response hashes/sizes and generated
private paths, then confirms a third image cannot be admitted.
The runner uses only the official terminate-app/launch-app
commands on the disposable component, without invoking the
usual JS background close handler in this specific test.
It verifies the old PID disappeared, launches a different
PID, observes the number of stale files recovered (0..2),
downloads two fresh synthetic images, and triggers normal
close. Reopen must report zero recovered files and a fresh
token; the independent fixture must see exactly four expected
authenticated previews in order. If the platform or module
has already removed files on termination, count zero is a
valid lifecycle observation but is NOT proof of on-device
stale-file removal. A forced signal is used only in the host
child-process test, not on the device. No renderer or real
photos are used by this termination probe.

Reproduce from the previously verified 0.0.20 module:
```bash
bash scripts/test-image-recovery-root.sh
python3 scripts/stage-vega-managed-recovery-probe.py
(
  cd .vega-local/CaresManagedRecoveryTransportProbe
  npm ci --no-audit --no-fund
  npm run kepler-codegen
  cp ../../tests/cares-vega/ManagedRecoveryProbe.h kepler/turbo-modules/ImmichTransportProbe.h
  cp ../../tests/cares-vega/ManagedRecoveryProbe.cpp kepler/turbo-modules/ImmichTransportProbe.cpp
  cp ../../tests/cares-vega/{PrivateImages,FileImageSession,ImageRecoveryRoot,RecoverablePrivateImages}.h kepler/turbo-modules/
  npm version 0.0.21 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresManagedRecoveryProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedRecoveryProbe
(
  cd .vega-local/CaresManagedRecoveryProbe
  mkdir -p assets
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedRecoveryProbe.tsx NativeModuleCheck.tsx
  python3 ../../tests/vega_managed_render_fixture.py file-constants FileFixtureExpected.ts
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.21.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_managed_recovery_probe.py .vega-local/cares-managed-recovery-termination-new
```

All 103 TypeScript and 23 Python tests and three C++ host
tests passed. The native SDK release builds and dynamic-loader
import checks passed for all three architectures; the SDK
dladdr introspection import is reported separately. The
new staging script verifies the two changed prior file-store
headers against their pinned b52ae3b commit and the remaining
native source against the existing validated project.

The consumer SDK typecheck, release packages for all three
architectures and VPT ABI/module/CA/manifest checks passed.
The ARM64 VVD termination control completed with exit code zero:

| Process | Observation |
| --- | --- |
| 1467557 | RECOVERED 0; HELD 2 |
| Official terminate-app | Old component no longer running |
| 1467890 | RECOVERED 0; HELD 2; CLEAN PASS |

All four authenticated synthetic preview requests were
independently confirmed. Both fresh processes obtained two
bounded leases, refused a third, and returned the expected
metadata. Normal close/reopen returned zero recovered files.
The restart reported zero stale files, so the exact reason for
the previous files' disappearance is not established (platform
cleanup versus graceful native teardown). This result does
NOT show the recovery routine actually removing stale files
on VVD. The SIGKILL and _exit host controls do show removal
without destructors. Next use a dedicated synthetic stale-file
fixture created by the native test code on VVD to positively
exercise the same bounded recovery branch there; do not
assume terminate-app is an ungraceful process crash.

The diagnostic was removed; no reverse mapping or scoped
monitor remained, and the main app was confirmed VISIBLE
(PID 1468398). This does not resolve renderer-owned caches,
crash residue on physical hardware, or long-running rendering
memory. No production transport, credentials, personal photos
or trust settings were changed; the live-login gate stays closed.

### Positive offline recovery fixture on Vega

The official termination control returned zero stale files
on restart, so it could not positively demonstrate removal
of stale files on Vega. The test-only 0.0.22 module adds a
no-argument recoveryFixture() method using the unchanged
ImageRecoveryRoot and RecoverablePrivateImages implementation
from 0.0.21. It creates a new random private /tmp fixture
directory, with an isolated recovery store and a foreign
sibling sentinel. It does not use or scan the actual session
store, or accept any path or data from JS.

With the owner lock held, the fixture seeds a correctly named
session with one three-byte synthetic file and one zero-byte
incomplete file. The same recoverable store must refuse a
concurrent owner without changing either file. After releasing
the lock, a deliberately unexpected sentinel inside the session
must cause recovery to fail without deleting any of the three
entries. The fixture removes only its own sentinel and then
opens the same recoverable store. It requires exactly two
recovered files, verifies both paths and their old session
directory are absent via lstat/ENOENT, and verifies the foreign
sibling still contains its original bytes. A fresh lease must
write and read back the expected bytes, normal clear must remove
it, and clean reopen must return a recovery count of zero.
The fixture removes only its exact known names on teardown;
it does not recurse, follow links, or scan unrelated /tmp
entries. A successful result also requires the isolated fixture
directory to be gone.

The host and Vega tests invoke precisely the same native test
function. These are deliberately seeded residue cases, not a
real crash or proof of behavior after a physical power failure.
The host SIGKILL and _exit controls remain separate evidence.
The fixture does not exercise renderer-managed caches or
personal photos. The native module still contains the prior
synthetic network methods, but the offline entrypoint calls
only the recovery fixture method. The harness requires an
exact positive two-file recovery marker from the visible test
PID, zero independent HTTPS fixture events, and no existing
reverse mapping. It does not create a mapping in fixture-only
mode. The earlier terminate/restart mode remains available.

Reproduce from the verified 0.0.21 recovery module:
```bash
bash scripts/test-recovery-fixture.sh
python3 scripts/stage-vega-managed-recovery-fixture-probe.py
(
  cd .vega-local/CaresManagedRecoveryFixtureTransportProbe
  npm ci --no-audit --no-fund
  npm run kepler-codegen
  cp ../../tests/cares-vega/ManagedRecoveryFixtureProbe.h kepler/turbo-modules/ImmichTransportProbe.h
  cp ../../tests/cares-vega/ManagedRecoveryFixtureProbe.cpp kepler/turbo-modules/ImmichTransportProbe.cpp
  cp ../../tests/cares-vega/RecoveryFixture.h kepler/turbo-modules/
  npm version 0.0.22 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresManagedRecoveryFixtureProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedRecoveryFixtureProbe
(
  cd .vega-local/CaresManagedRecoveryFixtureProbe
  mkdir -p assets
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedRecoveryFixtureProbe.tsx NativeModuleCheck.tsx
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.22.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_managed_recovery_probe.py .vega-local/cares-managed-recovery-fixture-new --fixture-only
```

All 103 TypeScript, 24 Python and four C++ host tests in the
targeted regression suite passed. The new native fixture is
included in CI, as is the strict offline marker/zero-requests
verifier.

The consumer SDK typecheck, release packages for all three
architectures, VPT ABI/module/CA/manifest checks and native
dynamic-loader import checks passed. SDK dladdr address
introspection is reported separately. The ARM64 VVD offline
control completed with exit code zero (PID 1471162):

```text
FIXTURE START
PASS recovered 2; partial removed; live owner and unknown refused; foreign unchanged; clean reopen
```

The two log markers occurred at 18:57:19.270491 and
18:57:19.273285 on 2026-12-03. Their separation is not a
controlled storage benchmark. The independent fixture recorded
zero requests and no reverse mapping was created. The positive
recovery result verifies removal of the two deliberately seeded
residue files on Vega, including the incomplete zero-byte file,
rather than inferring deletion from a process restart. The
test also required the foreign sentinel to remain byte-identical,
the newly created lease to be removed and the dedicated fixture
root to be absent on successful completion.

The diagnostic was removed; no scoped monitor or reverse port
remained. The main app was confirmed VISIBLE (PID 1471665).
The remaining limitations are physical-device crash/power-loss
behavior, native renderer cache retention, and longer distinct
image workloads. No real photos, credentials, production
transport or trust settings were changed. The live-login
gate remains closed. The next controlled step is to investigate
the documented image-cache behavior and repeated file-source
rendering using synthetic data, keeping the existing memory
guard and recovery store.

### Extended rendering with the recoverable private-file store

This independent control extends the validated six-display
private-file test to twelve ordinary image replacements. It
does not investigate the renderer cache API, reload deleted
files, or use the 0.0.22 fixture module. The unchanged native
0.0.21 recovery module is used with the same three synthetic
1024x1024 PNGs, 3147060 bytes each, in order A/B/C repeated
four times. Each transfer has a fresh native request ID and
file lease. SHA-256, byte length, generated path and onLoad
dimensions must match; previous leases are released only after
the new image has loaded. The maximum of two native files and
the endpoint limit are unchanged.

The actual background transition remains after display 3 to
match the earlier six-display comparison. The app closes the
session and removes its file leases, then opens a fresh session
on warm return in the same process. Both opens must report zero
stale files recovered. The independent fixture must see two
version requests and twelve previews in the exact expected
order. Success requires ten individual releases, both session
closures, and all sixteen ordered memory phases including the
two final fifteen-second idle windows. The official PSS
monitor applies the same guard (baseline + 150000 raw units
or three times baseline), checked at every phase median.
No increase in guard, size/count limit or native dependency
was made. Production code is unchanged.

Reproduce from the previously validated 0.0.21 module:
```bash
vega project generate --template helloWorld --name CaresManagedLongFileProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedLongFileProbe
(
  cd .vega-local/CaresManagedLongFileProbe
  mkdir -p assets
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedFileRenderProbe.tsx .
  cp ../../tests/NativeManagedLongFileRenderProbe.tsx NativeModuleCheck.tsx
  cp ../../tests/managedFormatDimensions.ts .
  python3 ../../tests/vega_managed_render_fixture.py file-constants FileFixtureExpected.ts
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.21.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-long-file-pss-new file-render-long pss
```

All 103 TypeScript, 25 targeted Python tests and four native
host tests passed. The verifier rejects missing/extra fixture
requests and missing phases. The SDK typecheck, release packages
for all three architectures and VPT native module/CA/manifest
identity checks passed. This is a finite repeated synthetic
image workload with ordinary rendering; it does not establish
a long-term memory bound or cache deletion of personal data.

The ARM64 VVD run completed with exit code zero (PID 1477058,
224 phase samples). All twelve Image load callbacks, expected
response SHA-256/size, ten individual releases, both session
closures, actual same-PID background/warm return and exact
fourteen independent fixture requests passed. The closure
marker was 0 ms at Date.now resolution. The diagnostic PSS
guard never triggered.

| Phase | PSS raw units | Native heap raw units |
| --- | ---: | ---: |
| Baseline | 78169 | 2890 |
| Display 1 | 94655 | 2926 |
| Display 2 | 110116 | 2942 |
| Display 3 | 114412 | 2962 |
| Resumed | 114663.5 | 2986 |
| Display 4 | 118950 | 3022 |
| Display 5 | 123212 | 3046 |
| Display 6 | 127472 | 3066 |
| Display 7 | 131702 | 3070 |
| Display 8 | 135952 | 3082 |
| Display 9 | 147556 | 3090 |
| Display 10 | 151804 | 3098 |
| Display 11 | 156047 | 3102 |
| Display 12 | 156183.5 | 3114 |
| Cleared | 156252 | 3126 |
| Idle late | 156312 | 3130 |

The sixth-display delta of 49303 raw PSS units (+63.1%)
is close to the prior private-file control's 49226. The
idle-late delta is 78143 (+99.97%), while the native heap
median rises only from 2890 to 3130. Between displays 11
and 12, PSS grows only 136.5 raw units, but earlier phases
still showed repeated increases; the final short observation
window cannot establish a lasting plateau. The guard was
228169 raw units (the lower of its two thresholds). Neither
that guard nor these phase medians are physical-device memory
limits or continuous peak measurements. Three unique image
contents were reused, with new file leases on every transfer.
These observations do not identify a cache or allocator as
the cause and do not establish that renderer-owned image
copies have been purged. No additional Hermes or cache
inspection was performed in this run.

The diagnostic was removed and no scoped monitor or reverse
mapping remained. The main app was confirmed VISIBLE (PID
1510662). The previous cache-specific investigation remains
blocked and was not executed or replaced by this independent
ordinary rendering workload. The continuing retained-memory
increase and unverified renderer cache behavior remain release
risks. Production integration and live login remain gated.
No real photos, credentials, native module implementation
or trust policy were changed.

### Smaller preview resolution control (720 x 720)

Immich documents thumbnail and preview as separate generated
image sizes, with the preview resolution configured server-side:
https://docs.immich.app/administration/system-settings/
https://docs.immich.app/install/config-file/
The documented example defaults are 250 for thumbnail and
1440 for preview; the administration guide mentions 1080p and
720p alternatives. The existing preview request path is kept
unchanged. This does not introduce an arbitrary client-side
resolution query parameter, require an administrator to change
settings, or alter any actual Immich server.

The new file-render-720 mode compares the previous twelve-image
1024 x 1024 control with three synthetic 720 x 720 PNG patterns,
each repeated four times. Image dimensions and encoded byte size
change together: 1556108 bytes instead of 3147060 bytes (50.6%
smaller). The uncompressed PNG fixture is a diagnostic workload,
not a representative JPEG/WebP compression benchmark. The
native 0.0.21 recovery module, SHA-256 validation, exact
request sequence, per-image file lease, two-file limit,
640 x 360 viewport, actual background transition, measurement
timing and memory guard are unchanged. The generator defaults
to the original 1024 fixture, and verifies the 720 variant
separately. Tests cover dimensions, PNG chunk CRC, decoded
pixel length, distinct hashes, original fixture compatibility,
and rejection of a mismatched fixture size.

Reproduce from the previously validated 0.0.21 module:
```bash
vega project generate --template helloWorld --name CaresManagedSmallFileProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedSmallFileProbe
(
  cd .vega-local/CaresManagedSmallFileProbe
  mkdir -p assets
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedFileRenderProbe.tsx .
  cp ../../tests/NativeManagedSmallFileRenderProbe.tsx NativeModuleCheck.tsx
  cp ../../tests/managedFormatDimensions.ts .
  python3 ../../tests/vega_managed_render_fixture.py file-constants FileFixtureExpected.ts --size 720
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.21.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
python3 tests/run_managed_memory_controls.py .vega-local/cares-managed-small-file-pss-new file-render-720 pss
```

All 103 TypeScript, 26 targeted Python and four C++ host
tests passed. The SDK typecheck, release packages for all three
architectures and VPT native module/CA/manifest checks passed.
The ARM64 VVD run completed with exit code zero (PID 1512391,
225 phase samples), twelve successful onLoad checks, two
session closures, ten individual releases, the actual warm
return in the same process, and fourteen exact independent
fixture requests. The diagnostic PSS guard never triggered.

| Phase | Prior 1024 PSS | 720 PSS | 720 native heap |
| --- | ---: | ---: | ---: |
| Baseline | 78169 | 78192 | 2894 |
| Display 1 | 94655 | 86981 | 2922 |
| Display 2 | 110116 | 94609 | 2938 |
| Display 3 | 114412 | 96835 | 2970 |
| Resumed | 114663.5 | 97067.5 | 3006 |
| Display 4 | 118950 | 95821 | 3038 |
| Display 5 | 123212 | 98009 | 3058 |
| Display 6 | 127472 | 100169 | 3066 |
| Display 7 | 131702 | 102329 | 3074 |
| Display 8 | 135952 | 104493 | 3082 |
| Display 9 | 147556 | 106664.5 | 3094 |
| Display 10 | 151804 | 112589 | 3102 |
| Display 11 | 156047 | 114757 | 3114 |
| Display 12 | 156183.5 | 116917 | 3126 |
| Cleared | 156252 | 116993 | 3138 |
| Idle late | 156312 | 117048 | 3142 |

PSS and native heap are reported in raw monitor units. The
720 idle-late PSS delta is 38856 (+49.7%) instead of 78143
(+99.97%), 50.3% lower additional PSS. This is a matched
synthetic workload in separate emulator processes; it does not
isolate decoded dimensions from encoded byte size, demonstrate
a permanent memory bound, or establish satisfactory full-screen
TV image quality. Native heap medians still remain relatively
close to baseline, while PSS continues to increase. The
cache-specific investigation was not performed. No Hermes
measurement, actual Immich server change, native implementation
change or production integration was made.

No scoped monitor, diagnostic app or reverse mapping remained;
the main app was confirmed VISIBLE (PID 1546008). The release
gate remains closed for real photos. The next independent
development decision is to assess the documented preview-size
tradeoff and the existing application image request policy,
rather than force server settings or assume 720 pixels meets
full-screen quality requirements.

### Application-side lease ownership (host-tested candidate)

The verified native recovery store allows two simultaneous
image leases. The current gallery retains up to twelve thumbnail
sources, and covers/person tiles have separate loaders. Therefore
a direct replacement of the existing string-returning image API
with file URIs is not safe: it would exceed the native capacity
and lose explicit release ownership. The viewer's two-file
replacement pattern is a separate, narrower integration target.
No capacity increase or production connection change is made.

The opt-in candidate src/immich/fileImageLeases.ts models
ownership for the existing diagnostic native file store. It is
not imported by the shipped app or managed session adapter.
Before every native request, including metadata, the adapter
must reserve the native slot with begin(id, limit); null denotes
a metadata request. Image reservations accept the existing
2 MiB thumbnail or 6 MiB preview limits. Request IDs are
canonical, safe-integer and strictly increasing within an owner.
When both leases are occupied, an image reservation returns false
without advancing the ID or starting a request. The caller must
wait or reject rather than attempting an uncertain native start.

Only a known terminal result with the native worker joined may
finish the reservation. A confirmed non-file result completes
without transferring ownership. The file result is capped at
512 characters and checked for the exact five expected fields,
successful image status, supported MIME/extension, positive
bounded byte length, digest syntax and exact request filename.
The path must be in the diagnostic recovery root and one
consistent native-generated session directory. Arbitrary paths
are not accepted. The SHA-256 field is validated syntactically;
the JS registry does not read or authenticate the file contents.
Its returned frozen capability exposes the local URI and a
release operation bound to that exact owner and request.

Releasing during another active request marks the capability
for deferred removal. After terminal completion, all pending
releases run synchronously before another reservation can
begin. Cancelled file completions are released without being
delivered to the caller. Repeated release and stale owner
callbacks cannot release a newer owner's lease. Native release
failure closes the local owner and reports failure; subsequent
requests are rejected. Close invalidates the local owner before
attempting native cleanup, records the cleanup result and cannot
reopen the instance. A failed native close does not prove files
were removed. Callers must also remove visible renderer sources
and stop their request queue on invalidation. Already returned
URI strings cannot be revoked by JavaScript bookkeeping.

The eleven new host tests exercise capacity, request order,
deferred release during image and metadata work, cancellation,
malformed terminal/path/MIME/size/status, stale ownership,
supported extensions, and native release/close failure.
All 118 TypeScript tests, the actual installed Vega SDK
typecheck and four existing native file/recovery host tests
passed. No native implementation, SDK dependencies, live
login flag, gallery renderer or installed package changed.

Next, integrate this ownership protocol into an isolated
managed polling adapter, ensuring release is flushed before
the queue starts another native job and checking the abort
race between a terminal result and JS delivery. A viewer
consumer must explicitly release an abandoned result and
clear its rendered source when its session closes. Gallery
ownership requires a separate bounded design; do not silently
raise the two-file limit or fall back to unverified delivery.
The outstanding renderer retention/privacy and physical-device
release gates are unchanged. No cache-specific test is being
retried by this work.

### Managed file session adapter (host-tested candidate)

The separate createManagedFileSession evaluation adapter connects
the existing bounded RequestQueue to FileImageLeases and the
0.0.21 native control interface. Metadata uses the existing
validated native transport inside the same outer queue as explicit
viewer image requests. All native requests are assigned one
monotonic sequence and reserve the owner before native admission.
A metadata request remains available with two held file leases;
a third image request is rejected locally without native admission.
No implicit fetch, original-size download or legacy image body
fallback is introduced. Ordinary client thumbnail methods are
intentionally unavailable in this evaluation adapter.

The adapter opens a single origin-bound session and sends only
the existing relative paths to the native module. Viewer IDs
are canonical UUIDs, quality is limited to preview or thumbnail,
and the existing byte limits and error-dependent fallback are
preserved. The native session independently enforces the policy.
Each image attempt has a 15-second cancellation deadline,
including queue wait; polling has a separate time/count watchdog.
A terminal result finishes the owner reservation and flushes
deferred releases before the next queued native start. Abort
after terminal consumption, during JS delivery or at the next
queue start abandons the capability without cancelling a successor.
An uncertain native result, start, cancellation or release closes
the adapter and rejects queued work. Native close success is
reported separately. File URI capabilities are not revocable
once copied, so the renderer consumer must still clear them.

Fifteen new deterministic mock-native tests exercise the shared
queue, capacity, metadata admission, exact paths, quality fallback,
cancellation before and after terminal delivery, deferred release,
invalid envelopes, watchdog and cleanup failure. All 133 TypeScript
tests, the installed Vega SDK typecheck, and four native file and
recovery host tests passed. The adapter is not used by the installed
main app. This is not yet a real native/JS integration test.
No new cache investigation, server configuration, live login,
native dependencies or permission changes were made.

### Managed file adapter rendering integration package (built, not run)

The new disposable CaresManagedFileAdapterProbe uses the actual
createManagedFileSession adapter with the unchanged 0.0.21 native
recovery module. The test consumer draws the same six synthetic
1024-square PNGs as the earlier file-render control. A narrow
observation wrapper checks native admission, terminal request IDs,
replay refusal, expected response hashes and byte lengths, and
counts native releases and closes. It does not expose credentials
or file paths in logs. The actual adapter performs the existing
queue, lease and terminal validation; the Image component receives
only its returned local source.

After display 2, the consumer holds two leases and requires a
third viewer request to be rejected locally without native admission.
It starts a metadata version request, releases the previous lease
while that native job is active, and requires deferred removal
after terminal completion. The previous capability is then inactive.
After display 3 the existing harness performs a real background/
warm-return transition, with the old adapter invalidated and
a fresh session opened. Six successful onLoad callbacks, nine
terminal responses (six images, three versions), four individual
releases, two closes and exact independent fixture events are
required. The previous PSS diagnostic guard remains unchanged.
No cache-specific examination is included.

Build from the previously validated 0.0.21 native module:
```bash
vega project generate --template helloWorld --name CaresManagedFileAdapterProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedFileAdapterProbe
(
  cd .vega-local/CaresManagedFileAdapterProbe
  mkdir -p assets
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedFileAdapterRenderProbe.tsx NativeModuleCheck.tsx
  cp ../../tests/managedFormatDimensions.ts .
  cp -R ../../src/immich .
  python3 ../../tests/vega_managed_render_fixture.py file-constants FileFixtureExpected.ts
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.21.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
PYTHONPATH=tests python3 -c 'from run_native_lifecycle_probe import verify_managed_packages;verify_managed_packages(managed_formats=True,managed_file_adapter=True)'
```

All 133 TypeScript tests, the SDK typecheck, all three release
builds and VPT manifest/ABI/native module/isolated CA checks
passed. The first SDK typecheck caught a test-only TypeScript
control-flow narrowing error in a release counter, corrected
before the successful build. The new Python verifier tests the
exact nine-request sequence and rejects missing or reordered
events and execution without explicit approval.

The diagnostic is not installed or run yet. A previous diagnostic
lifecycle unexpectedly removed the main component. The new mode
explicitly requires approval for possible local preference loss
and verifies the SHA-256 of the current quality-enabled main
package (not the older rollback) before starting. Its cleanup
restores that exact main package. The prior consent to install
the updated main build did not cover this new diagnostic run.
After approval, the intended command is:
```bash
python3 tests/run_managed_memory_controls.py .vega-local/file-adapter-render-run file-adapter-render pss --allow-main-reinstall
```
This is a prepared runtime test, not a passed runtime test.
No main-app installation, permissions, native implementation,
server configuration, personal images or live-login flag changed.

### Managed file adapter rendering integration result

After explicit approval of possible emulator demo preference
loss, the previously validated file-adapter-render package was
run with the existing PSS guard. All three VPT package checks
passed again. The ARM64 VVD run completed with exit code zero
(PID 1564682). The native 0.0.21 module and actual application
managed-file adapter successfully delivered all six synthetic
1024-square PNGs. The independent HTTPS fixture recorded exactly
nine expected requests (six previews and three version requests).
The local third-image refusal, metadata admission with two held
leases, deferred release after metadata completion, four individual
releases, duplicate-release refusal, two session closes and stale
adapter rejection all passed. A real background transition closed
the first session in 1 ms at Date.now resolution; the same process
returned and opened the fresh session. The terminal ALL PASS
marker and all ten ordered memory phases were independently checked.

| Phase | PSS raw units | Native heap raw units |
| --- | ---: | ---: |
| Baseline | 92103 | 2894 |
| Display 1 | 108855 | 2926 |
| Display 2 | 123847 | 2942 |
| Display 3 | 124077 | 2966 |
| Resumed | 110820 | 2986 |
| Display 4 | 122332 | 3018 |
| Display 5 | 126588 | 3038 |
| Display 6 | 130839.5 | 3050 |
| Cleared | 130900 | 3050 |
| Idle late | 130968 | 3054 |

Each phase has fourteen samples (140 total). The idle-late PSS
increase is 38865 raw units (+42.2%), and the reported native heap
rises from 2894 to 3054. The guard did not trigger. The prior
direct-file rendering control had a different baseline and did not
exercise the same JavaScript queue/metadata workload; the lower
relative increase here does not prove a memory optimization caused
by the adapter. The elevated PSS remains after image removal.
This finite synthetic run establishes functional integration,
not a lasting memory plateau, renderer cache eviction, physical
device safety or real-server behavior. The blocked cache-specific
test was not retried. Cancellation races were tested with mocks,
not interrupted network transfers in this particular run.

The diagnostic was removed and the exact quality-enabled main
package (SHA-256 d5a83a52e0c12d4fc6ff2c927abe91461b9c6900d85ff07d92eca7b89978f710)
was restored with the official Vega CLI. Its component was verified
VISIBLE (PID 1584433), with no diagnostic package, scoped memory
monitor or reverse port mapping remaining. Previous local preference
retention was not independently verified. Production code, native
module, credentials, actual server settings and the live-login
gate are unchanged. The next development target is a viewer-level
lease lifecycle consumer, with explicit release of abandoned
results and source clearing on session invalidation. The gallery
still requires a separate bounded ownership design.

### Application photo viewer lifecycle (host-tested; runtime probe built)

The main application source now uses the extracted PhotoViewer
component and a small viewerLifecycle controller for both single
photos and slideshow images. The default source remains the
existing ImmichClient; no native file adapter is wired into the
installed main application or the live login path. The component
also accepts the managed file session as a source in an isolated
consumer. The new interface allows a result to carry a release
capability and a source to signal session invalidation.

Each viewer generation owns one image and one abort controller.
Disposal invalidates ownership before aborting and releasing;
late asynchronous results are released rather than published.
Only the matching image's first successful renderer callback
signals readiness. A renderer error clears the logical source,
stops readiness/slideshow through the existing callback, and
releases ownership. Old callback owners are invalidated at the
React layout-effect cleanup boundary. Failed releases are
reported separately. The managed file adapter now notifies
subscribers after session invalidation and native cleanup, with
observer failures isolated and late subscribers notified
immediately. A React state update is not synchronous GPU
resource disposal; neither this controller nor its tests
establish renderer cache removal.

Fourteen new tests exercise late delivery/rejection, duplicate
and stale renderer callbacks, failure, invalidation, cleanup
failure, ordinary demo sources, and the actual managed adapter
with a mocked native module. All 147 TypeScript tests and the
SDK typecheck passed.

CaresManagedFileViewerProbe uses the exact PhotoViewer source
and the already validated 0.0.21 native recovery module. It
runs the same six-image synthetic HTTPS fixture and real
background/warm-return transition as the original file-render
control. The harness observes native request IDs, replay
refusal, expected byte length and digest and release counts;
the component itself owns the request, delivered source and
release capability. The expected sequence is six previews and
two metadata versions, four individual releases and two closes.
Readiness is checked via the application's actual onLoad path;
this is not a separate pixel-dimension measurement or a full
main-app navigation/slideshow test. The PSS guard is unchanged.

Build from the previously validated 0.0.21 native module:
```bash
vega project generate --template helloWorld --name CaresManagedFileViewerProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedFileViewerProbe
(
  cd .vega-local/CaresManagedFileViewerProbe
  mkdir -p assets ui
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedFileViewerProbe.tsx NativeModuleCheck.tsx
  cp ../../src/ui/{PhotoViewer.tsx,viewerLifecycle.ts,strings.ts} ui/
  cp -R ../../src/immich .
  python3 ../../tests/vega_managed_render_fixture.py file-constants FileFixtureExpected.ts
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.21.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
PYTHONPATH=tests python3 -c 'from run_native_lifecycle_probe import verify_managed_packages;verify_managed_packages(managed_formats=True,managed_file_viewer=True)'
```

All three release builds and VPT manifest/ABI/native module/CA
identity checks passed. The 28 targeted Python tests passed,
including the exact expected fixture and the refusal to run
without approval. The runtime package is built, not installed
or executed. Because the earlier diagnostic lifecycle could
remove the main component and local preferences, the new mode
requires separate approval for possible preference loss. It
restores the same exact quality-enabled main package as the
previous adapter test. The intended command after approval is:
```bash
python3 tests/run_managed_memory_controls.py .vega-local/file-viewer-render-run file-viewer-render pss --allow-main-reinstall
```
No emulator installation, real images, server configuration,
native dependencies or trust policy changed. The new main-app
source has not yet been deployed; the live-login gate remains
closed. Gallery ownership, persistent memory behavior and
renderer privacy remain unresolved. No cache-specific test is
included.

### Application photo viewer lifecycle: Vega runtime result

After explicit approval of possible local demo preference loss,
the previously validated file-viewer-render package was run with
the unchanged PSS guard. All three VPT package checks passed
again. The ARM64 VVD run completed with exit code zero (PID
1592668). The actual application PhotoViewer and managed file
adapter delivered all six synthetic 1024-square PNGs from
the unchanged native 0.0.21 recovery module. The independent
HTTPS fixture recorded exactly eight expected requests (six
previews and two version requests). Four individual releases
and two session closes were verified. The same process returned
from the background and opened a fresh session; the first close
was recorded as 0 ms at Date.now resolution. The stale adapter
was rejected. The ALL PASS marker and all ten ordered memory
phases were independently checked.

| Phase | PSS raw units | Native heap raw units |
| --- | ---: | ---: |
| Baseline | 91997 | 2898 |
| Display 1 | 109614 | 2978 |
| Display 2 | 124514 | 3018 |
| Display 3 | 128927 | 3042 |
| Resumed | 115423 | 3054 |
| Display 4 | 112823 | 3102 |
| Display 5 | 117195.5 | 3134 |
| Display 6 | 121563 | 3158 |
| Cleared | 121622 | 3158 |
| Idle late | 121680 | 3158 |

There were 141 phase samples. The idle-late PSS increase is
29683 raw units (+32.3%); the reported native heap increases
from 2898 to 3158. The guard did not trigger. The prior
file-adapter-render diagnostic ended at +42.2%, but included
an extra metadata request and a different two-lease replacement
sequence, so this is not a controlled demonstration of a
memory optimization caused by the viewer. Retained PSS remains
elevated after image removal. This finite synthetic test
validates component-level ownership and normal renderer
readiness, not pixel fidelity, full main-app navigation,
slideshow timing, interrupted native transfers, long-term
memory stability or renderer cache eviction. The previously
blocked cache-specific test was not retried.

The diagnostic was removed and the exact quality-enabled main
package (SHA-256 d5a83a52e0c12d4fc6ff2c927abe91461b9c6900d85ff07d92eca7b89978f710)
was restored with the official Vega CLI. Its component was
verified VISIBLE (PID 1621322), with no diagnostic package,
scoped memory monitor or reverse port mapping remaining.
Local preference retention was not independently verified.
The installed main package still predates the extracted
PhotoViewer. The live-login gate, native module, trust policy
and real server settings remain unchanged. The next safe
development target is a separate bounded gallery ownership
strategy and application-level navigation validation, without
raising the existing native two-file limit by assumption.

### Bounded gallery thumbnail focus window (host-tested candidate)

The normal gallery has twelve cards per page. Keeping twelve
native file sources alive would exceed the evaluated store's
two-file limit. Releasing a file just after Image.onLoad and
continuing to display its URI would rely on unverified renderer
retention. Neither approach is adopted here.

The separate galleryThumbnailWindow candidate preserves all
page cards and selects at most two generated thumbnail sources:
the focused card and its following neighbor (the preceding
neighbor at the end of a page). Other cards have metadata/
placeholder state and remain navigable in a future consumer.
This is an explicit UX tradeoff for evaluation, not the
chosen production gallery. The existing main gallery is unchanged.

The controller accepts at most PAGE_SIZE distinct UUIDs,
owns at most two image leases, and loads only thumbnail
quality through a single sequential worker. It retains common
leases when focus changes, removes old logical sources and
releases abandoned leases before starting more work, cancels
obsolete pending requests, and waits for their terminal
delivery. Late capabilities are released rather than published.
A failed tile is not retried until it leaves the active window.
Matching renderer errors clear and release their source; stale
callbacks do not affect a replacement. A cleanup failure stops
the window, and session invalidation clears all logical sources.
Snapshot callbacks may change focus without starting another
request before the outer removal completes. The ready tile
state means the URI has been received, not that native rendering
has completed. UI callbacks are trusted application code.
There is no image cache API, file access or new native permission.

The next consumer must close the gallery owner before acquiring
a viewer source, and create a fresh window when returning to the
gallery. The actual managed adapter's shared queue supports
that handoff even while a cancelled thumbnail terminal is still
pending: deferred release must be flushed before the preview
job starts. Two new integration tests exercise both idle and
in-flight transitions with the real JS adapter and a mock
native module. Eleven standalone tests cover selection,
capacity, focus/page changes, late results, invalidation,
renderer errors, failure, empty pages and reentrant focus updates.
All 160 TypeScript tests and the installed SDK typecheck passed.

This candidate does not include a React gallery or a Vega
runtime test yet. It is not a full twelve-image grid, does not
cover person portraits or album cover ownership, and does not
establish bounded renderer memory. To preserve the familiar
full gallery, a separate explicitly sized thumbnail page
budget with native byte/count enforcement and measured
decoded-image usage should be evaluated. It must not be
implemented by silently increasing the two-file viewer limit
or relying on removed sources. Before choosing the final UI,
compare these designs using synthetic data, with no real server
or personal images. The previously blocked cache investigation
is not part of this work.

No installed package, native implementation, live-login gate,
trust policy or Immich server settings were changed.

### Separate full-page thumbnail budget (host-tested policy only)

An alternative to the two-image focus window is a separate
native thumbnail-page ownership scope. The evaluation policy
in GalleryPageBudget.h supports twelve simultaneous thumbnail
leases, with at most 512 KiB per compressed response/file and
4 MiB total committed plus reserved bytes. These are provisional
engineering limits, not Amazon device budgets or guaranteed
Immich thumbnail sizes. Twelve synthetic 188000-byte entries
fit (2256000 bytes total). Twelve maximum-size entries do not
fit: the aggregate limit is reached with eight 512 KiB files.
A future UI must preserve navigation with placeholders on
budget exhaustion, rather than silently increasing limits or
substituting original images.

The native budget uses a fixed twelve-slot array and at most
one pending reservation. Positive monotonic serials are
required. Reservation returns the smaller of the per-file
cap and remaining aggregate bytes, which a future worker
must enforce BEFORE response buffering. Commit credits only
confirmed complete file bytes and returns unused reservation
capacity; confirmed discard returns the full pending capacity.
Release is admitted only after the worker joined and credits
bytes only after successful native file removal. Inconsistent
terminal identity/length or uncertain native state invalidates
the owner without crediting its outstanding reservations.
The accounting object does not access files, start requests,
authenticate endpoints or perform native cleanup.

A matching pure recovery-size validator accepts at most twelve
entries, at most 512 KiB each and at most 4 MiB in total. Partial
zero-byte files still consume one entry. Oversized, excessive
or overflowing input permanently rejects that scan. This is
only the numeric part of recovery. The future store must also
verify its own locked private root, session and file names,
ownership, permissions, regular-file type, link count, and
the entire directory before any cleanup. No filesystem
recovery code has changed.

The existing PrivateImages and ImageRecoveryRoot implementations
and their pinned build inputs remain byte-identical. Their
two-file viewer semantics are not changed. The new page policy
is not connected to either the native module or the installed
app. Future integration must use an explicitly distinct gallery
ownership scope and recovery namespace, preserve the existing
viewer scope, enforce the exact allowed thumbnail endpoint,
and drain all gallery leases and pending work before switching
to the viewer. Person portraits and album covers require
separate integration checks. A 4 MiB compressed-byte budget
does not bound decompressed pixels, GPU textures, or renderer
retention. Full-page PSS tests on Vega and physical hardware
remain necessary before adopting the design.

The new C++17 host test covers twelve entries, aggregate and
per-file limits, one-byte remaining capacity, cancellations,
ID replay/exhaustion, invalid terminal accounting, failure
latching, 1200 deterministic reservation cycles and recovery
size/count checks. It is included in the existing native-https
CI job. All 160 TypeScript tests and the four existing native
file/recovery host tests passed again. The new budget test
passed including recovery validation. No real photos, server,
permissions, cache operations, emulator installation, or
live-login changes were made. The next integration step must
address the incompatible recovery scope explicitly; a simple
increase of the previous two-file capacity is not acceptable.

### Separate gallery private page store (host-tested candidate)

GalleryPrivatePage.h connects the previously evaluated gallery
page budget to actual private temporary files in a synthetic
host fixture. This is a separate one-shot serial owner, not a
change to PrivateImages, FileImageSession, ImageRecoveryRoot or
RecoverablePrivateImages. The host fixture injects its freshly
created isolated root. No JS or remotely supplied path is
accepted, and no production or emulator module uses this code.

The store requires a private mode-0700 directory and an
exclusive lock on its regular mode-0600 owner.lock. The lock
inode is retained in the root between owners. Each owner creates
a fresh gallery-page-XXXXXX directory and writes only generated
thumb-N.png/jpg/webp files. Reservations use the exact prior
12-file, 512 KiB individual and 4 MiB aggregate limits. A
future transport must enforce the reserved byte cap before
receiving/buffering bytes. The serial host writer verifies the
reserved ID, MIME allowlist, nonempty length, SHA-256, file
permissions, owner, link count and exact written length.
Writes use exclusive no-follow opens relative to the owned
directory descriptor. Ownership is recorded before writing,
with inode identity recorded before writing file bytes.
The MIME/digest checks do not establish image decoding safety.

Confirmed release removes only the recorded matching regular
file and credits its budget. Unknown IDs, overlapping
reservations and repeated IDs are refused. Uncertain terminal
identity, write or removal failure invalidates the owner.
Closing attempts only recorded owned-file cleanup and exact
directory removal; unknown entries remain untouched, and
incomplete cleanup is reported as failure. A new owner is
required for recovery.

Recovery is restricted to the separate gallery namespace:
one generated page directory, at most twelve generated files,
at most 512 KiB each and 4 MiB total, including zero-byte
partial files. It validates the entire bounded directory
before removing any entry, checks canonical unique serials,
permissions, type, owner, link count and size, and rechecks
file identity and size before removal. Unknown entries,
duplicate IDs, symbolic/hard links, oversized entries,
excessive aggregate size and incorrect permissions cause
refusal. It never recursively traverses directories. The
private parent and cooperative single-owner assumption are
essential; this is not protection against hostile same-UID
code or a promise of forensic erasure. A later I/O failure
can leave a partly cleaned validated directory.

The C++17 host test actually creates twelve synthetic byte
files, exercises the exact aggregate limit and one-byte
remaining reservation, verifies readback and digest, checks
live-owner exclusion, and recovers twelve files following a
child process exit without destructors. Controlled malformed
synthetic residue is refused, and an unknown entry in an
active page prevents successful close without being deleted.
All six targeted native host scripts and all 160 TypeScript
tests passed. The first compile caught a local C++ identifier
conflict, corrected before these successful tests. The new
test is included in the existing native CI workflow; remote
CI completion has not been verified.

The new store and the prior viewer store have independent
locks, not a shared cross-scope admission mechanism. A future
native session must enforce mutually exclusive gallery/viewer
ownership and checked teardown, independently validate the
exact thumbnail endpoint, enforce reservations before
transfer, and preserve the old viewer policy. This is a
host-only result: no actual image decoding, network transfer,
Vega build, physical-device memory measurement, production
trust or login change was performed. No cache-specific test
was repeated. The installed main application is unchanged.

### Shared native gallery/viewer ownership (host-tested candidate)

ScopedImageSession.h connects the two independently bounded
stores to one existing ManagedSession, one worker and one
origin-bound in-memory native session. This is a separate
host-only candidate; the verified viewer implementation and
gallery store headers remain unchanged. The trusted synthetic
host fixture supplies a private mode-0700 parent directory.
An exclusive regular mode-0600 scope.lock is held for the
coordinator's lifetime, including between sessions. Separate
gallery and viewer namespaces retain their existing private
store locks and limits. The common lock excludes cooperating
coordinators, not arbitrary same-UID code or older modules
that do not participate in this protocol.

Before opening a native session, both namespaces are checked
and recovered sequentially under the common lock, before
the selected scope is opened. No new scope may be opened
while a worker is active. The caller cancels and consumes
a terminal result first, or closes the whole session to
cancel and join the worker. A scope switch requires confirmed
teardown of the previous store, invalidates the old lease
registry, and keeps the existing native session token and
monotonic request sequence. A fresh session on the same
coordinator has a new token. Stale IDs and tokens cannot
release a new file. The intended future bridge owns a single
coordinator for its lifetime; tokens are not globally unique
across unrelated coordinator objects or process restarts.

Gallery admission permits the exact asset thumbnail endpoint,
with the smaller of the requested cap and reserved remaining
budget passed to the existing native session BEFORE the
worker is started. The gallery cannot request previews or
person portraits. Viewer admission preserves the two-file
limit and existing thumbnail/preview response caps. Metadata
continues to use the existing Session endpoint policy in either
scope, including when all image slots are full. The worker
validates successful image/metadata MIME, length and status,
writes owned image files, and returns file information
separately instead of delivering image bytes. The mock transfer
can return an over-limit body to exercise rejection; this does
not prove real transport buffering behavior. The owner inspects
worker-owned job state only after joining, discards unconsumed
gallery reservations and releases a completed file when its
delivery is cancelled. Uncertain write/cleanup state permanently
invalidates this coordinator and shuts down the native session.
No new work is admitted on a failed coordinator.

The host test creates twelve synthetic gallery files, switches
to the existing two-file viewer store, rejects a third viewer
file, and switches back. It checks aggregate exhaustion with
one byte remaining, the effective worker cap, metadata while
full, refusal of preview/portrait requests in gallery scope,
stale IDs and tokens, cancellation of a running viewer job,
closing a running gallery job and successful subsequent session
creation. It also recovers synthetic residue left by process
exit in either scope before opening the other scope. Unknown
synthetic residue blocks initial admission; a failed teardown
blocks the next scope and permanently closes the coordinator.
All 160 TypeScript tests and nine targeted native test scripts
passed locally, including existing worker/TLS and recovery
regressions. The new test is registered in the native CI job;
remote CI completion was not checked.

The new scoped coordinator itself uses a simulated transfer,
not a real HTTPS connection. It is not exposed through the
SDK bridge, not connected to the JS adapter, and not installed.
A subsequent isolated Vega candidate must validate the fixed
private root, bridge contract and real reserved-cap transport,
then test rendering and measured memory. Renderer disposal
and physical-device behavior remain unresolved; the common
lock is not renderer cache control. No cache-specific test
was repeated. No main app, credentials, permissions, server
settings, or live-login flag changed.

### Scoped native SDK bridge (built, not executed)

The separate diagnostic module 0.0.23 exposes the host-tested
ScopedImageSession through the official generated Vega TurboModule
interface. It adds an explicit gallery/viewer scope argument and
switchScope operation, retaining the existing poll, cancel, release
and close methods. It is not compatible with the unmodified
production session adapter and is not installed into the main app.
The diagnostic fixes the private parent to
/tmp/immich-scoped-probe-v1 and restricts both admission and
worker requests to the synthetic loopback HTTPS origin, fixed
test key, /api prefix, version endpoint, twelve generated
thumbnail IDs and two preview IDs. It uses only the existing
fixture CA. No real server/key or caller-chosen filesystem
path is admitted. No image bytes cross the bridge as base64;
only file metadata and small JSON version responses do.

Reproduce from the previously validated 0.0.21 module:
```bash
python3 scripts/stage-vega-managed-scoped-probe.py
(
  cd .vega-local/CaresManagedScopedTransportProbe
  npm ci --no-audit --no-fund
  npm run kepler-codegen
  cp ../../tests/cares-vega/ManagedScopedProbe.h kepler/turbo-modules/ImmichTransportProbe.h
  cp ../../tests/cares-vega/ManagedScopedProbe.cpp kepler/turbo-modules/ImmichTransportProbe.cpp
  cp ../../tests/cares-vega/{ScopedImageSession,GalleryPrivatePage,GalleryPageBudget}.h kepler/turbo-modules/
  npm version 0.0.23 --no-git-tag-version
  vega build -b Release \
    --cmakeFlags="-DIMMICH_TRANSPORT_SOURCES=$(cd ../transport-upstream && pwd)" \
    --cmakeFlags="-DIMMICH_CARES_ARCHIVE=$(cd ../cares-evaluation && pwd)/c-ares-1.34.9.tar.gz" \
    --cmakeFlags=-DIMMICH_OPENSSL_NO_DSO=ON
  npm run build:js
  npm pack --ignore-scripts --pack-destination ../transport-module-package
)
vega project generate --template helloWorld --name CaresManagedScopedProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedScopedProbe
(
  cd .vega-local/CaresManagedScopedProbe
  mkdir -p assets
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedScopedProbe.tsx NativeModuleCheck.tsx
  python3 ../../tests/vega_scoped_fixture.py constants ScopedFixtureExpected.ts
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.23.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
PYTHONPATH=tests python3 -c 'from run_native_lifecycle_probe import verify_managed_packages;verify_managed_packages(managed_formats=True,managed_scoped=True)'
```

All three native release builds, generated JS build, consumer
SDK typecheck, three consumer release builds and VPT manifest,
ABI, exact module and isolated CA checks passed. The ELF import
check found no dynamic loading imports; SDK dladdr address
introspection remains reported separately. All 160 TypeScript
tests, 31 targeted Python tests and the scoped-session C++
regression passed. One combined log-inspection command exited
nonzero because the consumer build log did not yet exist;
the test commands preceding it had passed, and the separate
consumer build and validation subsequently completed normally.

The new fixture contains twelve distinct 250x250 synthetic
PNGs (187833 bytes each, total 2253996 bytes), and two existing
720x720 preview patterns. The consumer checks the actual
terminal byte counts, digests and generated paths, replay
refusal, denial of active-worker switches, local gallery
and viewer count exhaustion, metadata with a full gallery,
gallery/viewer/gallery transitions, stale lease and token
refusal, and clean close/reopen. The independent fixture must
record exactly 17 ordered requests. This is a bridge contract
test without a renderer; it does not yet test the aggregate
cap over real HTTPS, full-page display, background recovery
or process memory. Host fixture/verifier tests check image
dimensions and CRCs, count and byte caps, exact request and
marker sequence, and refusal to start without approval.
The new Python tests are registered in CI; remote CI status
has not been verified.

The package is built but not installed or run on VVD.
Because earlier diagnostic installation/uninstallation
unexpectedly removed the main app, the new runner requires
explicit approval for possible local preference loss before
even preflight. It verifies the exact quality-enabled main
package hash and restores that package after test teardown.
After approval, the intended command is:
```bash
python3 tests/run_scoped_bridge_probe.py .vega-local/scoped-bridge-run --allow-main-reinstall
```
No device installation, real network fixture request,
production code, live login, cache examination, trust
policy or user data was changed in this build step.

### Scoped native SDK bridge: Vega runtime result

After explicit approval of possible local demo preference loss,
the previously validated 0.0.23 scoped bridge diagnostic ran on
the simulated ARM64 TV. All three VPT package checks passed again.
The runner completed with exit code zero; the visible probe PID
1635883 produced the exact markers:

```text
START scoped bridge
PASS 12 gallery leases
PASS 2 viewer leases
ALL PASS scoped bridge
```

The independent HTTPS fixture recorded exactly 17 ordered
requests: two version responses, twelve distinct thumbnails,
two previews and one thumbnail after returning to gallery scope.
The actual bridge consumer checked image length, SHA-256 metadata,
generated path syntax, uniqueness, terminal replay refusal,
active-worker scope switch/release refusal, gallery and viewer
count exhaustion, stale lease refusal after scope changes, and
clean close/reopen with stale token rejection. Both scope switches
succeeded in the same process. This tests the real HTTPS path and
generated SDK interface, not decoded pixels or renderer behavior.
The 2253996-byte thumbnail workload fits the provisional aggregate
budget; exhaustion of the aggregate limit over real HTTPS remains
untested. No PSS measurements or background/recovery controls were
performed in this run.

The diagnostic was removed and the exact quality-enabled main
package (SHA-256 d5a83a52e0c12d4fc6ff2c927abe91461b9c6900d85ff07d92eca7b89978f710)
was restored with the official Vega CLI. Independent checks
confirmed main component VISIBLE (PID 1636506), no installed
diagnostic and no remaining reverse mapping. Local preference
retention was not independently verified. No personal images,
actual Immich server, production code, trust or live-login flag
changed. The next development target is a separate scoped JS
adapter with bounded page ownership, followed by full-gallery
rendering and memory measurement. No previously blocked cache
investigation was repeated.

### Scoped JS session and full-page gallery (host-tested; rendering package built)

The new opt-in createScopedFileSession factory shares the existing
managed file polling/queue engine with the previous unscoped
adapter. FileImageLeases now has three explicit policies: the
unchanged legacy viewer, scoped viewer, and scoped gallery.
Each policy validates only the generated native path syntax
and matching request serial in its fixed diagnostic namespace.
The scoped viewer retains the previous two-file limits. The
gallery tracks up to twelve leases and the 512 KiB per-file,
4 MiB aggregate compressed byte budget; deferred releases
remain charged until native release succeeds. The cap passed
to a new request is reduced to the available remaining budget
before admission. Local count/byte exhaustion rejects without
starting a native request. Native checks remain authoritative.

Each scoped source belongs to one generation. A different-scope
transition aborts old image requests, synchronously notifies
source subscribers, blocks new sources and requests, and queues
the native switch after previously admitted work has settled.
Existing metadata work can drain. Old image results are released
or invalidated rather than delivered to a new scope. The native
switch is responsible for checked final teardown, and only its
success permits the JS owner to reset its path/lease registry.
The monotonic request ID sequence is preserved. Failed native
switch, release or uncertain terminal closes the adapter;
same-scope selection is a no-op. The ordinary unscoped API and
the existing two-image focus window remain available, with
their regression tests passing. Generation notification clears
logical sources; it is not synchronous renderer disposal and
cannot revoke a URI string already copied by a consumer.

createGalleryThumbnailPage reuses the serial thumbnail
controller with all twelve page entries selected. Focus is
prioritized on initial load, then the remaining IDs are loaded
in page order; moving focus retains existing leases. A page
change discards obsolete work before starting new transfers.
Budget-exhausted or failed entries remain navigable placeholders
without upgrading quality or repeatedly retrying. The controller's
ready state means a file source arrived, not that onLoad has
fired. This is a separate evaluation UI owner, not the existing
production gallery component. Person/album tiles and application
navigation remain to be integrated.

Twelve new host integration tests cover full-page capacity,
remaining-byte reservation down to one byte, metadata at
capacity, generation-bound invalidation, active/queued abort,
terminal delivery races, metadata drain, failed switches and
release, malformed/oversized terminals, page replacement and
focus changes. All 172 TypeScript tests, the installed SDK
typecheck, scoped C++ test and 32 targeted Python tests passed.
No native implementation or dependency was changed.

The CaresManagedScopedGalleryProbe consumer uses the unchanged
0.0.23 scoped native module, full-page owner, synthetic 4x3
Image grid and actual application PhotoViewer. The harness
requires all twelve matching thumbnail onLoad events per page,
two preview readiness callbacks, 28 independent ordered HTTPS
requests, 26 individual releases, two checked scope switches,
and one successful session close. A native observation wrapper
checks expected byte count/digest, generated-source uniqueness,
budget, request replay and zero remaining leases at scope
switch. The test uses two complete gallery displays separated
by two viewer displays. The explicit PSS profile measures
baseline, gallery-1, viewer-1, viewer-2, gallery-2, cleared
and idle-late. The previous diagnostic PSS guard is unchanged.
This finite test does not include background/warm return,
real server thumbnails, pixel comparison, aggregate exhaustion
over real HTTPS or cache inspection.

Reproduce from the previously validated 0.0.23 module:
```bash
vega project generate --template helloWorld --name CaresManagedScopedGalleryProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedScopedGalleryProbe
(
  cd .vega-local/CaresManagedScopedGalleryProbe
  mkdir -p assets ui
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedScopedGalleryProbe.tsx NativeModuleCheck.tsx
  cp ../../src/ui/{PhotoViewer.tsx,viewerLifecycle.ts,strings.ts,gallery.ts,galleryThumbnailWindow.ts} ui/
  cp -R ../../src/immich .
  python3 ../../tests/vega_scoped_fixture.py constants ScopedFixtureExpected.ts
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.23.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
PYTHONPATH=tests python3 -c 'from run_native_lifecycle_probe import verify_managed_packages;verify_managed_packages(managed_formats=True,managed_scoped_gallery=True)'
```

All three consumer release builds and VPT manifest/ABI/exact
module/isolated CA checks passed. The Python verifier checks
the exact 28-event rendering workload, explicit PSS profile,
phase order, approval requirement and existing guard.
The runtime test is prepared but not installed or executed.
It requires separate approval for possible local main-app
preference loss and restores the exact quality-enabled main
package, not the older rollback. Intended command after approval:
```bash
python3 tests/run_managed_memory_controls.py .vega-local/scoped-gallery-render-run scoped-gallery-render pss --allow-main-reinstall
```

No emulator installation, real images, production app wiring,
trust policy, native library, server configuration or live-login
change was made. Main is still installed; no running main
component was observed at the final check. No reverse mapping
is present. Physical device behavior, actual decoded memory
and renderer retention remain unresolved. No previously blocked
cache test was repeated. Remote CI completion was not checked.

### Scoped full-page gallery: Vega runtime result

After explicit approval of possible local demo preference loss,
the previously validated scoped-gallery-render package ran
on the ARM64 simulated TV using the unchanged native 0.0.23
module, actual scoped JS adapter, full-page owner, synthetic
4x3 grid and application PhotoViewer. All three VPT package
checks passed again. The runner completed with exit code zero
(PID 1647706). The first and second gallery each produced
twelve matching thumbnail onLoad events. Both preview
readiness callbacks passed. The independent HTTPS fixture
recorded exactly 28 ordered requests (24 thumbnails, two
previews and two version responses). The observation wrapper
confirmed 26 individual file releases, two checked scope
switches with no remaining leases, and one successful session
close. Focus updates within each loaded page required no new
request. The terminal ALL PASS marker and all seven ordered
memory phases were independently verified in the same process.

| Phase | PSS raw units | Native heap raw units |
| --- | ---: | ---: |
| Baseline | 91712 | 2894 |
| Gallery 1 | 102840 | 3758 |
| Viewer 1 | 109964 | 3774 |
| Viewer 2 | 116787.5 | 3774 |
| Gallery 2 | 119808 | 4010 |
| Cleared | 119869.5 | 4022 |
| Idle late | 119948 | 4022 |

Each phase has fourteen samples (98 total). The initial full
gallery increases PSS by 11128 raw units (+12.1%). Idle-late
PSS increases by 28236 (+30.8%); native heap increases from
2894 to 4022. The diagnostic guard did not trigger. PSS
remains elevated after source removal and confirmed file
release; no long-term plateau, cache eviction or production
memory budget is established. This finite synthetic test
validates normal full-page rendering and scope transitions,
not physical hardware, actual Immich thumbnails, pixel
fidelity, D-pad navigation, background/warm return, aggregate
budget exhaustion over real HTTPS or repeated long-running
page changes. The test layout is not the final app design.

The diagnostic was removed and the exact quality-enabled main
package (SHA-256 d5a83a52e0c12d4fc6ff2c927abe91461b9c6900d85ff07d92eca7b89978f710)
was restored with the official Vega CLI. Independent checks
confirmed main component VISIBLE (PID 1664180), no installed
diagnostic, no scoped memory monitor and no reverse mapping.
Local preference retention was not independently verified.
The installed main app still predates this scoped adapter.
The production login gate, trust policy, native library,
real server settings and application navigation remain
unchanged. No previously blocked cache investigation was
repeated. Next evaluate application-level gallery navigation
and longer synthetic rendering with the existing guard before
considering production integration.

### Scoped application navigation (host-tested; remote UI package built)

The new scopedNavigation controller and ScopedNavigationScreen
provide an isolated TV interaction candidate. They use the actual
scoped file adapter, full-page gallery owner and PhotoViewer, but
are not connected to the existing main app. The controller assumes
an initially gallery-scoped session and a fixed, distinct UUID list.
It preserves the existing twelve-card page size. Focus changes
retain the current gallery source; page changes choose the first
photo of the new page. Selecting a photo or starting the slideshow
switches scope through the shared queue, publishes a transitional
screen without image sources, and admits the new screen only after
the native switch succeeds. Returning from the viewer chooses
the page and focus corresponding to the last viewed index.

Remote input cannot start overlapping scope changes. Back during
a pending transition closes the session; Back from the gallery
also closes it. An inactive/background component closes the
candidate session instead of silently resuming it. Unexpected
source invalidation and cleanup failures close navigation.
The slideshow timer starts only after the current viewer's
matching readiness callback, and each movement resets readiness.
Timer epochs and viewer revisions reject outdated callbacks.
A failed image stops automatic advance; a late readiness callback
cannot restart that failed revision. Pause invalidates pending
timer callbacks, and resume requires a ready image. The ordinary
5/10/15-second duration options and cyclic photo ordering are
retained. UI notification does not imply synchronous native
renderer disposal or cache eviction.

Twelve new host tests (ten navigation controller tests and two
integration tests with the actual scoped JS adapter and a mock
native module) cover page boundaries across 25 photos, focus
restoration, transitions, slideshow advance/pause/wrap, stale
events, close and failure. One initial timer-test failure was
caused by the fake clock retaining an already-fired callback;
the fake clock was corrected and the tests passed. All 184
TypeScript tests, 33 targeted Python tests, scoped C++ test
and the installed SDK typecheck passed.

The CaresManagedScopedNavigationProbe consumer uses the
unchanged 0.0.23 native module and twelve generated thumbnails.
Its first remote test intentionally selects economy/thumbnail
quality throughout, with a fixed ten-second interval, because
the existing diagnostic only permits two larger preview IDs.
No additional endpoints or test credentials are admitted.
The app validates native terminal fingerprints and request
identity without exposing personal data. Appium uses actual
remote key events and focus checks, not coordinate clicks.
The test requires all twelve onLoad callbacks, selection of
photo 2, previous photo, timed advance, pause beyond a full
interval, resume, return with focus on photo 3 and successful
session close in the same process. An independent fixture
expects exactly 28 thumbnail requests, in the specified order.
A new verifier checks the five UI markers, matching process
ID, native START/CLOSED markers and exact fixture events.
The direct shell scenario requires the approved runner.

Reproduce from the previously validated 0.0.23 module:
```bash
vega project generate --template helloWorld --name CaresManagedScopedNavigationProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedScopedNavigationProbe
(
  cd .vega-local/CaresManagedScopedNavigationProbe
  mkdir -p assets ui
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedScopedNavigationProbe.tsx NativeModuleCheck.tsx
  cp ../../src/ui/{ScopedNavigationScreen.tsx,scopedNavigation.ts,PhotoViewer.tsx,viewerLifecycle.ts,strings.ts,gallery.ts,galleryThumbnailWindow.ts} ui/
  cp -R ../../src/immich .
  python3 ../../tests/vega_scoped_fixture.py constants ScopedFixtureExpected.ts
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.23.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
PYTHONPATH=tests python3 -c 'from run_native_lifecycle_probe import verify_managed_packages;verify_managed_packages(managed_formats=True,managed_scoped_navigation=True)'
```

All three release builds and VPT manifest/ABI/exact module/
isolated CA checks passed. The remote UI runner checks that
the Appium port is unused, requires explicit approval before
preflight, verifies the exact current main package hash and
restores that package after teardown. No screenshots are
captured. The new runner is prepared but has not been
executed; focus paths and native renderer behavior must be
validated in the actual emulator. Intended command after
separate approval of possible local preference loss:
```bash
python3 tests/run_scoped_bridge_probe.py .vega-local/scoped-navigation-run --navigation --allow-main-reinstall
```

The navigation UI candidate is not the final app design.
Multi-page navigation is host-tested only; the fixed native
fixture contains one page of twelve photos. This run will
not establish prolonged memory stability or physical-device
behavior. The separate extended rendering test remains a
future task. No installation, main-app source, production
trust, native library, real server, personal images, live
login or cache-specific investigation changed. The previous
main component was confirmed still VISIBLE (PID 1664180)
with no diagnostic or reverse mapping. Remote CI completion
was not checked.

### Scoped application navigation: Vega runtime result

After explicit approval of possible local demo preference loss,
the previously validated navigation package ran on the ARM64
simulated TV using the unchanged native 0.0.23 module. All
three VPT package checks passed again. The runner completed
with exit code zero. The actual Appium remote input and focus
checks produced all five expected UI markers in PID 1670834:

- Full twelve-photo gallery rendered.
- Photo selection and previous-photo navigation succeeded.
- Slideshow advanced, paused beyond the ten-second interval,
  resumed and advanced again.
- Remote Back restored gallery focus to photo 3.
- Remote Back closed the session in the same process.

The independent HTTPS fixture recorded exactly 28 ordered
thumbnail requests (12 initial gallery, 4 viewer, 12 restored
gallery). Both application START/CLOSED markers matched the
UI test PID. The initial Appium readiness poll reported a
connection refusal before the listener became ready; subsequent
setup and the entire scenario succeeded. No screenshots were
captured. The independent result verifier passed again after
teardown.

The diagnostic was removed and the exact quality-enabled main
package (SHA-256 d5a83a52e0c12d4fc6ff2c927abe91461b9c6900d85ff07d92eca7b89978f710)
was restored with the official Vega CLI. Independent checks
confirmed main component VISIBLE (PID 1671723), no installed
diagnostic, no Appium listener and no reverse mapping.
Local preference retention was not independently verified.

This is a finite synthetic, single-page, thumbnail-quality
navigation test. It does not validate multi-page remote
navigation, larger-preview slideshow quality, background
behavior during this scenario, prolonged memory stability or
physical hardware. No additional memory measurements were
taken. Production app wiring, trust policy, live-login flag,
native library and actual Immich server remain unchanged.
The next development target is a longer synthetic gallery/
viewer rendering workload with the existing memory guard,
before considering production integration.

### Extended scoped gallery/viewer rendering (built, not executed)

The extended scoped-gallery-long mode reuses the successful
scoped-gallery-render consumer, with an explicit six-round
entry point. The ordinary one-round workload remains the
default. No production source, native module, dependency,
endpoint whitelist, trust policy or byte budget is changed.
The same twelve 250-square synthetic PNGs and two 720-square
preview patterns are used throughout. The test begins with
a version request and baseline, loads a full gallery and
checks the version again, then repeats the following six times:
switch to viewer, render both previews, switch back and render
the full gallery. Focus changes within a loaded gallery must
not trigger extra transfers. Each native file fingerprint,
unique path and matching renderer callback must be checked
by the existing consumer. Expected totals are seven gallery
displays (84 thumbnails), twelve previews, 98 HTTPS requests
including the two version requests, 96 unique image paths,
96 individual file releases, twelve checked scope switches
and one successful session close.

The independent fixture verifier accepts only the fixed
one-round or six-round sequence. The extended mode requires
the exact 22 ordered phases: baseline, gallery-1, two viewer
phases and the next gallery phase per round, cleared and
idle-late. The official PSS monitor records samples through
the run and measures the median in each phase. The existing
guard aborts when a measured phase median exceeds baseline
by more than 150000 raw units or exceeds three times baseline.
This is a diagnostic phase-median threshold, not a continuous
peak-memory limit or an Amazon production budget. The
runner retains same-PID and visibility checks, exact request
and marker checks, and existing cleanup behavior. No heap
profile is admitted for this extended mode.

The six rounds are a bounded engineering test choice, not
a comprehensive long-term or real-library workload. Repeated
synthetic pictures, normal foreground operation and short
idle phases do not cover actual multi-page navigation,
different real-world image sizes, background recovery or
hours of slideshow use. A successful result would not by
itself establish cache eviction or release readiness.

Build from the previously validated 0.0.23 module:
```bash
vega project generate --template helloWorld --name CaresManagedScopedLongGalleryProbe \
  --packageId com.manantra.immichvegatv.netprobe \
  --outputDir .vega-local/CaresManagedScopedLongGalleryProbe
(
  cd .vega-local/CaresManagedScopedLongGalleryProbe
  mkdir -p assets ui
  cp ../cares-managed-formats-tls/server.pem assets/transport-probe-ca.pem
  cp ../../tests/NativeManagedScopedGalleryProbe.tsx .
  cp ../../tests/NativeManagedScopedLongGalleryProbe.tsx NativeModuleCheck.tsx
  cp ../../src/ui/{PhotoViewer.tsx,viewerLifecycle.ts,strings.ts,gallery.ts,galleryThumbnailWindow.ts} ui/
  cp -R ../../src/immich .
  python3 ../../tests/vega_scoped_fixture.py constants ScopedFixtureExpected.ts
  printf '%s\n' "export {default, default as App} from '../NativeModuleCheck';" > src/App.tsx
  vega project update-manifest --os-min 2.0 --os-version 2.0
  # Only in the disposable consumer, set metro.config.js's config to
  # {resolver: {useWatchman: false}} as in earlier probes.
  npm install --no-audit --no-fund ../transport-module-package/amazon-devices-immichtransportprobe-0.0.23.tgz
  ./node_modules/.bin/tsc --noEmit --skipLibCheck
  npm run build:release -- --reset-cache
)
PYTHONPATH=tests python3 -c 'from run_native_lifecycle_probe import verify_managed_packages;verify_managed_packages(managed_formats=True,managed_scoped_long_gallery=True)'
```

All 184 TypeScript tests, 34 targeted Python tests, the scoped
native host regression, installed SDK typecheck, three consumer
release builds and VPT manifest/ABI/exact native module/isolated
CA checks passed. The added verifier regression checks the
long phase/event sequence, refusal of truncated, reordered
and extra events, exact workload sizes and refusal to run
without approval or with a heap profile.

The extended package is prepared but has not been installed
or run. The new mode requires separate approval of possible
local main-app preference loss before execution, and verifies
and restores the exact current quality-enabled main package.
After approval the intended command is:
```bash
python3 tests/run_managed_memory_controls.py .vega-local/scoped-long-gallery-run scoped-gallery-long pss --allow-main-reinstall
```

No actual emulator memory measurements, personal images or
real server requests were made in this step. The main app
was confirmed still installed, with no diagnostic package
or reverse mapping. A running main component was not observed
at the final check. The production login gate remains closed.
No previously blocked cache investigation was repeated.
Remote CI completion was not checked.

### Extended scoped gallery/viewer rendering: Vega runtime result

After explicit approval of possible local demo preference loss,
the previously validated scoped-gallery-long package ran on
the ARM64 simulated TV. All three VPT package checks passed
again. The runner completed with exit code zero (PID 1675994,
310.74 seconds including setup and teardown). All seven
gallery displays and twelve viewer displays reached their
matching readiness conditions. The independent HTTPS fixture
confirmed exactly 98 ordered requests (84 thumbnails, twelve
previews and two version responses). The existing consumer
confirmed 96 unique image paths, 96 individual releases,
twelve checked scope switches and one successful session
close. Focus updates did not require extra transfers.
All 22 ordered phases and the terminal ALL PASS marker were
independently verified in the same process.

| Phase | PSS raw units | Native heap raw units |
| --- | ---: | ---: |
| Baseline | 91786 | 2894 |
| Gallery 1 | 102632 | 3758 |
| Viewer 1 | 109512 | 3774 |
| Viewer 2 | 111398.5 | 3774 |
| Gallery 2 | 115508.5 | 4018 |
| Viewer 3 | 118977 | 4038 |
| Viewer 4 | 121240.5 | 4038 |
| Gallery 3 | 124756.5 | 4222 |
| Viewer 5 | 127932.5 | 4238 |
| Viewer 6 | 135080 | 4242 |
| Gallery 4 | 135440 | 4442 |
| Viewer 7 | 138657 | 4462 |
| Viewer 8 | 142201 | 4462 |
| Gallery 5 | 143015.5 | 4650 |
| Viewer 9 | 146605 | 4666 |
| Viewer 10 | 150156.5 | 4670 |
| Gallery 6 | 150700.5 | 4870 |
| Viewer 11 | 153921 | 4890 |
| Viewer 12 | 154013 | 4890 |
| Gallery 7 | 154940 | 5082 |
| Cleared | 154957 | 5098 |
| Idle late | 154957 | 5098 |

There were 308 phase samples. The initial full gallery adds
10846 raw PSS units (+11.8%); idle-late PSS adds 63171
(+68.8%). Native heap increases from 2894 to 5098. The
diagnostic phase-median guard did not trigger. Compared with
the short test (+30.8% idle-late), the additional rounds
retain considerably more process memory. Later rounds show
smaller increments, but PSS does not return toward baseline
after the sources and files have been released. These
observations establish neither a memory leak nor a bounded
long-term plateau. They are insufficient to enable real
login or claim production readiness. No cache eviction or
physical-device behavior was measured.

The diagnostic was removed and the exact quality-enabled main
package (SHA-256 d5a83a52e0c12d4fc6ff2c927abe91461b9c6900d85ff07d92eca7b89978f710)
was restored with the official Vega CLI. Independent checks
confirmed main component VISIBLE (PID 1730376), no installed
diagnostic, no scoped memory monitor and no reverse mapping.
Local preference retention was not independently verified.

Next investigate retained memory with matched synthetic
controls that separate transport/ownership from rendering,
without retrying the previously blocked cache-specific test.
The original native module, production app wiring, trust
policy, server settings and live-login gate remain unchanged.
Real thumbnails, longer real navigation and physical hardware
remain untested.

### Matched non-rendering scoped ownership control (built, not run)

The new `scoped-gallery-ownership-long` consumer uses the
same six-round synthetic workload, module 0.0.23, HTTPS
fixture, file fingerprints, gallery owner, viewer lifecycle
owner, per-scope limits, unique paths, release accounting
and 22 ordered phases as `scoped-gallery-long`. It must
produce the same 98 ordered requests, 96 unique image
paths and releases, twelve scope switches and one close.
The gallery acknowledges ready file leases without mounting
Image views; the viewer uses createViewerLifecycle and
acknowledges a validated preview file lease without mounting
PhotoViewer or a native Image. Text placeholders replace
images. Readiness is lease readiness, not proof of decoding.
This is a matched workload, not an identical renderer or
timing control: UI allocations and time to readiness differ.
A difference in retained PSS would implicate the rendering
path but cannot identify a specific cache, prove a leak, or
separate all native transport and JS ownership allocations.

Build using the same official Vega project generation and
staging commands documented for the extended rendering
consumer, with project name CaresManagedScopedOwnershipProbe
and NativeManagedScopedOwnershipProbe.tsx as NativeModuleCheck.tsx.
The shared NativeManagedScopedGalleryProbe.tsx is copied as
before, including the unchanged default rendering branch.
The explicit PSS profile, phase-median guard, fixture and
same-PID checks, simulator-only admission and possible
main-app reinstall approval remain mandatory.

All 184 TypeScript tests, 25 targeted Python tests, scoped
native host regression and installed SDK typecheck passed.
The release build completed successfully (exit code zero).
Official VPT manifest/ABI, identical native module and
isolated fixture CA checks passed for all three architectures.
Diagnostic VPKG SHA-256 values:
- aarch64: 7d132643f1d9536a2f55286ddef5190cda0b5712647710ac00741447b3428378
- armv7: c694a4f3bc133b646c80d4e580579d2cb155f86f11082e4aa5d257a4e6df0da7
- x86_64: ab6a1b6f5a9717d9481df190dc0c3760a0f50755574766a547c6f96ab6a1d306

The read-only runtime preflight refused to proceed because
VDA reported two devices (emulator-5554 and emulator-5556).
The existing single-disposable-TV restriction was preserved;
no device was disconnected, installed, removed or reset.
The exact main restore VPKG hash was independently verified.
No new PSS measurements exist. Runtime execution requires
resolving the device ambiguity and separate approval of
possible local main-app preference loss. Once both are
resolved, the intended command is:

```bash
python3 tests/run_managed_memory_controls.py .vega-local/scoped-ownership-run scoped-gallery-ownership-long pss --allow-main-reinstall
```

No production code, server settings or login gate changed.
No cache-specific blocked investigation was repeated.
Remote CI has not been checked.

#### Explicit device routing for parallel development

The previously blocked extra VDA device was independently
identified as the local Android TV emulator (emulator-5556,
sdk_google_atv64_arm64). It was left running and unchanged.
The managed-memory runner now explicitly selects the
verified Vega ARM64 simulated TV emulator-5554 for every
VDA shell command, installation, launch, restoration and
existing device operation; the official memory monitor
already selects that serial. The preflight additionally
checks VDA serial, Vega OS, profile, simulated status and
architecture. An additional device is admitted only if it
matches the specific known Android TV emulator in the
read-only Android ADB device listing. Unknown, duplicate,
offline or missing targets remain rejected. No global
disconnect or server restart is used.

The six memory-control and seven scoped-fixture Python
tests passed, including explicit target command construction
and rejection of unexpected additional devices. The
read-only preflight passed with both emulators connected.

### Matched scoped ownership control: Vega runtime result

The serial-bound ownership-only control completed successfully
on the ARM64 simulated TV (PID 1742622; runner exit zero,
310.79 seconds including setup and teardown). All three
diagnostic VPKG checks passed again. The independent fixture
and same-PID markers were reverified from retained logs:
98 ordered requests, 22 ordered phases and terminal ALL PASS.
The shared consumer checks 96 unique image paths, 96 releases,
12 scope switches and one close. All 319 phase samples belong
to the expected process by phase summary. The earlier rendering
reference was also reverified (308 phase samples).

| Phase | Rendering PSS | Ownership PSS |
| --- | ---: | ---: |
| Baseline | 91786 | 91700 |
| Gallery 1 | 102632 | 95553 |
| Viewer 1 | 109512 | 95960 |
| Viewer 2 | 111398.5 | 95750 |
| Gallery 2 | 115508.5 | 98258 |
| Viewer 3 | 118977 | 98126 |
| Viewer 4 | 121240.5 | 98294 |
| Gallery 3 | 124756.5 | 100586 |
| Viewer 5 | 127932.5 | 103694 |
| Viewer 6 | 135080 | 103710 |
| Gallery 4 | 135440 | 103891 |
| Viewer 7 | 138657 | 107036.5 |
| Viewer 8 | 142201 | 107044 |
| Gallery 5 | 143015.5 | 107337 |
| Viewer 9 | 146605 | 110475 |
| Viewer 10 | 150156.5 | 110490 |
| Gallery 6 | 150700.5 | 110679 |
| Viewer 11 | 153921 | 110721 |
| Viewer 12 | 154013 | 110708 |
| Gallery 7 | 154940 | 111232 |
| Cleared | 154957 | 111283 |
| Idle late | 154957 | 111338 |

All values are raw monitor units. Baseline PSS differs by 86
units. Idle-late PSS growth is 63171 (+68.8%) with rendering
versus 19638 (+21.4%) without: a baseline-adjusted difference
of 43533, or 68.9% of the rendering run's retained increase.
Native heap growth is similar (2204 versus 2112, difference
92); OTHER_Uss growth is 63024 versus 19636. Both controls
retain memory in the short idle period. The PSS phase guard
did not trigger. These are separate single-run observations;
different UI allocations and time to readiness are confounds.
The difference implicates the rendering path, not a particular
allocator or cache, and cannot establish a leak, safe plateau,
or a production memory budget.

After cleanup the exact main package was restored. Independent
checks confirmed main component VISIBLE (PID 1797965), no
installed diagnostic, no fixture reverse mapping, no running
memory monitor and both original emulators still connected.
Demo preference retention was not independently verified.
The production login gate, trust policy, native library and
server settings remain unchanged.

Next prepare a bounded renderer-only synthetic comparison
using packaged assets with matching dimensions and lifecycle,
without revisiting the blocked cache-specific experiment.
A repeated-source versus distinct-source control can help
distinguish workload-related retention from repeated mounting,
but is not equivalent to unique downloaded files. Any new
runtime diagnostic retains simulator identity and reinstall
approval requirements. No physical hardware test or live login
has been performed; remote CI has not been checked.

### Renderer-only scoped packaged asset controls (built, not run)

The two new modes, scoped-assets-repeated and
scoped-assets-distinct, render the same sequence of seven
12-tile galleries and twelve single preview views with
the same 22 phase labels and dwell times as the earlier
scoped-gallery-long test. Both packages contain 96 named
PNG assets, generated from the same 14 byte patterns
(twelve 250-square thumbnails and two 720-square previews).
The repeated variant references the same 14 named assets
throughout; the distinct variant references 96 different
named assets with matching bytes in the same display order.
These are distinct packaged names, not proof of distinct
internal renderer cache keys or allocations. Each display
requires matching generation-specific onLoad callbacks,
size checks and an exact total of 96 ready images. Neither
variant imports the native transport module or opens an
Immich session. No fixture reverse mapping is created, and
the independent fixture must receive zero requests. The
existing PSS guard, explicit verified-device routing,
same-PID checks and exact main-app restoration are retained.

The comparison isolates packaged image rendering from
download and lease operations, but does not reproduce
the unique downloaded file URI behavior, the gallery owner
or PhotoViewer component. The simplified view tree and
different loading times are limitations. It does not test
cache eviction or establish a production memory budget.

Reproduce using the official Vega project generator:
```bash
for project in ScopedRepeatedAssetsProbe ScopedDistinctAssetsProbe; do
  vega project generate --template helloWorld --name "$project" \
    --packageId com.manantra.immichvegatv.netprobe \
    --outputDir ".vega-local/$project"
  (
    cd ".vega-local/$project"
    cp ../../tests/NativeScopedAssetRenderProbe.tsx .
    python3 ../../tests/scoped_render_assets.py .
    if [ "$project" = ScopedDistinctAssetsProbe ]; then
      printf '%s\n' "import React from 'react'; import Probe from '../NativeScopedAssetRenderProbe'; export function App(){return <Probe distinct/>;} export default App;" > src/App.tsx
    else
      printf '%s\n' "export {default, default as App} from '../NativeScopedAssetRenderProbe';" > src/App.tsx
    fi
    vega project update-manifest --os-min 2.0 --os-version 2.0
    cp ../CaresManagedScopedOwnershipProbe/metro.config.js metro.config.js
    npm install --no-audit --no-fund
    ./node_modules/.bin/tsc --noEmit --skipLibCheck
    npm run build:release -- --reset-cache
  ) || exit
done
```

All 184 TypeScript tests and 15 targeted Python tests
passed. The asset generator test checks every named image,
the 14 byte patterns and refusal to overwrite. Runner
tests check matching phases, zero fixture requests and
approval/profile admission. Both SDK typechecks and both
release builds passed after correcting the distinct entry
point's named App export. The official VPT checks passed
on all six packages: zero manifest errors, correct identity,
all 96 PNGs individually byte-verified, no packaged native
libraries or certificates. A native ABI success marker is
not required for these packages because they have no
native libraries. The VPT unpack output is inspected under
the package-stem directory. The read-only serial-bound
emulator preflight passed with both emulators connected.

The packages have not been installed or executed. Each
runtime requires approval of possible local preference
loss during restoration of the main app. Intended commands
(run sequentially, not concurrently):
```bash
python3 tests/run_managed_memory_controls.py .vega-local/scoped-asset-render-run scoped-assets-repeated pss --allow-main-reinstall
python3 tests/run_managed_memory_controls.py .vega-local/scoped-asset-render-run scoped-assets-distinct pss --allow-main-reinstall
```

No new PSS results yet; production wiring, server settings,
native library and login gate remain unchanged. No remote
CI or physical hardware testing has been performed.

#### Offline comparison of completed controls

The new tests/compare_scoped_renderer_memory.py utility
compares phase-aligned completed PSS runs in raw monitor
units. It validates each profile, phase sequence, same
process, sample count, numeric values, terminal markers
and independent fixture events before calculating baseline-
adjusted differences. Comparison requires distinct fresh
processes and matched modes. It does not infer cache behavior
or leak status. The two regression tests passed, including
refusal of incomplete or invalid data. The existing scoped
rendering and ownership reference runs were independently
rechecked; their idle-late PSS delta difference remains
43533 raw units.

For the new asset runs, once both have completed:
```bash
python3 tests/compare_scoped_renderer_memory.py \
  --scoped-assets-repeated .vega-local/scoped-asset-render-run/scoped-assets-repeated \
  --scoped-assets-distinct .vega-local/scoped-asset-render-run/scoped-assets-distinct
```

The comparison utility is offline and does not change the
currently running diagnostics or emulator state.

### Renderer-only scoped packaged assets: Vega runtime results

Both explicitly approved controls ran sequentially on the
verified ARM64 Vega simulated TV. The combined runner
completed with exit code zero (609.02 seconds including
validation, setup and teardown). All six packages were
validated again. Repeated assets PID 1806544 and distinct
assets PID 1859233 each completed 22 ordered phases and
the terminal ALL PASS marker, including 96 generation-
checked ready images per run. Both independent fixtures
received zero requests. The offline comparison utility
reverified all four completed scoped runs. The repeated
and distinct controls contributed 317 and 314 phase
samples, respectively.

| Phase | Repeated PSS | Distinct PSS |
| --- | ---: | ---: |
| Baseline | 83879 | 70553 |
| Gallery 1 | 92427 | 80128 |
| Viewer 1 | 96251 | 83929 |
| Viewer 2 | 99921 | 90277 |
| Gallery 2 | 100402.5 | 92729 |
| Viewer 3 | 100591 | 95911 |
| Viewer 4 | 100721 | 98080 |
| Gallery 3 | 101178 | 99528 |
| Viewer 5 | 101337 | 103214 |
| Viewer 6 | 101473 | 106353 |
| Gallery 4 | 101935 | 107549 |
| Viewer 7 | 102075 | 111221 |
| Viewer 8 | 102216.5 | 113877 |
| Gallery 5 | 102666.5 | 116053 |
| Viewer 9 | 102819 | 118976.5 |
| Viewer 10 | 103027 | 121433 |
| Gallery 6 | 103486.5 | 123367.5 |
| Viewer 11 | 103629 | 127060 |
| Viewer 12 | 103767 | 129965 |
| Gallery 7 | 104230 | 129169 |
| Cleared | 104290 | 129233 |
| Idle late | 104351 | 129285 |

All values are raw monitor units. Idle-late growth is
20472 (+24.4%) with reused names and 58732 (+83.2%)
with distinct names. Baseline-adjusted delta difference
is 38260; distinct-name growth is 2.87 times repeated-name
growth. Repeated-name growth after gallery 2 is 3948.5,
versus 36556 with distinct names. Native heap growth is
580 versus 652. OTHER_Uss growth is 20436 versus 58296;
OTHER_Rss growth is 20796 versus 59496. Neither PSS guard
triggered. Both runs retain memory after views are cleared.

The starting PSS differs by 13326 raw units despite
similar starting RSS (142552 versus 142528). The run order,
separate processes and different sharing conditions are
confounds; the baseline-adjusted absolute change is more
informative than the percentages alone. These single-run
observations support a source-identity-related rendering
retention hypothesis without transport, but establish
neither cache keys, cache eviction behavior, a leak, nor
a safe long-term plateau. Distinct asset names are not
equivalent to downloaded file paths. No persistent image
cache, source path reuse, weaker privacy policy or
production integration is justified by these data alone.

The main app was restored after both runs. Independent
checks confirmed main component VISIBLE (PID 1913424),
no installed diagnostic, no fixture reverse mapping or
running memory monitor, and both original emulators
still connected. Demo preference retention was not
independently verified. The login gate remains closed.

Next evaluate a bounded source-lifetime design against the
existing privacy, invalidation and ownership requirements
before any implementation or new runtime experiment.
Do not retry the blocked cache-specific test, reuse a
path for changed content, or assume renderer eviction
from file deletion. Physical hardware and live-server
behavior remain untested. The full machine-readable
offline comparison is in the ignored local artifact
.vega-local/scoped-all-memory-comparison.json.

### Source lifetime review and bounded focus-window alternative

Retaining the current gallery across a viewer transition
would violate the existing mutually exclusive native scope
contract. Native switchScope clears the prior private store;
JS invalidates the old generation, releases its leases and
waits for the worker terminal before opening the next scope.
Keeping both stores would require new native admission,
aggregate capacity, recovery and invalidation design. The
current Photo metadata has no validated image revision or
authorization freshness signal, and the transport does not
expose conditional thumbnail revalidation. Asset ID alone
does not establish unchanged or still-authorized content.
Do not reuse released paths, overwrite a path with changed
content, or retain images across session/background/refresh
boundaries. The prior rendering measurements do not justify
changing those guarantees or establish OS cache eviction.

The lower-risk next experiment uses the existing two-image
gallery focus-window owner without extending any lease
lifetime. The twelve cards remain but only the focused
thumbnail and its neighbor have image sources. The full
gallery branch remains the default in the shared test.
The new scoped-gallery-focus-long mode uses the same
synthetic fixture, six scope-switch rounds, actual viewer,
preview quality and 22 ordered phases as scoped-gallery-long.
At every gallery visit it loads focus 0 and neighbor 1,
then focus 11 and neighbor 10, waiting for the matching
renderer callbacks after each change. The diagnostic
enforces at most two held gallery files, existing native
byte budgets and exact release-before-switch accounting.
Expected: 28 thumbnails, 12 previews, 2 version requests,
40 unique image paths, 40 individual releases, 12 switches
and one close. Compared to the full gallery's 96 images,
this is 58.3% fewer acquired image paths in this particular
navigation sequence. It is not a matched image workload:
ten gallery cards have placeholders, and rapid sequential
focus movement may create additional paths. This is a
UX/memory tradeoff to evaluate, not an adopted production
design. It neither increases retention nor establishes
bounded decoded memory.

The new host integration test exercises the actual scoped
JS adapter with a mocked native module for the full six
rounds, two-file gallery peak, exact 42 starts, 40 distinct
paths/releases, and scope transitions. The mock directory
generator was corrected to keep the six-character suffix
valid after ten switches. All 185 TypeScript tests passed.
The 32 targeted Python tests (scoped fixture, memory runner,
asset generator, comparison, lifecycle, monitor) passed.
The comparison utility explicitly labels the focus versus
full-gallery workload difference. The native host scoped
session regression passed. The official SDK typecheck,
release builds and VPT native module/identity/isolated CA
checks passed on all three architectures; read-only
serial-bound preflight also passed.

Build uses the same staging instructions as the extended
scoped gallery probe, with project CaresManagedScopedFocusProbe,
NativeManagedScopedFocusProbe.tsx as NativeModuleCheck.tsx,
the updated shared gallery probe, and the existing module
0.0.23. Package SHA-256:
- aarch64: 460c0922fddb39f34b2497806ff5f27ddbb809786d4befdeac295d62c7d859d8
- armv7: 430d252f3d278bac6937c5513a3f4c56f0ecb672f0fce49e227d14def5cf8727
- x86_64: 1589226654a84a1d2b6bb50b313efd318419e143dbed7352053ea6a1354d0221

No emulator installation or runtime measurement in this step.
After separate approval of possible main-app preference loss:
```bash
python3 tests/run_managed_memory_controls.py .vega-local/scoped-focus-run scoped-gallery-focus-long pss --allow-main-reinstall
python3 tests/compare_scoped_renderer_memory.py \
  --scoped-gallery-long .vega-local/scoped-long-gallery-run/scoped-gallery-long \
  --scoped-gallery-focus-long .vega-local/scoped-focus-run/scoped-gallery-focus-long
```

No production source, server configuration, native module,
trust policy, persistent cache or login gate changed.
Physical-device and remote CI results remain unverified.

### Bounded focus-window control: Vega runtime result

The approved scoped-gallery-focus-long run completed on
the verified ARM64 simulated TV (PID 1973139; runner exit
zero; 312.21 seconds including setup and teardown). All
three VPT checks passed. The independent fixture confirmed
42 ordered requests (28 thumbnails, 12 previews and two
version requests). The consumer confirmed 40 unique paths
and individual releases, twelve scope switches and one
close. All 22 phase labels and terminal ALL PASS marker
were reverified with the offline comparison tool, with
314 phase samples from the same process.

| Phase | Full gallery PSS | Focus-window PSS |
| --- | ---: | ---: |
| Baseline | 91786 | 91815 |
| Gallery 1 | 102632 | 98797 |
| Viewer 1 | 109512 | 105827 |
| Viewer 2 | 111398.5 | 107734 |
| Gallery 2 | 115508.5 | 109484.5 |
| Viewer 3 | 118977 | 112941 |
| Viewer 4 | 121240.5 | 115204 |
| Gallery 3 | 124756.5 | 117554 |
| Viewer 5 | 127932.5 | 124477 |
| Viewer 6 | 135080 | 126785 |
| Gallery 4 | 135440 | 128143.5 |
| Viewer 7 | 138657 | 131142 |
| Viewer 8 | 142201 | 133240 |
| Gallery 5 | 143015.5 | 133462 |
| Viewer 9 | 146605 | 137037.5 |
| Viewer 10 | 150156.5 | 139072 |
| Gallery 6 | 150700.5 | 139290 |
| Viewer 11 | 153921 | 142860.5 |
| Viewer 12 | 154013 | 144534 |
| Gallery 7 | 154940 | 144749.5 |
| Cleared | 154957 | 144760 |
| Idle late | 154957 | 144760 |

Raw monitor units. Baseline PSS differs by 29. Idle-late
growth is 52945 (+57.7%) for the focus window, versus
63171 (+68.8%) for the full gallery: a reduction of 10226
raw units (16.2% of full-gallery growth), despite 58.3%
fewer acquired image paths. Native heap growth is 2288
versus 2204 (84 greater for focus). OTHER_Uss and OTHER_Rss
growth are 52804 and 53420, respectively. Neither guard
triggered. Both retain memory after sources are cleared.
A focus shift loads two fresh sources, so the results do
not represent arbitrary remote navigation.

The focus-window UX tradeoff is not recommended as the
default: ten placeholders and fewer loaded thumbnails
do not eliminate the retained-memory problem. Preserve
the full-gallery candidate, without promoting it into
production. The unchanged twelve preview loads appear
worth investigating separately; this different-workload
comparison cannot attribute all residual growth to previews.
The next design review should assess an explicit
thumbnail-quality viewer comparison, with the same full
gallery, source ownership and request count, before
any change to default image quality. Lower-quality viewing
may be undesirable, and no renderer eviction or safe
memory plateau has been established.

All five completed runs were reverified, totaling 110
phase summaries and 1572 phase samples. Machine-readable
comparison: .vega-local/scoped-five-memory-comparison.json.
The exact main package was restored; independent checks
confirmed main VISIBLE (PID 2029847), no installed
diagnostic, no reverse mapping, no running memory monitor
and both original emulators connected. Demo preference
retention was not independently checked. No production
code, server settings, trust policy, native library or
login gate changed. No cache-specific blocked experiment
was repeated. Real hardware and remote CI remain unverified.

### Full-gallery thumbnail-quality viewer control

The new scoped-gallery-thumbnail-long diagnostic preserves
the full twelve-card gallery, focus behavior, actual
PhotoViewer component, six switch rounds and 22 phase
labels of scoped-gallery-long. It explicitly requests
thumbnail quality for the twelve viewer displays instead
of preview. The existing viewer thumbnail transfer cap
is 2 MiB (rather than 6 MiB for preview); gallery caps
and scope exclusivity are unchanged. The native wrapper
rejects unexpected viewer routes, checks the exact fixture
byte lengths and SHA-256 fingerprints, and requires unique
paths, explicit individual release and exact scope/close
accounting. The unchanged PhotoViewer onLoad readiness
callback is not an independent decoded pixel measurement.

The fixture provides 250-square thumbnails and 720-square
previews. All 84 gallery requests are unchanged; the twelve
viewer requests are explicit thumbnails, for 96 image
requests and two versions, 96 unique paths and releases,
12 switches and one close. The synthetic viewer pixel
count is reduced by 87.9% per image. The total expected
encoded image body bytes change from 34451268 to 18031968.
The thumbnail and preview fixture bytes also differ in
content and encoding; this is a quality/workload comparison,
not an isolated decoder-allocation test. Real Immich
thumbnail/preview dimensions and compression may differ.
The reduced-quality choice is diagnostic only: no automatic
downgrade, source retention, persistent caching or production
default change is introduced.

All 186 TypeScript tests passed, including a full six-round
mock-native integration with explicit thumbnail quality
and the 2 MiB viewer admission cap. All 34 targeted Python
tests passed (fixture, comparison, managed controls,
asset generator, lifecycle, monitor). The independent
fixture verifier rejects the preview sequence for this
mode, missing, reordered or extra events; approval and PSS
admission guards are tested. The comparison tool labels
the same image count but changed viewer quality. Native
host scoped-session regression passed.

Build uses the same official SDK staging steps as the
focus-window control, with project CaresManagedScopedThumbnailProbe
and NativeManagedScopedThumbnailProbe.tsx as NativeModuleCheck.tsx.
The existing module 0.0.23 and isolated synthetic CA are
unchanged. The SDK typecheck passed.

After package validation and separate approval of possible
main-app preference loss, run:
```bash
python3 tests/run_managed_memory_controls.py .vega-local/scoped-thumbnail-run scoped-gallery-thumbnail-long pss --allow-main-reinstall
python3 tests/compare_scoped_renderer_memory.py \
  --scoped-gallery-long .vega-local/scoped-long-gallery-run/scoped-gallery-long \
  --scoped-gallery-thumbnail-long .vega-local/scoped-thumbnail-run/scoped-gallery-thumbnail-long
```

No new emulator measurement, physical hardware test,
production integration or real login in this step.

Both release build and all three VPT identity/native module/
isolated CA checks passed. Read-only serial-bound emulator
preflight passed. The packages are built, not installed.

### Full-gallery thumbnail viewer: Vega runtime result

The approved scoped-gallery-thumbnail-long run completed
on the verified ARM64 simulated TV (PID 2035543, runner
exit zero, 315.88 seconds including setup and teardown).
All three package checks passed. The independent fixture
confirmed 98 ordered requests (96 thumbnail images and
two version requests); the diagnostic confirmed 96 unique
paths and releases, 12 scope switches and one close.
All 22 phases and the terminal ALL PASS marker were
reverified, with 308 same-process phase samples.

| Phase | Preview viewer PSS | Thumbnail viewer PSS |
| --- | ---: | ---: |
| Baseline | 91786 | 78470 |
| Gallery 1 | 102632 | 88432 |
| Viewer 1 | 109512 | 89280 |
| Viewer 2 | 111398.5 | 89793.5 |
| Gallery 2 | 115508.5 | 94692 |
| Viewer 3 | 118977 | 95532 |
| Viewer 4 | 121240.5 | 96004 |
| Gallery 3 | 124756.5 | 100048 |
| Viewer 5 | 127932.5 | 99980 |
| Viewer 6 | 135080 | 99907 |
| Gallery 4 | 135440 | 103124 |
| Viewer 7 | 138657 | 103380 |
| Viewer 8 | 142201 | 103625.5 |
| Gallery 5 | 143015.5 | 106809 |
| Viewer 9 | 146605 | 107076 |
| Viewer 10 | 150156.5 | 107328 |
| Gallery 6 | 150700.5 | 110800 |
| Viewer 11 | 153921 | 111064 |
| Viewer 12 | 154013 | 111312 |
| Gallery 7 | 154940 | 114476 |
| Cleared | 154957 | 114492 |
| Idle late | 154957 | 114511 |

Raw monitor units. Thumbnail viewer idle-late growth is
36041 (+45.9%) versus 63171 (+68.8%) for preview: 27130
less, or a 42.9% reduction in absolute growth. Native
heap growth is nearly identical (2200 versus 2204).
OTHER_Uss growth is 35556 versus 63024, OTHER_Rss 36996
versus 63640. Initial RSS is almost identical, while
baseline PSS differs by 13316. Compare absolute deltas
rather than relative percentages alone. Neither guard
triggered. Both retain memory after sources are removed.
Different image content, encoded sizes, decoded sizes
and separate process conditions prevent attributing the
entire delta to decoded resolution alone.

Preserve the full-gallery design and existing explicit
quality selection. The lower-quality option has measurable
benefit in this workload but is not a lasting plateau or
a reason to silently downgrade all images. The 250-square
test thumbnail is a substantial visible quality tradeoff
on a TV. The next design review should assess whether
the official image pipeline provides a documented,
supported decode-size or intermediate-quality option
that preserves useful image detail without altering
trust or ownership boundaries. Do not retry the blocked
cache experiment or assume a production memory budget.

All six completed comparisons were independently
reverified (132 phases, 1880 phase samples).
Local report: .vega-local/scoped-six-memory-comparison.json.
The exact main package was restored. Independent checks
confirmed main VISIBLE (PID 2085048), no installed
diagnostic, no reverse mapping on fixture port 18786,
no running memory monitor and both original emulators
connected. Local demo preference retention was not
independently checked. No production code, server
configuration, native module, trust policy or live-login
gate changed. Physical hardware and remote CI remain
unverified.

### Documented Vega resize-method control

Reviewed the official React Native Vega 0.83 Image reference
(https://www.developer.amazon.com/docs/react-native-vega/0.83/image)
and Vega 2.0 native ResizeMethod reference
(https://developer.amazon.com/docs/vega-native-api/2.0/structs.ResizeMethod.com_amazon_kepler_uitoolkit_view)
on 2026-12-04. They describe the supported resize method
as resizing encoded images before decoding, rather than
merely scaling at display. The installed React Native
0.83.0 generated ImageProps declarations also accept
resizeMethod. resizeMultiplier is documented for Android
only and is not used. Neither reference provides an exact
decoded-size guarantee, a memory budget or cache-eviction
guarantee for this workload.

The new scoped-gallery-resize-long diagnostic explicitly
passes resizeMethod="resize" to every gallery Image and
the real PhotoViewer. PhotoViewer accepts an optional
resizeMethod prop; existing production callers omit it
and retain the platform default. No production call site,
quality setting, native transport or file lifetime changes.
No additional dependency, resizeMultiplier, native cache
API, persistent cache or renderer reset is introduced.

Compare against scoped-gallery-long with default resize
behavior: same 84 gallery thumbnails (250-square), twelve
720-square previews, two version requests, identical
fixture byte fingerprints and counts, 96 unique paths and
individual releases, 12 switches, one close, identical
view geometry and 22 phase labels. This changes resize
behavior for both gallery and viewer together, not a
factorial comparison. The existing onLoad callbacks
confirm rendering readiness, not decoded pixel sizes.
Auto may already choose resizing, so a measurable
benefit is not guaranteed. A single comparison cannot
establish a long-term plateau or prove image quality.

The independent verifier rejects truncated, reordered,
extra and thumbnail-viewer request sequences and wrong
mode markers. PSS and approval gates are retained. The
comparison utility identifies the identical bytes/counts
and explicit resize change. All 186 TypeScript and 36
targeted Python tests passed; the native scoped-session
host regression also passed.

Build uses the same official SDK staging steps as the
thumbnail viewer control, with CaresManagedScopedResizeProbe,
NativeManagedScopedResizeProbe.tsx as NativeModuleCheck.tsx,
the updated shared gallery probe and PhotoViewer, and
the existing module 0.0.23.

After successful package verification and separate
approval of possible main-app preference loss:
```bash
python3 tests/run_managed_memory_controls.py .vega-local/scoped-resize-run scoped-gallery-resize-long pss --allow-main-reinstall
python3 tests/compare_scoped_renderer_memory.py \
  --scoped-gallery-long .vega-local/scoped-long-gallery-run/scoped-gallery-long \
  --scoped-gallery-resize-long .vega-local/scoped-resize-run/scoped-gallery-resize-long
```

No new emulator installation, real images, real login,
server settings, native module or trust changes. The
previously blocked cache-specific experiment is not
revisited. Physical-device and remote CI results remain
unverified.

SDK typecheck, release build and all three VPT identity/
native module/isolated CA checks passed. Read-only
serial-bound preflight passed. Packages built, not installed.

### Explicit resize method: Vega runtime result

The approved scoped-gallery-resize-long diagnostic completed
on the ARM64 simulated TV (PID 2180990, runner exit zero,
328.80 seconds including setup and teardown). All three
VPT checks passed. The independent fixture confirmed the
same 98 ordered requests as scoped-gallery-long. The
consumer confirmed 96 unique image paths and individual
releases, twelve switches and one close. All 22 phases and
terminal ALL PASS were reverified with 292 phase samples.

| Phase | Default PSS | Explicit resize PSS |
| --- | ---: | ---: |
| Baseline | 91786 | 91719 |
| Gallery 1 | 102632 | 102779.5 |
| Viewer 1 | 109512 | 116585 |
| Viewer 2 | 111398.5 | 128320 |
| Gallery 2 | 115508.5 | 131034.5 |
| Viewer 3 | 118977 | 141215.5 |
| Viewer 4 | 121240.5 | 148680.5 |
| Gallery 3 | 124756.5 | 149273 |
| Viewer 5 | 127932.5 | 161804.5 |
| Viewer 6 | 135080 | 158529 |
| Gallery 4 | 135440 | 152840.5 |
| Viewer 7 | 138657 | 162771 |
| Viewer 8 | 142201 | 162769 |
| Gallery 5 | 143015.5 | 157209 |
| Viewer 9 | 146605 | 167837 |
| Viewer 10 | 150156.5 | 167886 |
| Gallery 6 | 150700.5 | 162030.5 |
| Viewer 11 | 153921 | 170647 |
| Viewer 12 | 154013 | 175116 |
| Gallery 7 | 154940 | 175305 |
| Cleared | 154957 | 175321 |
| Idle late | 154957 | 175291.5 |

Raw monitor units. Baseline PSS differs by 67. Explicit
resize idle-late growth is 83572.5 (+91.1%), versus
63171 (+68.8%) for default: 20401.5 more, or 32.3%
higher absolute growth. OTHER_Uss and OTHER_Rss growth
are 83436 and 84116, versus 63024 and 63640. Native
heap growth is 2160 versus 2204. Neither guard triggered.
Both retain memory after sources are removed. Several
intermediate phases show decreases, but these do not
establish eviction, decoded sizes or a lasting plateau.

Do not adopt explicit resize as the default. This is
one run per condition, with resize changed in both
gallery and viewer, not a factorial experiment. Actual
decoded image quality and native allocation behavior
were not independently measured. Preserve existing
default rendering and explicit quality choice.

All seven comparisons were reverified (154 phases,
2172 phase samples). Local report:
.vega-local/scoped-seven-memory-comparison.json.
The runner restored the exact main package and reported
successful launch. Later independent inspection found the
main package installed but no running main component.
One explicit device-bound launch of the installed app
(no reinstall) succeeded; main was then VISIBLE, PID
2247180. The reason for the earlier absence is unknown;
it is not evidence of a test-process crash. No diagnostic
package, fixture mapping or memory monitor remained.
Both emulators were attached. Demo preference retention
was not independently checked.

Further uncontrolled renderer tuning is not a release
gate substitute. Consolidate the synthetic evidence and
prepare a reproducible official SDK issue/support report;
retain the existing login gate pending resolution of
renderer privacy, bounded memory and physical-device
validation. No cache-specific blocked investigation,
native module, server, trust policy or production default
change in this step.

### Renderer retention: support-ready source-only reproduction

Consolidated the seven independently verified synthetic
controls into an English technical report in
docs/VEGA_RENDERER_SUPPORT.md. The primary reproducer uses
only the matched packaged-image controls, not transport
or native ownership code. It distinguishes retention from
a proven leak, includes raw memory values and confounders,
and asks Vega engineering for documented profiling and
image lifetime guidance. The official Vega 2.0 Memory
Monitor and developer-community reporting guidance were
consulted on 2026-12-04.

tests/export_vega_renderer_repro.py validates all seven
original runs before exporting an allowlisted ZIP with
the report, exact renderer-only TSX, standalone generator,
numeric phase summaries, GPL license and SHA256SUMS.
It does not include raw device logs, PIDs, host paths,
private media, server data, CA material, credentials or
app packages. The standalone generator is checked byte
for byte against the original generator (96 files and
static require references). Both source files used for
the original packaged renderer builds match the exported
TSX. Two export regression tests, five comparison tests
and two asset tests passed; the exporter regression tests
are registered in core CI. The initial empty fixture test
writer emitted an extra newline; the writer was corrected
and the tests passed without relaxing fixture validation.

A clean build check was performed from the extracted
source-only draft, using official helloWorld generation
with separate com.example.vegaimagerepeated and
com.example.vegaimagedistinct identities, the same Metro
configuration (useWatchman=false), SDK 2.0.15159 and CLI
1.4.10. Both SDK typechecks and all six release builds
passed. VPT validation, fresh identity, exact 96 PNG
names and bytes, and absence of custom native libraries
and CA/key files were independently verified across
aarch64, armv7 and x86_64. These fresh packages were not
installed or run. They are not additional memory evidence.

The final reviewed local attachment can be generated with
```bash
PYTHONDONTWRITEBYTECODE=1 python3 tests/export_vega_renderer_repro.py \
  .vega-local .vega-local/vega-renderer-support-review.zip
```
No support case or forum post submitted; external
publication requires review and authorization. No
production or emulator state changed. Release/login
gates remain closed. Physical hardware and remote CI
remain unverified.

### Support submission and SDK/OS availability check (2026-12-04)

With explicit user authorization, the English renderer
report was submitted to the official Amazon Developer
Community, Vega / Bug Reports:
https://community.amazondeveloper.com/c/vega/bug-reports/11
Title: Vega 2.0 RN 0.83: retained PSS grows when remounting
byte-identical packaged images under different asset names.
The forum confirmed receipt and one pending post requiring
moderator approval. No public topic URL or response was
available at submission. New-user attachment restrictions
prevented upload; the approved reproducer TSX, standalone
generator, build/monitor instructions and primary numerical
results were included inline instead. The full reviewed
source-only archive remains local. No repeated submission
or attempt to bypass attachment restrictions.

Read-only official CLI checks:
- vega --version: active SDK 2.0.15159, CLI 1.4.10.
- vega sdk list-installed --json: only main@2.0.15159,
  active, not corrupted.
- vega sdk list-remote --channel main --json: 2.0.15159
  isLatest=true, released 2026-11-19T00:32:25+01:00.
- vega virtual-device status: existing VVD running.
- Installed SDK VVD tree has the TV image directory;
  no separate OS 2.1 image was identified.
- Device info and /etc/os-release: simulated ARM64 TV,
  OS 2.0 (TV Ship/102687140), VERSION_NUMBER 2612268714030.

Official SDK manager documentation states that the VVD
is included in the SDK installation:
https://developer.amazon.com/docs/vega/latest/sdk-manager
The official 2.0 release notes describe the 2.0 SDK and
OS target range:
https://developer.amazon.com/docs/vega/2.0/vega-release-notes
Community reports describe physical-device OS 2.1
(build 2802010053420) while the current VVD uses 2.0:
https://community.amazondeveloper.com/t/post-vega-os-2-1-2802010053420-sideloaded-apps-missing-from-home-and-your-apps-channels-visible-in-manage-installed-applications-and-vvd-os-2-0/30077

The main-channel SDK catalogue provides no newer SDK;
no official 2.1 VVD package was identified. A device OS
version is not the same as a developer SDK version.
Do not install older SDKs, replace VVD images manually,
or change manifest targets merely because physical OS 2.1
has been reported. The report remains applicable to the
measured OS 2.0 environment; OS 2.1 renderer behavior is
unknown. Re-run matched controls only when an appropriate
official newer runtime is available or physical-device
testing is authorized. No SDK installation, emulator
restart, production change or additional memory test
performed. Existing release/login gates remain unchanged.

### Scoped UI integration update (2026-12-08)

The earlier legacy factory description is historical: the main UI
now requires a scoped-file session and the legacy response-body
entry renders the offline app without a native connection factory.
The legacy module remains available for explicitly staged isolated
transport diagnostics. Production scoped module integration and
release-gate review are still required; no diagnostic native module
may be substituted for production. See docs/LIVE_CONNECTION_GATE.md.

### Independent scoped production candidate (2026-12-08)

The new ImmichScopedTransport adapter and core are under scoped/.
Use the official SDK 2.0.15159 fresh template:
```bash
vega project generate -t basic-turbo-module -n ImmichScopedTransport \
  --idlPackage com.manantra.immich.scopedtransport \
  --outputDir "$PWD/.vega-local/ImmichScopedTransportCandidate"
python3 scripts/stage-production-scoped-transport.py stage .vega-local/ImmichScopedTransportCandidate
(cd .vega-local/ImmichScopedTransportCandidate && npm install --offline --ignore-scripts && npm run kepler-codegen)
python3 scripts/stage-production-scoped-transport.py adapter .vega-local/ImmichScopedTransportCandidate
```
Build JS, then ARM64 Release using the staged pinned transport archives
and the existing c-ares source archive, with IMMICH_TRANSPORT_SOURCES
and IMMICH_CARES_ARCHIVE set through the official CMake flags.
Use a fresh output directory. Pack locally without scripts and stage
only this exact module into scripts/prepare-scoped-candidate-app.sh's
independent consumer. The live gate is checked closed by that script.
The existing legacy module staging script is unchanged and remains
offline. Do not copy candidate binaries into version control, or
substitute this test build for a store release. Detailed build and
offline runtime evidence/limitations: docs/LIVE_CONNECTION_GATE.md.

### Separate ARMv7 candidate build (2026-12-08)

The production staging script also accepts the exact independent
ImmichScopedTransportRetailCandidate directory under .vega-local.
Generate the same official module name and IDL package, stage/codegen/
adapter as above, build with -t armv7 -b Release and the armv7 CMake
flags for the same pinned upstream archives. Pack separately; never
overwrite the earlier ARM64 tarball. Prepare the separate app using
scripts/prepare-scoped-candidate-app.sh --retail-build-only, install the
exact local module, typecheck and build --target armv7. For either
candidate, verify with scripts/verify-scoped-candidate.py PACKAGE
LIBRARY --arch armv7 (or aarch64). The verifier's explicit identities
and expected layout are for these gated candidates only, not for
an arbitrary release. Do not install ARMv7 on the ARM64 VVD.
