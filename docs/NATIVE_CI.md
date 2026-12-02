# Native build gate

This experimental build uses the official Vega CLI on GitHub-hosted Ubuntu. Both initial attempts failed before app compilation because the SDK versions 2.0.10945 and 2.0.13377, taken from Amazon documentation examples, are no longer available on the main channel. The second run successfully queried `vega sdk list-remote` and reported 2.0.15159 as latest, released November 18, 2026, alongside 2.0.14568 and 2.0.13986. The third attempt pins 2.0.15159 from that actual list. The pin is intentionally retained for reproducibility. Installation and app compilation remain to be verified.

- [First attempt](https://github.com/Manantra/Immich-Vega-TV/actions/runs/46985277357)
- [Second attempt and remote version list](https://github.com/Manantra/Immich-Vega-TV/actions/runs/46985622220)

The workflow is opt-in: it runs when its own workflow file is changed on the feature branch, or manually after the workflow is on the default branch. It does not publish an Appstore release. It installs the SDK without the virtual device, generates the native project, resolves SDK-compatible dependencies, checks the project with Vega doctor and builds. Only successful nonempty VPKG files are uploaded as short-lived development artifacts.

No Amazon credentials, signing keys or private server data are required or supplied by the workflow. If SDK/registry access fails, do not disable certificate checks or expose credentials. Review the error; use a trusted development host or a scoped secret in a separately reviewed workflow if genuinely required.

Build success does not prove app startup, remote focus, local video playback, storage behavior, networking safety or physical-device compatibility. See [VEGA_SETUP.md](VEGA_SETUP.md). Live login and private streaming remain disabled.
