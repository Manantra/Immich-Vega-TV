# Native build gate

This experimental build uses the official Vega CLI on GitHub-hosted Ubuntu. Both initial attempts failed before app compilation because the SDK versions 2.0.10945 and 2.0.13377, taken from Amazon documentation examples, are no longer available on the main channel. The second run successfully queried `vega sdk list-remote` and reported 2.0.15159 as latest, released November 18, 2026, alongside 2.0.14568 and 2.0.13986. The third attempt pins 2.0.15159 from that actual list. The pin is intentionally retained for reproducibility. Installation and app compilation remain to be verified.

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

Replace COMPONENT_ID with the actual manifest interactive component ID; do not assume the package ID alone is the component ID. On ARM64 hosts use the aarch64 package. See [Amazon's run instructions](https://developer.amazon.com/docs/vega/2.0/run-apps). The script starts the VVD, installs and launches the app and queries its running status. It leaves the device open for visual inspection. It does not assert successful rendering, media decoding, remote navigation or safe networking. Complete the manual checks in VEGA_SETUP.md before enabling live login.
