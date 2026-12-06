# Standalone Vega HTTPS video diagnostic — draft, not authorized for runtime

Base: `405fe4cbe38a6de86a1abcd8b5985ae33583149a`. No main app, dependency,
manifest, trust store, SDK, CI workflow or release gate changes. Do not copy
this probe into the main app. The separate package must use an unrelated exact
three-part ID, e.g. `com.manantra.immichvideoheaderfixture`, not a nested ID
under `com.manantra.immichvegatv`. Use device package ID operations verified
by `vlcm --help` and `vpm --help`, with before/after package set comparisons.

## Host evidence

`python3 tests/test_vega_video_header_fixture.py` uses real local TLS sockets,
a temporary self-signed cert trusted **only by that Python client's SSLContext**,
and deterministic non-media bytes. Tests cover GET/HEAD, single range types,
invalid ranges, auth, cookie rejection, redacted events, redirect response targets,
untrusted certificate and hostname mismatch. No native video or device involved.
The server CLI expects a small synthetic MP4 produced by the existing
`scripts/generate-demo-video.sh`; it does not use a real Immich server or keys.
It binds only to loopback, three fixed ports 18786–18788, for at most 300 seconds.
The sample tokens are fixed intentionally public markers, not real secrets.
Use a fresh disposable runner per test group. No production proxy.

## Runtime admission (not yet satisfied)

Before building/installing or running the native diagnostic, establish an
**officially supported** isolated way for the Vega player to reach the fixture
and trust its positive TLS certificate, with hostname verification intact.
Loopback in the VVD is not automatically host loopback. Do not bypass
certificate checks or modify a production/device-wide CA store. A local
self-signed certificate is not assumed trusted by Vega. If no approved
isolated trust/route exists, stop; negative TLS results alone are not positive
playback proof. The separate native app draft uses only fixed loopback URLs;
any route adaptation requires reviewed changes before execution.

Use the official SDK 2.0.15159 helloWorld template and the existing reviewed
`configure-media.cjs` on a fresh output directory with the distinct package ID.
Pin/check the resolved media 2.3.5 package, stage only the standalone TSX
component, preserve entry registration, inspect manifest, typecheck, build and
validate package with official tooling. No existing package is overwritten.
This draft has not been typechecked against the installed SDK or built.

## Interpretation

Run a fresh process for each selected case. The UI marker
`OBSERVATION_COMPLETE` is **not PASS**: correlate with independent server
logs and verify cleanup, not just the player callback. Cases A/B require
metadata, observed progression and seek to 10 seconds, successful cleanup,
matching header on every intended request, no other header/cookie, and actual
range evidence. A small fixture may download in one request; that is
inconclusive about seek-triggered range behavior and streaming memory bounds.
Same-origin/cross-origin/downgrade cases must show the expected primary 302,
player error, successful cleanup and **zero** sink requests, even without the
key. Failure before reaching the primary is inconclusive, not a redirect pass.
Use separate bounded log windows and confirm no requests after teardown.
For A-to-B replacement, stale key isolation still needs a same-process
replacement fixture; separate fresh launches are only individual controls.
Also pending: expired/mismatched cert runtime cases, retry behavior, larger
media and storage/cache/metrics review, cancellation during initialization,
physical hardware. The current draft has a watchdog for individual playback
events but not a proven bounded native initialize/deinitialize call; use an
external runner watchdog and do not proceed after uncertain cleanup.

`verify_vega_video_header_fixture.py` implements the per-case observation gate
for redacted server events and exact scoped player markers. It requires a
completed log (including a controlled post-close observation window), and
rejects missing evidence, unexpected routes, keys, cookies, sink requests,
and failed or uncertain cleanup. It cannot itself prove the operator captured
all late requests. Test runner automation and the complete log capture/phase
isolation procedure still need to be implemented and validated.
