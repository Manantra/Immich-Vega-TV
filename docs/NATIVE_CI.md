# Native build gate

This experimental build uses the official Vega CLI on GitHub-hosted Ubuntu. The first run tests whether the SDK and dependencies can be installed without private credentials. The first run failed because the example version 2.0.10945 in Amazon's CI documentation is no longer available on the main channel. The second attempt pins 2.0.13377, shown in Amazon's [SDK installation documentation](https://developer.amazon.com/docs/vega/latest/install-vega-sdk). Availability is checked through the CLI; the second run remains experimental.

The workflow is opt-in: it runs when its own workflow file is changed on the feature branch, or manually after the workflow is on the default branch. It does not publish an Appstore release. It installs the SDK without the virtual device, generates the native project, resolves SDK-compatible dependencies, checks the project with Vega doctor and builds. Only successful nonempty VPKG files are uploaded as short-lived development artifacts.

No Amazon credentials, signing keys or private server data are required or supplied by the workflow. If SDK/registry access fails, do not disable certificate checks or expose credentials. Review the error; use a trusted development host or a scoped secret in a separately reviewed workflow if genuinely required.

Build success does not prove app startup, remote focus, local video playback, storage behavior, networking safety or physical-device compatibility. See [VEGA_SETUP.md](VEGA_SETUP.md). Live login and private streaming remain disabled.
