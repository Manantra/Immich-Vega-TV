# Native build gate

This experimental build uses the official Vega CLI on GitHub-hosted Ubuntu. Both initial attempts failed before app compilation because the SDK versions 2.0.10945 and 2.0.13377, taken from Amazon documentation examples, are no longer available on the main channel. The second run successfully queried `vega sdk list-remote` and reported 2.0.15159 as latest, released November 18, 2026, alongside 2.0.14568 and 2.0.13986. The third attempt pins 2.0.15159 from that actual list. The pin is intentionally retained for reproducibility. Installation and app compilation succeeded in the third attempt (see below).

- [First attempt](https://github.com/Manantra/Immich-Vega-TV/actions/runs/46985277357)
- [Second attempt and remote version list](https://github.com/Manantra/Immich-Vega-TV/actions/runs/46985622220)

The workflow is opt-in: it runs when its own workflow file is changed on the feature branch, or manually after the workflow is on the default branch. It does not publish an Appstore release. It installs the SDK without the virtual device, generates the native project, resolves SDK-compatible dependencies, checks the project with Vega doctor and builds. Only successful nonempty VPKG files are uploaded as short-lived development artifacts.

No Amazon credentials, signing keys or private server data are required or supplied by the workflow. If SDK/registry access fails, do not disable certificate checks or expose credentials. Review the error; use a trusted development host or a scoped secret in a separately reviewed workflow if genuinely required.

Build success does not prove app startup, remote focus, local video playback, storage behavior, networking safety or physical-device compatibility. See [VEGA_SETUP.md](VEGA_SETUP.md). Live login and private streaming remain disabled.

## First successful build — December 2, 2026

The third attempt succeeded at commit `b278e6b14cc2bf5fb579776fbcee2aa2ade28f4e`, using SDK 2.0.15159. The official SDK built aarch64, armv7 and x86_64 packages; the manifest validator reported zero errors. The archive (3,405,086 bytes) is available in [the successful workflow](https://github.com/Manantra/Immich-Vega-TV/actions/runs/46985983879), [artifact 15662041629](https://github.com/Manantra/Immich-Vega-TV/actions/runs/46985983879/artifacts/15662041629), expiring December 9, 2026 at 22:34 UTC. Extract the packages in the architecture-specific release directories rather than the duplicate copies under build/private. Artifact ZIP SHA-256: `27c42607536eca4cfbf9d84bcf937a53d726e9f7fe25f26d0a4216e11272f73b` (reported by the uploader, not independently recomputed).

The SDK emitted informational warnings about unused network-management privileges. Do not grant Wi-Fi credential access, network administration or other permissions merely to silence those messages. npm emitted dependency deprecation warnings; review those before submission.

## Next gate: virtual device smoke test

Install the official Vega Virtual Device on a supported developer host. Amazon documents that the VVD is not supported in Docker containers; the successful GitHub build intentionally skipped installing it. A native build is not proof of successful app execution. Check the interactive component ID in the generated manifest, choose the package for the host architecture, and run:

    bash scripts/smoke-vvd.sh /path/to/immichvegatv_x86_64.vpkg COMPONENT_ID

**Historical invocation (superseded 2026-12-05):** this script is now CI-only. Do not execute it locally; see the CI admission section at the end of this document.

Replace COMPONENT_ID with the actual manifest interactive component ID; do not assume the package ID alone is the component ID. On ARM64 hosts use the aarch64 package. See [Amazon's run instructions](https://developer.amazon.com/docs/vega/2.0/run-apps). The script starts the VVD, installs and launches the app and queries its running status. It leaves the device open for visual inspection. It does not assert successful rendering, media decoding, remote navigation or safe networking. Complete the manual checks in VEGA_SETUP.md before enabling live login.

## Experimental hosted VVD test

A separate workflow, [virtual-vega.yml](../.github/workflows/virtual-vega.yml), attempts a headless launch on a disposable standard Ubuntu GitHub-hosted runner. It checks access to the Linux KVM API before installing the SDK including the VVD, rebuilds the app, resolves the interactive component from the actual manifest and uses the x86_64 package. It does not change the native build workflow or require a paid GPU runner. The device is stopped at the end of the job. See [SDK manager](https://developer.amazon.com/docs/vega/2.0/sdk-manager) and [run instructions](https://developer.amazon.com/docs/vega/2.0/run-apps).

GitHub does not officially support nested virtualization on standard hosted runners. Amazon recommends dedicated device test infrastructure and requires testing on a physical Fire TV before submission. A KVM preflight success is not a guarantee of boot or rendering. If this experiment fails because of host limitations, use an authorized dedicated Ubuntu or macOS development machine. No self-hosted runner has been installed or registered. Do not expose a private machine to untrusted pull request code.

The earlier build log also reported a missing Metro bundle assets directory. Whether the generated MP4 was actually packaged remains unverified. A successful launch would not resolve this question. Check the packaged video asset and native player behavior separately.

## Package integrity gate

The next native build uses the official [VPT unpack command](https://developer.amazon.com/docs/vega/2.0/vpt) to inspect each of the three architecture-specific VPKG files before artifact upload. It validates the packaged interactive entry point and checks that assets/immich-demo.mp4 is byte-identical to the generated source and contains an H.264 stream. SHA-256 checksums of the packages are logged. A missing file fails the workflow instead of treating compilation alone as sufficient. A passing package check does not prove that the media service can play the file URI at runtime. The package check has a simulated-VPT regression test in the core workflow.

The first real integrity run (46987375015) successfully listed assets/immich-demo.mp4 in the aarch64 VPKG, but failed because VPT unpack did not place manifest.toml directly at the assumed extraction root. The verifier now finds the single extracted manifest within its fresh temporary directory and resolves the asset relative to it, with regression coverage for nested extraction. The full byte comparison and remaining architectures are not verified yet.

## First actual VVD run (46986941480)

The hosted VVD booted, installed the x86_64 package and reported successful launch of com.manantra.immichvegatv.main. Eight seconds later it reported the app was not running and the running-app list did not contain the component. The workflow was green because the CLI returned zero despite the negative result. Do not treat this as successful app execution. The corrected smoke script requires exact running-app membership after 2, 8 and 23 seconds and attempts app-filtered loggingctl diagnostics on failure. The regression test simulates the misleading zero exit code. The underlying runtime failure is not yet diagnosed; no UI behavior is verified.

## Package and runtime results (December 2)

[Package verification run 46987838208](https://github.com/Manantra/Immich-Vega-TV/actions/runs/46987838208) passed for aarch64, armv7 and x86_64: actual VPT extraction, manifest entry point, byte-identical MP4 and H.264. [Verified development archive](https://github.com/Manantra/Immich-Vega-TV/actions/runs/46987838208/artifacts/15662482374) (1,702,354 bytes). This is not a release.

[Strict VVD run 46987998887](https://github.com/Manantra/Immich-Vega-TV/actions/runs/46987998887) failed at the first running-app checkpoint. The filtered log output was empty, so the exact crash cause is unknown. The next attempt adds the W3C Media JSX transform recommended in Amazon's [API documentation](https://developer.amazon.com/docs/vega-api/2.0/README.amazon-devices_react-native-w3cmedia), preserves the template Babel preset and other plugins, and uses the documented VDA shell for application logs, crash report listing and recent error logs. This is a candidate fix, not a confirmed diagnosis. All real connections remain disabled.

## Native crash isolation

The third VVD run (46989240690) still failed despite the Babel change. It reported an ACR for our app with POSIX signal 6 (SIGABRT); system logs confirmed process death, but the root cause remains unknown. Some other virtual-device processes also generated errors. This does not establish that our app caused those errors.

The next virtual-device workflow runs two isolated jobs with the same SDK, package ID, OS target and runner type: the original Amazon helloWorld template (no Immich code or extra media/storage configuration) and the full app. Each must pass the same strict running-process checks. If both fail, prioritize the host/SDK/runtime configuration; if only Immich fails, isolate its dependencies and initialization. These are comparison experiments, not release builds. The official template is generated by the SDK and not committed to this repository.

On failure the workflow also retrieves only our app's ACR from the disposable offline test device via loggingctl vault --cat. It prints a bounded set of relevant diagnostic strings, not the raw report or arbitrary system crash reports. This is a limited diagnostic aid, not full symbolication. See https://developer.amazon.com/docs/vega/2.0/loggingctl and https://developer.amazon.com/docs/vega/2.0/crash-report. No real credentials or private media are used.

## React Native runtime consistency audit

Amazon's November 20, 2026 [release notes](https://developer.amazon.com/docs/vega/2.0/vega-release-notes) describe a known launch SIGABRT when an RN 0.83 app includes RN 0.72 dependencies. The previous Immich build used react-native-kepler 4.0.0+rn0.83.0 and SDK-resolved w3cmedia 2.3.5; the top-level versions do not prove the absence of transitive legacy system bundles. The new native build logs relevant resolved package versions and rejects production react-native-kepler 2.x entries in the lockfile. Package verification checks the actual extracted keplerscript-app-config.json for RN 0.72 system bundle references. Regression fixtures cover mixed runtimes. This is a targeted check for a documented failure mode, not a confirmed diagnosis or a complete ABI compatibility audit. The already-running comparison jobs are unchanged.

## Comparison run 46990737343: baseline transport failure

The Amazon helloWorld control built successfully, but failed during installation with `Incomplete: error: closed`; a subsequent VDA call reported transport offline. It did NOT reach application launch and no baseline application crash report was present. This establishes instability of the hosted test transport, not a shared application crash. The Immich runtime crash remains independently unresolved. The smoke script now requires three consecutive successful VDA shell probes, retries only explicitly transient transport errors during installation, and distinguishes infrastructure failures (exit 2), non-transport install/launch failures (exit 3), and post-launch liveness failures. See [VDA reference](https://developer.amazon.com/docs/vega/2.0/vda-tools). No runtime crash is retried or treated as a pass.

## SDK type checking and runtime audit results

Run 46991399387 passed actual native build and integrity checks on all three architectures. Its lockfile audit logged react-native-kepler 4.0.2 and w3cmedia 2.3.5; the extracted runtime config listed only index.amzn__react-native-kepler-4.hermes.bundle. The targeted checks did not detect the documented RN 0.72/0.83 conflict. This does not exclude other ABI or runtime issues.

The native CI workflow now runs a separate TypeScript check using the generated project's installed compiler, tsconfig and Vega SDK declarations, with no emission and skipLibCheck. It is an initial diagnostic step (continue-on-error), not evidence of type safety until it passes. A typecheck failure must be fixed before release; it does not prevent uploading separately verified development packages for debugging. No SDK type stubs are used. Previously launched VVD comparison jobs remain untouched.

## Native dependency isolation after comparison

Run 46991762812: the official Amazon template passed all three liveness checkpoints after the transport-readiness fix; the full Immich app failed at the first checkpoint and produced SIGABRT / RuntimeException: KeplerScript. The retrieved report lists RN 0.83 AsyncStorage and W3C media libraries, but this list is not a causal stack trace. A comparison on independent hosts is evidence, not proof of a specific library defect.

A separate diagnostic-only matrix builds the real photo UI with (1) neither native dependency, (2) AsyncStorage only, and (3) W3C media only. In memory variants preferences are volatile; in photo variants the native player is replaced with an explicitly labeled unavailable screen and no W3C media dependency/manifest additions. The generated app header identifies the variant. The normal full build and tracked app source retain both features unchanged. These variants are not uploaded or published, and live login remains off. Compare strict process checks; only an isolated runtime failure following a successful install is useful for dependency diagnosis.

## Crash summary refinement

The ACR excerpt from the last full Immich run established `RuntimeException: KeplerScript` and SIGABRT, but did not identify a causal frame. The former first-80-matches filter could prioritize loaded library names over a later JavaScript exception. The offline CI collector now extracts and deduplicates bounded exception hints separately from library references; credential-like lines are excluded. Regression tests exercise prioritization, output limits and filtering. This is not symbolication. For full source-level crash analysis, use Amazon's [ACR symbolication procedure](https://developer.amazon.com/docs/vega/2.0/crash-report) with the matching build's source maps and symbols. The ongoing isolation runs use their original commit and are not restarted by this diagnostics change. The bundled `/pkg/assets/immich-demo.mp4` path is retained: `/pkg` is the documented package root, but actual native playback still needs testing.

## Offline UI smoke test (opt-in)

After a strict liveness pass, use the [Vega Appium setup](https://developer.amazon.com/docs/vega/2.0/appium-install) with Node 22, Appium 2.2.2 and the documented driver version 3.30.0. On a disposable VVD host, install `appium@2.2.2`, install the driver with `appium driver install --source=npm @amazon-devices/appium-kepler-driver@3.30.0`, add VDA to PATH using `export PATH="$(dirname "$(vega exec which vda)"):$PATH"`, and start the local Appium server bound to 127.0.0.1. Install a fresh offline-only Immich build (English defaults), boot the device and run `vega exec vda shell "touch /tmp/automation-toolkit.enable"`. In a Python virtual environment with Appium-Python-Client installed, run `python tests/vvd-offline-ui.py`. Use only the synthetic fixtures, no real login. The scenario checks initial D-pad Select, library, timeline pagination, viewer controls and D-pad Back, favorites and disconnect. It uses element clicks for most navigation; exhaustive focus navigation, image rendering and video playback remain separate checks. This script has not run on a device yet; core CI checks syntax only. See [Appium commands](https://developer.amazon.com/docs/vega/2.0/appium-commands).

## Common startup path isolation

All three jobs in run 46992902548 reached launch and then produced SIGABRT / RuntimeException: KeplerScript, including photo-memory with neither native dependency. Neither extra native dependency is required to reproduce the crash. The next comparison uses an entry-probe (only a minimal React Native view, through our actual generated entry wiring) and core-probe (same view, actual API/demo/preferences/gallery modules and a guarded synthetic API call). A probe staying alive does not imply the complete app works; the core call can also report a recoverable error. Both are generated-only diagnostics. To capture early JS exceptions, install separately, start a package-filtered live log stream, and then launch, following Amazon's loggingctl and CLI documentation. Device log capture is limited to disposable offline CI; raw logs are not uploaded. The test still requires process liveness, not merely a successful launch command.

## App entry export compatibility

The generated project integration originally replaced App.tsx with only a default re-export. Amazon's public multi-TV Hello World Vega entry (packages/vega/index.js) imports the App component as a named export; its src/App.tsx provides that named export. The official video tutorial also uses a named App export. This is a credible explanation for a successful Metro build followed by an invalid component at runtime, even without optional native libraries. The integration now exposes the same ImmichApp component as both default and named App, without modifying the generated registration in index.js. The bootstrap test covers root/default and src/named fixtures, and the next build logs the generated template's actual import/registration lines. The exact SDK-generated template contract and the effectiveness of the fix still require the new device-run evidence. References: https://github.com/AmazonAppDev/react-native-multi-tv-helloworld/blob/main/packages/vega/index.js and https://developer.amazon.com/docs/vega/2.0/media-player-hello-world . Previously launched probes use the older entry wiring and are not equivalent to this corrected full build.

## First real SDK declaration check (46992650651)

The native build and package checks passed, but the diagnostic TypeScript step exited 2. The SDK's URL declarations omit protocol, hostname, username, password, search, hash, pathname and origin, and its RequestInit declaration does not include redirect. The errors occur in client.ts and demo.ts. No UI/player type errors were printed by this invocation. This is not a successful typecheck. Do not mask the network discrepancies with type assertions or remove redirect protection merely to obtain a green check. Check the actual platform URL implementation and design an explicit transport contract before enabling live credentials. The new dual-export entry test is independent of these findings. The build remains generated with npm ranges; the exact installed dependency versions need a reproducible lockfile strategy before release.

## URL and transport hardening

Amazon documents the full URL API on RN 0.83, but the SDK's type declaration is incomplete. The client now checks the actual required URL properties at runtime and rejects incomplete implementations instead of casting them. The request contract explicitly requires redirect:error and credentials:omit; there is no implicit global fetch fallback. A request without an explicitly supplied transport fails before issuing any network call. The fixed-origin synthetic demo remains entirely local. The transport type alone cannot prove security; no production transport is provided and live login remains disabled. Amazon's networking reference documents limitations around redirect:manual and credentials:omit. References: https://developer.amazon.com/docs/react-native-vega/0.83/global-URL and https://developer.amazon.com/docs/react-native-vega/0.83/network. New tests cover incomplete URL support and missing transport. The corrected entry-export device run remains independent of this change; native typechecking must be repeated on the updated code.

## First successful full app liveness and SDK typecheck

Native build 46995514461 confirmed that the generated SDK index.js imports the named App export, and the corrected bootstrap provides it. The SDK TypeScript check succeeded, and package integrity passed for all three architectures. SDK typechecking is now a mandatory gate before package upload. The independent VVD run 46994982868 passed all three strict liveness checkpoints with the full app and both native libraries (older client code, corrected entry). This establishes sustained process liveness, not visual correctness or successful interaction. The next full VVD run builds the updated code and invokes the offline UI smoke scenario using Appium 2.2.2 and the documented pinned driver 3.30.0, installed in temporary directories, with a localhost-only server and synthetic fixtures. The Python Appium client is not yet pinned. The UI test is an experimental gate and has not passed on a device yet. No real credentials or private photos are entered. See https://developer.amazon.com/docs/vega/2.0/appium-install and https://developer.amazon.com/docs/vega/2.0/appium-setup .

## Application identity

The full native build now sets the user-visible manifest package title to Immich Vega TV and verifies the unchanged package ID com.manantra.immichvegatv before and after the SDK build. The TOML rewrite validates that all other parsed metadata is unchanged. For manually generated projects, run `python3 scripts/configure-package.py .vega-local/ImmichVegaTV/manifest.toml` from the repository root before building. Amazon documents package title and icon separately in https://developer.amazon.com/docs/vega/2.0/manifest-package . A custom manifest icon, final launcher artwork and Appstore branding review are still outstanding. The existing Appium test continues on its original commit; no new native/device workflow is triggered solely for this title change.

## ID-based offline UI scenario

The next UI scenario, `tests/vvd-offline-ui-v2.py`, uses Vega's documented `UiSelector` strategy with the `test_id` property. It waits for visible/enabled controls and checks photo position and image load state after opening and moving between photos, plus pagination, favorites, Back and disconnect. The first Appium run (46996072812) uses the earlier text-based scenario and is not interrupted by adding the new file. The new scenario is syntax-checked in core CI and has not run on a device yet; wire it into the runner after the first Appium result. See https://developer.amazon.com/docs/vega/2.0/appium-locator-strategies and https://developer.amazon.com/docs/vega/2.0/appium-commands .

## First real Appium connection and screenshot capture

Run 46996072812 passed the strict process-liveness checks and created a real Appium session. It found the English demo button, injected Select, then aborted on a missing Library selector reported as WebDriverException/UnknownError rather than NoSuchElementException. The actual UI transition remains unverified. The ID-based scenario is now active; it retries only the driver's exact missing-element error and captures actual PNG screenshots at confirmed milestones, with a best-effort failure screenshot. The workflow uploads these only from the isolated synthetic demo, even if a later test assertion fails. It never uses real credentials or photos. Screenshot support is documented at https://developer.amazon.com/docs/vega/2.0/appium-commands ; actual capture on headless VVD is pending. Appium Python client 6.7.0 and selenium 4.54.0 are pinned to the versions that created the first successful session. The package naming build 46996689101 verified title and ID in all three actual VPKGs.

## Apple Silicon virtual-device verification (2026-12-03)

On an M4 Mac running SDK 2.0.15159 and CLI 1.4.10, the aarch64 development app was running with the offline library visible. A local Appium 2.2.2 / Kepler driver 3.30.0 session returned real 1920x1080 screenshots. Observed the library cover, two loaded timeline thumbnails, and the first full photo preview (1/2). Appium's element click returned success without an observed navigation, and the documented injectInputKeyEvent call (96 as string, holdDuration 1000) returned a JSON-RPC INVALID_PARAMS error inside a successful HTTP response. The actual Vega command `vega exec vda shell 'inputd-cli button_press KEY_ENTER'` successfully opened the timeline and selected the first photo. This is a more promising test input path; no claim that all navigation works yet. The images are synthetic only. Actual screenshots reveal that the library album card is partly below the viewport; reduce vertical spacing and improve focus-driven scrolling before release. Local screenshots are not committed to the repository. No production transport, physical device, or video playback tested in this session.

## Compact TV layout follow-up

Run 46999664622 passed liveness and produced real screenshots 01-start, 02-library and 99-failure (artifact 15669587040). The ID-based scenario reached the timeline and found the first two photo cards but timed out locating load-more-photos. The earlier Mac screenshots showed controls below the visible viewport; this makes off-screen pagination a plausible explanation, not a proven selector root cause. The UI now puts photo pagination before the grid, moves disconnect into the library header, compacts spacing and uses a four-column target grid. Album page buttons also move above the album grid. ScrollViews have explicit flex sizing and bottom padding. Viewer retains its controls but receives more vertical room. This is a layout hypothesis to validate on the next actual device screenshots, not a completed full-UI pass. The M4 host has about 15 GB free, so builds remain on GitHub rather than consuming local storage. No new package has been installed on the Mac.

## Local M4 build and first full UI scenario pass

Commit 10e61f742c1dadc76b3dd8b0ced42686d2ccc2df built locally on Apple Silicon using SDK 2.0.15159. FFmpeg on the host was broken by a missing x265 dylib; the already validated synthetic MP4 was copied from the downloaded 9b2975a development VPKG instead of changing Homebrew. Native build and actual SDK typecheck succeeded, and staged package identity was checked for all three architectures. The aarch64 package installed successfully. Native remote input (KEY_ENTER, KEY_UP, KEY_RIGHT, KEY_DOWN, KEY_LEFT) opened the library, timeline, loaded the third photo and navigated to the video. The album card was fully visible and pagination reachable above the photos; after the load-more button disappears, focus jumps to the header Back button (open usability issue). The local player rendered its initial frame with duration 20 seconds, then showed changing frames and 00:03 and 00:06 timestamps plus increasing progress after selecting Play. Initial video focus also needed several navigation steps. Pause/seek/audio/remote streaming/physical Fire TV remain unverified. Local screenshots are kept in the ignored generated-project directory.

CI run 47005225251 passed the full ID-based offline UI scenario and strict liveness, including the third photo, viewer position/load-state checks, favorites, Back and disconnect. Screenshot artifact: https://github.com/Manantra/Immich-Vega-TV/actions/runs/47005225251/artifacts/15672940386 . The timeline and two viewer captures had the same byte count (88825), so capture freshness needs checking; selector assertions passed but this does not independently establish the visual content of each capture. All live credentials remain disabled.

## Disposable hosted CI admission (2026-12-05)

The historical smoke-vvd.sh and collect-vvd-crash.sh
commands are now explicitly restricted to the disposable
GitHub-hosted CI context (GITHUB_ACTIONS=true,
RUNNER_ENVIRONMENT=github-hosted, IMMICH_DISPOSABLE_CI=1
and GITHUB_ENV set). This is an accidental-use guard, not
a security boundary against a hostile host. The two
hosted workflows set the opt-in flag; local developer
runs and self-hosted runners are refused. Local device
installs remain separate, explicitly authorized actions.

The smoke script checks for no pre-existing VDA devices,
validates the x86_64 package with official VPT, checks its
manifest component against the requested component, then
starts the fresh guest. It requires three consecutive
readiness checks on a single simulated x86_64 Vega TV.
The common helper rejects unknown, ambiguous, offline,
Android, physical and wrong-architecture targets and
requires exact serial identity. Installation, launch,
liveness, log and crash collection commands are explicitly
serial-bound. The verified serial is recorded in GITHUB_ENV
for later diagnostic and Appium steps. A transport install
failure can still be retried only after the same target
passes admission again. The three liveness checkpoints
remain mandatory. Workflow stop is conditional on the
recorded target passing admission again; a guest that
never reaches admission may be left for the disposable
runner teardown rather than stopped through an ambiguous
target. No actual hosted teardown has been tested here.

Unfiltered system-wide error logs and the full vault
index are no longer printed. Failure logs are package
filtered and then bounded with credential-keyword
exclusions. The collector reads at most eight unique
matching app ACRs on the admitted target; individual
report capture has a size bound and timeout, and the
existing summary parser provides bounded hints. This is
not general credential detection, anonymization or
symbolication. These scripts remain synthetic-offline-CI
only; do not use them with a real server or private media.

The fake-CLI regression passed on macOS, including
success, false-positive running status, transport error,
missing CI authorization, self-hosted runner, pre-existing
device, wrong package component/ABI, multiple or offline
devices, Android, wrong architecture, physical target and
serial mismatch. The collector fixture checks target
selection, deduplication, own-app report selection and
sensitive-line exclusion. During testing a false
manifest comparison did not stop the shell under
errexit alone, so the preflight/package checks now use
explicit failure exits. The existing Appium target
regression and both crash summary tests passed. No
actual package was installed, no emulator was started,
stopped or modified, no real vault was read and no
remote hosted CI job was triggered by this local work.
The hosted x86_64 device identity response, startup
timing, crash collector and workflow integration still
need actual CI verification before calling the gate
runtime-tested. No production app behavior or login
gate changed.

## Hosted runs for 9eaccc7 (2026-12-05)

After the approved fast-forward push of 43 local commits,
both Core API tests (push 47451344948 and pull_request
47451347531) completed successfully, including their core
and native-https jobs. Virtual-device smoke 47451344989
and all three dependency isolation jobs in 47451344992
completed their build steps but failed in Start VVD and
app, exit 1, immediately after the official VPT warning
about regenerated meta-info. No VVD boot or app launch
was observed in these failed steps. This is not evidence
of a runtime app crash. The native package upload workflow
was not triggered by this push.

The likely cause is the new smoke preflight requiring
the literal native ABI success marker even for JavaScript
packages without bundled native libraries. The hosted
validator stdout was redirected into temporary scratch
and was not available in the job log; therefore the exact
failing line is inferred, not independently recorded.
Read-only local VPT validation reproduced the distinction
using the existing SDK 2.0.15159 x86_64 packages:

- ScopedRepeatedAssetsProbe: valid manifest, zero errors,
  successful command and no packaged native libraries;
  no ABI success message.
- ImmichVegaTV-server-setup: valid manifest, zero errors,
  lib/x86_64/libImmichTransport.so present, native ABI
  validation started and passed.

The revised shared CI package admission requires a
successful default VPT validate, the zero-error manifest
marker, successful package inventory including manifest.toml
and no known dlopen or ABI failure warning. When inventory
contains native library paths or library extensions, or
VPT announces ABI validation, the explicit native ABI
success marker remains mandatory. This is not an ABI
bypass or a full executable-file inventory. VPT remains
the authority for package validation. The wrapper now
reports which admission check failed instead of silently
exiting on a grep. Both actual local packages pass their
respective branches of the new helper. Fake-CLI tests
cover both successful cases, failed VPT, missing manifest,
native library without success marker, announced but
incomplete ABI check and dlopen warning; smoke and UI
target regressions passed.

The hosted build-native.sh flow still builds the generated
offline app without the separately staged custom native
session transport used in the reviewed local server-setup
package. Hosted builds and native-session packages must
not be represented as identical. No new development
artifact was obtained from these failed hosted runs, and
the real current UI has not yet been tested in a new VVD
package. Local evidence is under
.vega-local/ci-9eaccc7-review/. This corrective change is
local only until separately approved for push; the
existing remote results are unchanged. No emulator
operation, new build, Docker startup, transport/trust
change or production login was performed.

## Hosted retry da03e4a (2026-12-05)

Both Core API runs 47456775854 and 47456780119 passed.
Hosted smoke run 47456775838 passed the corrected VPT
manifest/package gate with no bundled native libraries,
extracted the expected manifest, started the headless
virtual device and reported "Virtual device ready."
The subsequent stricter VDA admission loop exhausted
its attempts (exit 2). No package installation, app
launch or Appium test was reached. This is a target
admission/transport failure, not a demonstrated app
crash. The previous successful hosted run 47005225251
reported a Vega x86_64 TV and VDA emulator-5554, but
that older evidence cannot identify the current failing
condition.

The shared admission helper now reports distinct bounded
reasons for enumeration, ambiguous/offline device sets,
serial query/mismatch, device-info query/invalid JSON,
and failed simulated/profile/os/architecture/deviceName
checks. It reports failed field names, not raw device
information or host identifiers. VDA listing CRLF is
normalized. Each readiness attempt reports its outcome;
the first fully admitted device identity is locked even
if its shell is not yet ready. Any later admitted serial
change aborts. Three consecutive successful shell checks
are still required. Identity conditions are not weakened.

The fake-CLI smoke regression passed, including added
query failure, invalid JSON, wrong profile/name, CRLF
and shell-readiness cases; sensitive fixture hostname
and credential text are excluded. Shell syntax checks
passed. The actual hosted failure cause remains unknown
until the instrumented runner is executed on GitHub.
No new app code, installation, emulator mutation, server
startup, or remote workflow dispatch was performed.
The local VDA enumeration additionally showed a third
attached serial (emulator-5558), not part of the prior
admitted two-device set. No operation was directed at
this additional device; local mutation remains blocked
until the device set is independently verified. Host
memory pressure remained level 2. Local commit only
pending explicit push approval.

## Hosted retry 1aab311 (2026-12-05)

Core runs 47460056295 and 47460063109 passed. Hosted
VVD run 47460056227 passed the package gate and booted
the VVD, but all 12 readiness attempts reported "VVD
admission: VDA serial mismatch." No app installation
or Appium session occurred. The raw returned serial
was deliberately not recorded in public logs; the
exact Linux response remains unknown.

Official Vega 2.0 VDA reference distinguishes the
transport identifier from the device serial number:
https://developer.amazon.com/docs/vega/2.0/vda-tools
It documents emulator-<port> as a VVD target and
get-serialno as the DSN query (explicitly distinguishing
TCP/IP addresses from DSNs). It does not establish
that this Linux VVD actually returned a distinct DSN.
Read-only inspection of the existing known ARM64 Mac
VVD showed emulator-5554 followed by LF, plus a
device-info object containing deviceName, simulated,
profile, os, architecture and idme. Three attached
serials remain; no local device mutation was made.

For explicitly disposable hosted CI, admission now
requires a single online emulator-<digits> transport
alias, a successful targeted serial query, and exactly
one valid device-info object with the existing simulated
x86_64 Vega TV checks and matching deviceName.
One trailing CR is normalized. If the reported value
is a different alphanumeric DSN of 8–64 characters,
the same targeted CLI device-info object's idme must
match exactly. The idme match is a conservative
cross-check based on the observed CLI field, not a
claim that Linux's response is already verified.
Unknown, mismatched, extra-line or malformed serials
remain rejected. No raw DSN/hostname is emitted.
All device operations retain the verified transport
alias. Hosted Appium preflight and its check before
device operations now reuse the exact same CI admission
and recorded target; developer-machine admission is
unchanged. No Appium capability change.

Both fake-CLI regression suites passed, including
CRLF, corroborated/unconfirmed DSN, wrong simulated
state/name, malformed output, mismatched recorded
target, self-hosted and multiple-device rejections.
These are synthetic cases, not Linux runtime evidence.
No new app build or install, remote dispatch, server
startup, or production login was performed.
The local fix requires explicit push approval.

## Hosted retry 8f0df8f (2026-12-05)

Both Core API runs 47461287583 and 47461293773 passed.
Hosted smoke 47461287650 compiled the app, passed VPT and
booted the VVD; all 12 readiness attempts rejected the
VDA get-serialno output as an unexpected format. The
earlier DSN-corroboration hypothesis did not resolve this.
Actual Linux serial bytes remain unknown. No installation
or application test was reached.

Rather than guessing another DSN format, the disposable
hosted CI guard now uses the documented VDA transport
selectors and long device inventory:
https://developer.amazon.com/docs/vega/2.0/vda-tools
VDA's installed SDK help explicitly documents devices,
get-state, -s SERIAL and -t transport ID. A read-only
check against the already known Mac Vega simulator
confirmed devices -l reports a transport_id and both
targeted get-state commands return device. No claim is
made that the Linux host will provide the same response.

Admission requires exactly one online emulator alias
with exactly one positive numeric transport ID in
devices -l, successful online-state checks through both
selectors, one targeted Vega device-info object with
simulated=true, tv, vega, x86_64 and matching deviceName,
and unchanged long inventory across the checks. The
alias/transport pair must remain stable for the three
shell-readiness checks and is recorded in GITHUB_ENV.
Post-admission checks for installation, launch,
Appium, diagnostics and stop require that same pair.
The redundant DSN equality/corroboration predicate is
replaced deliberately, not silently bypassed: device
serial and transport identity are different concepts.
This is only for a newly created, explicitly admitted
GitHub-hosted disposable VVD. The developer-device
serial check remains unchanged. This guard is not a
cryptographic identity or adversarial-host boundary.

Both smoke and UI target fake-CLI suites passed,
including missing/duplicate/zero transport ID, invalid
alias, offline selectors, wrong OS/profile/architecture,
physical device, changed or absent recorded transport,
multi-device inventory and unapproved host rejections.
The actual local three-device set was refused by the
CI admission helper. No local device state changed.
No new app source, local build, installation or test
server startup. The revised Linux admission is unverified
until the next hosted run. Explicit push approval needed.

## Successful hosted transport-admission run 1e4ea92 (2026-12-05)

Both Core API runs 47462619616 and 47462626469 passed.
The hosted Linux x86_64 VVD run 47462619696 completed
successfully on SDK 2.0.15159. VPT accepted the offline
package (no bundled custom native libraries); three
consecutive shell-readiness checks passed and the app
remained running at all three checkpoints. The actual
Appium offline gallery scenario passed remote Select,
timeline pagination to the third synthetic photo, image
readiness and previous/next position changes, favorite
slideshow start, automatic advance, timed pause, resume,
wrap, Back and disconnect. The hosted stop step passed.

Artifact 15908467288 (722420 bytes, seven-day retention)
contained eight 1920x1080 PNG screenshots. Downloaded
originals, SHA256 inventory, full job log and contact
sheet are saved locally in
.vega-local/ci-1e4ea92-review/. All PNG headers and
dimensions checked. Visual inspection identified
stale captures: 03-timeline.png, 04-first-photo.png
and 05-next-photo.png are byte-identical timeline
screens, not three distinct UI states. Gallery captures
also do not show thumbnails, and 07-slideshow-paused.png
shows the running slideshow label. Only six unique
PNG hashes. The screenshot upload is successful, not
a passing visual comparison; the Appium state assertions
and timing checks are independent of these captures.
Do not use these images as final app-store screenshots.

The successful run verifies the default small offline
demo and the revised hosted VDA transport admission.
It does not verify the extended modern cursor demo,
new settings confirmation, bilingual setup, full-screen
variants, custom native session transport, real-server
TLS/credentials, renderer memory or physical TV devices.
No local app installation or Docker changes in this step.
Mac memory pressure remains level 2. The separate native
dependency isolation workflow has not yet been rerun with
the working admission. The dedicated development package
upload workflow did not run. No publication or merge.

## Expanded hosted offline suite (2026-12-05)

The successful default offline gallery test remains
first in the fixed hosted feature suite. The same
generated app and admitted disposable Linux VVD are
used for six consecutive scenarios:

1. full: legacy offline timeline, pagination, viewer,
   favorites and timed slideshow controls.
2. extended-demo: synthetic Immich 3.4.2 cursor API,
   album/page changes and restored photo/album focus.
3. fullscreen: explicit fullscreen entry, OK/Back
   reveal and slideshow advance.
4. server-setup-de: German locked setup, validation,
   four reviewed read permissions and demo fallback.
5. preferences-reset: explicit cancellation and Back
   keep preferences; confirm restores option defaults.
6. server-setup: English locked setup after reset.

The CI workflow explicitly opts into the hosted suite
and preference-reset test on the disposable device.
The runner rejects the suite on developer devices,
without reset approval, with a scenario override,
or with the live-login source gate open. Existing
hosted alias/transport admission is required before
provisioning and before each scenario's device
operations. The SDK build and Appium provisioning
are reused; each scenario starts a new Appium session
after the old component has been verified stopped.
Preferences remain available across scenarios, with
the intentional synthetic reset in scenario five.
Individual UI test processes retain their 180-second
timeout; the suite step is bounded to 1500 seconds
and the job to 40 minutes. A failure stops the sequence,
so a partially completed suite cannot pass.

Screenshots are stored under distinct scenario
directories and uploaded as raw diagnostic evidence,
not as validated visual or store-ready screenshots.
Source changes anywhere in src/ now trigger the
hosted workflow. There is no app, native transport,
TLS, persistence-policy or device-admission relaxation
in this change.

Local validation: 232/232 TypeScript tests passed;
Python and shell syntax checks and the hosted admission
fixture passed. A new fully stubbed orchestration
test (registered in Core API tests) verifies exact
scenario order, single provisioning, six fresh starts,
per-scenario screenshot paths, fail-fast behavior
and refusal when the previous component cannot stop.
No actual SDK/Appium installation or device mutation
was performed by the fixture. The YAML parsed locally.
The expanded suite has not yet run on GitHub and
D-pad routes/real timings may need adjustment there.
It still tests synthetic offline data, not a live
Immich server or the separately staged custom native
session package. Mac pressure remains a blocker for
local build/installation. Commit is local pending
explicit push approval, together with the preceding
successful-run documentation commit.

## Expanded hosted suite result 0c34520 (2026-12-05)

Both Core API runs (push 47466623991, PR 47466627642)
and hosted Vega run 47466623924 succeeded. SDK
installation, app build, VPT, disposable x86_64 device
admission, application startup and hosted stop passed.
The raw log explicitly records all six scenario completion
markers and the final all-six PASS. The sequence from
the first scenario start to final completion took about
192 seconds including intervening component restarts.

- full: timeline pagination, image navigation, slideshow
  advance, pause, resume, wrap, favorites and disconnect.
- extended-demo: synthetic modern cursor album/photo page
  changes and restored focus.
- fullscreen: enter, OK/Back reveal, timed advance and
  gallery return.
- server-setup-de: locked German setup, example validation,
  step navigation, reviewed read permissions and fallback.
- preferences-reset: Select and Back cancellation preserve
  preferences; explicit confirmation restores defaults.
- server-setup: locked English setup and offline fallback.

Artifact 15910386180 (3833770 bytes, seven-day retention)
contains 29 PNGs, all with 1920x1080 headers and 20 unique
SHA256 digests. Original downloaded images, digest list,
full log and scenario contact sheets are stored under
.vega-local/ci-0c34520-review/. Counts: full 8, extended-demo
2, fullscreen 3, preferences-reset 2, German setup 7,
English setup 7. Some identical states across scenarios
are expected (e.g. welcome). But the first/next photo
pair and valid/HTTP-rejected example pairs also duplicate,
and visually reviewed captures for fullscreen and reset
confirmation show the preceding viewer/settings instead.
Gallery thumbnails are not visible in reviewed captures.
These limitations persist despite successful independent
Appium assertions. They are diagnostic captures, not
store-ready screenshots or validated visual regression.

The successful suite is synthetic/offline only. It does
not verify real Immich server access, the custom native
session package, physical-device behavior or renderer
memory. The latest dedicated development-package workflow
is still the successful 47010281760 at older commit
b416db18; it is not evidence for the current package.
The next proposed verification is a fresh hosted
development build with SDK typecheck and actual VPKG
inspection for aarch64, armv7 and x86_64, plus artifact
retrieval. This is not a publication or live-login
approval. A manual workflow dispatch requires approval.
Local Mac memory pressure remains level 2; no local
build, app installation or Docker change was made.

## Successful development-package build d8d10b3 (2026-12-05)

The explicitly approved native-vega workflow dispatch
47472330019 at d8d10b3c5d7b999186770e28f3f0a9176ee743de
completed successfully using Vega SDK 2.0.15159.
Compilation, SDK-declaration TypeScript check, actual
VPT package inspection (manifest identity, entry point,
bundled MP4 equality and H.264 stream) and artifact
upload passed for all three architectures.

Artifact 15912187262 (2000372 bytes, seven-day retention)
has reported archive digest
sha256:ce959170a910b55fb56e53f4fb4a754b145e96c33270fa45bcbf2c120c7c8b8c.
The three VPKGs were downloaded, checked for expected
names and exact file count, and independently hashed
against the workflow log. All three SHA256 values match:

- aarch64 (666462 bytes):
  49eb521675d2e10c749ab1a33ae972ee03ec9eb0fe1497e3e1928b7ad788c6b4
- armv7 (666494 bytes):
  33230f7cf026d2bfa4b304c0b19d06dfb260731a706a996e7b3391af6647f4a5
- x86_64 (666498 bytes):
  50234f38c0db0c140923a367926fcade9be5a70e9488f55f01d35d44fabedea8

Local originals, SHA256SUMS.txt and full workflow log:
.vega-local/ci-d8d10b3-native-review/.
The archive digest is reported by GitHub, not independently
recomputed on the downloaded ZIP. These are generated
offline development packages, not the separately staged
custom native-session package and not approved release
artifacts. The successful prior hosted UI suite covers
the same application source (only documentation changed
between 0c34520 and d8d10b3); it did not run these exact
downloaded packages. No new installation, physical-device
test, real server connection or publication was performed.
The live-login gate remains closed. Mac memory pressure
is still level 2; no local build or Docker changes.

The next independent hosted verification is the existing
three-variant isolation workflow, whose previous attempt
failed before startup on the now corrected hosted target
admission. It tests dependency isolation, not the custom
native session security boundary. Manual dispatch and
push of this documentation remain subject to approval.

## Successful hosted dependency isolation 88c59c3 (2026-12-05)

Approved isolation-vega dispatch 47473069223 at
88c59c31fe2535b36cf38970bc0dfcb7f0413ffc succeeded
for entry-probe, core-probe and photo-memory on separate
disposable Linux x86_64 VVDs (SDK 2.0.15159).
For each variant the actual build, VPT manifest validation
(no packaged custom native libraries), three consecutive
shell-readiness checks and all three app-process liveness
checkpoints passed. All three stop steps succeeded.
The full log is retained locally at
.vega-local/ci-88c59c3-isolation-review/full.log.
No crash-collection step was needed.

This resolves the previously blocked startup isolation
checks; the photo-memory variant is a startup/liveness
check, not a memory benchmark or proof of renderer
retention bounds. No custom native session runtime,
private server connection or physical-device validation
is implied.

The Mac preflight is still blocked: memory pressure level
2, 32% reported free memory, about 112 GiB disk available.
Six unrelated running containers (count only) and zero
containers in the isolated Immich test project were
observed. No existing workload was inspected, stopped,
reconfigured or otherwise modified; no images pulled or
test deployment started. The prior conditional local
test-server authorization is not satisfied.

All existing hosted offline/compile/isolation gates now
have successful evidence. Further repetitions alone
cannot establish real-server compatibility. A possible
next independent stage is an explicitly authorized
disposable GitHub-hosted Linux integration job with
the reviewed official Immich release and synthetic
fixtures only. It must be designed separately: recheck
release/advisories and image digests, bind service to
loopback, isolate its project and test account, keep
keys out of logs/artifacts, test least-privilege reads
and failures and clean up only that project. It should
not enable the app's live gate or expose the server
publicly. This would test the actual API contract first;
the Vega-native TLS/transport integration, renderer
privacy/memory and physical-device tests remain separate
gates. No new hosted Immich workflow has been created or
dispatched. User approval is needed for hosted server
execution rather than the previously conditional Mac
deployment.
