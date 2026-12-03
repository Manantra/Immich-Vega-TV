# Immich Vega TV

An independent, open-source, remote-friendly Immich client for Amazon Fire TV devices running Vega OS.

**Status:** Native build, SDK TypeScript check and package integrity passed on Vega SDK 2.0.15159 ([verified development packages](https://github.com/Manantra/Immich-Vega-TV/actions/runs/46996689101)). The corrected full app passed three process-liveness checks on the Vega Virtual Device ([device run](https://github.com/Manantra/Immich-Vega-TV/actions/runs/46994982868)). The aarch64 build has also been inspected on an M4 Mac: the library, two timeline thumbnails and first photo preview were verified visually. The compact gallery now passes the ID-based offline UI scenario ([CI run](https://github.com/Manantra/Immich-Vega-TV/actions/runs/47005225251)), and a local M4 build confirmed all three synthetic thumbnails and playback of the bundled silent 20-second test video. Full focus navigation, pause/seek/audio, physical Fire TV hardware and secure live-server transport remain unverified. No Appstore release is available.

## Goals

- Browse personal photos, albums and shared albums on a television.
- Navigate entirely with a Fire TV remote.
- View photos full screen and play slideshows; add video playback after the photo MVP.
- Connect directly to a user-managed Immich server, without a project-operated backend or telemetry.
- Prepare for distribution through the Amazon Appstore.

## Development

The intended foundation is Amazon's official Vega SDK 2.0 helloWorld template (React Native 0.83), using TypeScript. Generate the native project with the official SDK rather than using a generic Android React Native template.

- [Vega developer documentation](https://developer.amazon.com/docs/vega/2.0/)
- [Hello World template](https://www.developer.amazon.com/docs/vega/2.0/hello-world)
- [Immich documentation](https://docs.immich.app/)
- [Development roadmap](docs/ROADMAP.md)
- [Vega setup and test checklist](docs/VEGA_SETUP.md)
- [Native CI and virtual-device launch checks](docs/NATIVE_CI.md)
- [Privacy notice (draft)](docs/PRIVACY.md)
- [Release licensing preparation (draft)](docs/RELEASE_LICENSES.md)

The `main` branch is reserved for reviewed changes. Development takes place on `develop` and feature branches.

## Security

Never submit real API keys, personal server URLs, private photos or credentials in issues, logs or commits. The initial app will use read-only API permissions, HTTPS by default and platform-backed credential storage. No destructive actions are planned.

## License and affiliation

GPL-3.0; see [LICENSE](LICENSE). This is an independent community project, not an official Immich or Amazon product. Branding and Appstore distribution requirements must be reviewed before release.
