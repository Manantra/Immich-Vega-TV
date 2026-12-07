# Development roadmap

Updated 2026-12-07. Completed items are scoped to the evidence
described, not claims of production readiness.

## Strategic publication milestone — December 31, 2026 (SBAP)

- [ ] Confirm developer-level eligibility, existing publication status, free-app treatment, opt-in and exact cutoff with Amazon.
- [ ] Prioritize the separate Fire OS candidate if it satisfies all release gates; target submission by December 15 conditionally.
- [ ] Consider a shared Appstore listing with separate OS release tracks, subject to identity, rights and metadata review.
- [ ] Verify public publication by the cutoff if safely achievable. Do not confuse review or approval with a live listing.

See [SBAP publication strategy](SBAP_RELEASE_STRATEGY.md). Vega's live-login,
native media, physical hardware and distribution gates remain independent
of the deadline. No expedited unsafe release or placeholder submission.

## Milestone 0.1 — Vega proof of concept

- [x] Generate an official Vega SDK 2.0 React Native project.
- [x] Select a development application identifier (com.manantra.immichvegatv; final distribution review remains).
- [x] Build three development architectures and launch on the simulated TV.
- [x] Exercise directional focus, select and back in offline UI tests.
- [x] Implement local URL validation and read-only client policy.
- [x] Implement automated host tests for authentication and request handling.
- [x] Verify the actual app client against disposable Immich 3.4.2, including independent-account isolation.
- [x] Add provisional exact reported-version admission for the future live setup (3.4.2 only; live gate remains closed).
- [ ] Review and approve the final supported-version policy. Defer real-server runs of v2.7.5 and v3.2.0, both covered by November security advisories; retain offline protocol compatibility tests.
- [ ] Verify production native HTTPS, credential input and private-image handling before enabling live login.
- [ ] Verify a platform-backed secure storage design before any credential persistence.
- [ ] Build and test on supported physical Fire TV hardware.

## Milestone 0.2 — Photo browsing

- [x] Offline album and timeline browsing, pagination, loading/empty/error states.
- [x] Remote focus restoration and accessible focus indicators.
- [x] Fullscreen photo viewer and configurable slideshow controls.
- [x] German and English localization.
- [x] Confirm shared album grant/revoke semantics on actual Immich 3.4.2 (server contract only).
- [x] Confirm directional partner-sharing, timeline inclusion and revocation on actual Immich 3.4.2 (server contract only).
- [x] Verify actual app client shared-album grant/revoke behavior on Immich 3.4.2 (fresh client per phase; no native cache proof).
- [x] Verify actual app client partner timeline behavior on Immich 3.4.2 (five separate client processes).
- [x] Verify same-client retained cursors across actual album and partner permission changes (Immich 3.4.2 hosted session; no native cache proof).
- [ ] Integrate and verify private-image delivery/ownership on Vega without silent quality degradation.

## Milestone 0.3 — Media and comfort

- [x] Read-only favorites, people browsing and video metadata API contract.
- [x] Offline bundled-video playback proof of concept.
- [ ] Verify authenticated video streaming and native player behavior on target hardware.
- [ ] Consider phone-assisted setup without introducing a public credential relay.

## Critical path to live login

- [ ] Resolve or safely bound the reproduced renderer memory retention with official platform guidance or matched tests on an appropriate supported runtime.
- [ ] Verify the integrated native HTTPS transport, cancellation, lifecycle and image ownership on Vega, including account change/disconnect and background recovery.
- [ ] Review the final data retention, credential storage, trust policy and target version matrix.
- [ ] Explicitly approve any live-login release-gate change only after the required evidence exists.

The real-server host contract is green, not a substitute for these
device-side gates. See [live connection evidence](LIVE_CONNECTION_GATE.md)
and [renderer support reproduction](VEGA_RENDERER_SUPPORT.md).

## Milestone 0.9 — Appstore beta

- [ ] Test real hardware, including constrained memory and network interruption.
- [ ] Verify HTTPS, local-network access and credential handling.
- [ ] Prepare original artwork, final privacy policy and synthetic reviewer demo account.
- [ ] Resolve GPL distribution obligations, third-party notices and Immich branding.
- [ ] Verify current Amazon Appstore packaging, signing and submission requirements.

## Milestone 1.0 — Release

- [ ] Publish source and corresponding release artifacts.
- [ ] Submit to Amazon for review; acceptance is not guaranteed.

## Open decisions

Final distribution identifier/branding review, supported device and server
version matrix, secure storage API and local HTTP policy. Never commit signing
keys or reviewer credentials. HTTPS verification and the live-login gate are
not relaxed by this roadmap.
