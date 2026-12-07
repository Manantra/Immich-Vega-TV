# Video header diagnostic: hosted build evidence and direct TLS admission

2026-12-07. Diagnostic branch only. Build source commit:
`341a7ed9d1fa46e1004d095f4f9ab5969ba77220`.

## Verified hosted evidence

- [Build 47695280298](https://github.com/Manantra/Immich-Vega-TV/actions/runs/47695280298): both host and package jobs succeeded, including SDK typecheck, x86_64 Release package build, VPT validation, unpacked manifest and runtime checks, and artifact upload. No VVD was started.
- Package job 146226808030 recorded resolved media 2.3.5, component `com.manantra.immichvideoheaderfixture.main`, and `PASS standalone diagnostic package; runtime and TLS trust not tested.` SDK doctor recommended a tilde range; the resolved installed version was checked at build time as 2.3.5. Not a fully immutable dependency graph.
- VPKG SHA-256 from the build log: `0690dc08e92dc7785b9df5c7f47a38c73195711b6ff775ebc40bd9b840d7e1ef`.
- [Artifact 16006523209](https://github.com/Manantra/Immich-Vega-TV/actions/runs/47695280298/artifacts/16006523209) (48,357 bytes): archive digest from GitHub metadata `sha256:510c8234695ed95cbe16e9823230297b244d493f9cea6d911f1fc1d02929ceda`; scheduled expiry 2026-12-13 20:06:17 UTC. These are reported digests, not independently downloaded/rehashed bytes. Revalidate both archive and package before installation. If expired, rebuild only with renewed approval.
- [Core API 47695280233](https://github.com/Manantra/Immich-Vega-TV/actions/runs/47695280233): both core and native-https jobs succeeded.

## Documented route and proxy options

Official Vega SDK 2.0 CLI reference describes device-specific forward/reverse port forwarding and corresponding stop commands. The Charles and Vega Studio network proxy guides include media-player traffic and app-packaged proxy certificate configuration. Charles documents `10.0.2.2` as the VVD proxy host. These documents do not establish direct native-player trust of an arbitrary private CA or direct reachability from the media service to guest loopback. A proxy changes the network path and TLS peer; proxy observations cannot certify unproxied certificate validation or redirect handling. Do not treat DRM `setServerCertificate` as a TLS trust API.

References:
- https://developer.amazon.com/docs/vega/2.0/cli-tools
- https://developer.amazon.com/docs/vega/2.0/charles-proxy
- https://www.developer.amazon.com/docs/vega/2.0/network-proxy
- https://developer.amazon.com/docs/vega-api/2.0/interfaces.MediaKeys.amazon-devices_react-native-w3cmedia
- https://letsencrypt.org/docs/challenge-types/

## Proposed direct TLS experiment (not approved for execution)

Prefer an operator-controlled dedicated DNS name and publicly trusted certificate, with ordinary hostname verification and no HTTP proxy. ACME DNS-01 permits certificate issuance without exposing the media server to the Internet. This requires explicit domain/DNS authorization, a secure certificate lifecycle, and a separately verified route from the disposable VVD. Do not use any existing Immich instance, production wildcard key, production DNS credentials, public relay, public media listener, or repository-stored private key. Do not assume a CA is in the actual player trust store. DNS-01 itself does not solve routing; local DNS mapping, guest reachability and DNS rebinding protection need evaluation. Do not publish a loopback/private-address DNS record or change a resolver without separate review. The current build hardcodes loopback URLs and must be adapted and rebuilt for a DNS certificate; it cannot establish positive public-CA TLS against its current IP URL.

First prove authorized routing to both isolated origins, correct certificate chain/name/time, and a positive playback case in a fresh x86_64 VVD. For each negative certificate case use a verified reachable endpoint and matching positive control, not a generic timeout. For redirects, independently establish each sink is reachable and trusted (where TLS applies), then demand zero sink HTTP requests after the primary response. Otherwise a blocked sink is not proof of redirect rejection. Classify header presence/match, never log header values, and retain only synthetic video. Capture phase boundaries and a bounded post-close window, stop server and verify exact cleanup. Current verifier alone cannot establish that the captured events cover all late requests. If the player follows any redirect, or if direct TLS guarantees remain uncertain, do not enable private streaming. A proxy-only debug run, if separately approved, is informational only.

Use a disposable hosted runner where possible; no persistent local or device trust-store changes. Verify exact package ID and package digest, target simulated x86_64 TV, scope forwarding and cleanup to that target. No production app install/uninstall. A later direct test must also cover seek-triggered requests, larger-media resource bounds, stale credentials during same-process replacement, release, storage/metrics, and physical devices. Do not infer these from this build.

Open question for Amazon: supported app-scoped trust configuration for direct W3C VideoPlayer URL-mode HTTPS on VVD and retail Vega, without proxy or system CA changes; redirect/header contract (same/cross-origin, downgrade, retries/ranges); any supported redirect-deny mode. No new forum post, domain/DNS/certificate provisioning, device modification, hosted run, or production gate change was performed for this review.
