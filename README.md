# Immich Vega TV

An independent, open-source, remote-friendly Immich client for Amazon Fire TV devices running Vega OS.

**Status (2026-12-05):** Offline TV prototype with albums, timeline, favorites, people, video metadata, fullscreen photos, slideshow settings and German/English localization. Six automated offline remote-UI scenarios passed on the Vega Virtual Device ([UI test](https://github.com/Manantra/Immich-Vega-TV/actions/runs/47466623924)). Official SDK 2.0.15159 development packages for aarch64, armv7 and x86_64 passed build/package validation ([build](https://github.com/Manantra/Immich-Vega-TV/actions/runs/47472330019)). The platform-independent app client passed the isolated real Immich 3.4.2 API contract with synthetic photo/video/person fixtures and independent-account access checks ([API test](https://github.com/Manantra/Immich-Vega-TV/actions/runs/47538759446)). These are development results, not a release certification. Real server login is disabled: native HTTPS integration, private-image lifecycle/memory behavior, authenticated video playback, physical Fire TV tests and distribution review are still open. No Appstore release is available.

## Development checkpoint (2026-12-10)

Local ARM64 and ARMv7 development packages passed build and package
validation. A separate ARM64 Vega virtual-device test verified bounded
image admission and release acknowledgements using synthetic local TLS
fixtures. The public-CA real-server test, renderer and sustained memory
validation, physical-device testing, reproducible dependency installation
and SDK distribution-rights review remain open. Live login remains disabled.
No downloadable release or Appstore availability is claimed.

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
- [Live connection safety gate and real-server test evidence](docs/LIVE_CONNECTION_GATE.md)
- [Vega renderer investigation and support reproduction](docs/VEGA_RENDERER_SUPPORT.md)
- [Privacy notice (draft)](docs/PRIVACY.md)
- [Release licensing preparation (draft)](docs/RELEASE_LICENSES.md)

The `main` branch is reserved for reviewed changes. Development takes place on `develop` and feature branches.

## Security

Never submit real API keys, personal server URLs, private photos or credentials in issues, logs or commits. The initial app will use read-only API permissions, HTTPS by default and platform-backed credential storage. No destructive actions are planned.

## License and affiliation

GPL-3.0; see [LICENSE](LICENSE). This is an independent community project, not an official Immich or Amazon product. Branding and Appstore distribution requirements must be reviewed before release.
