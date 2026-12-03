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
