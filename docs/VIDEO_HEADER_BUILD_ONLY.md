# Standalone video header diagnostic: hosted build-only preparation

The proposed workflow is restricted to the diagnostic branch and a disposable
GitHub-hosted Linux x86_64 runner. The production feature branch, runtime,
credentials, network fixture, and trust store are untouched. It runs host
TLS/observation tests first, then generates a fresh separate Vega project,
checks its public SDK types, builds x86_64, validates ABI using VPT, checks
unpacked identity and runtime, and uploads a short-lived diagnostic VPKG.
No device is started or installed. The VPKG is not an Appstore candidate.

A new workflow may not offer manual dispatch until it exists on the default
branch. To avoid a main-branch change, use the narrow branch/path push trigger
only after explicit approval. The trigger commit must change exactly
`.github/diagnostic-video-build.request`, with the single line
`build-only <full SHA of reviewed parent commit>`. The script checks this
again before generation. The request file is deliberately absent from this
patch. Do not send an approval marker together with other source changes.
Manual dispatch, if available, requires `approve_build=true` and the same
exact branch. The workflow does not start on ordinary preparation commits.

Build-only admission is separate from runtime admission in the original
fixture draft: no player requests can be made until a trusted isolated route
is reviewed. A passing build is not evidence that native video/TLS works.
SDK 2.0.15159 and media 2.3.5 are pinned; other template dependencies are
resolved by the official tools, not fully immutable. The existing official
media configuration is reused without changes. Package identity checks use
`com.manantra.immichvideoheaderfixture` and reject the production prefix.
No new test certificates or private keys are packaged.

The hosted build and actual SDK typecheck are still pending. Local tests and
syntax checks do not replace them. The diagnostic remains experimental.
