# Immich Vega TV

An independent, open-source, remote-friendly Immich client for Amazon Fire TV devices running Vega OS.

**Status (2026-12-10):** Active development. An offline TV prototype
and experimental native HTTPS integration are under test. Live server
login remains disabled. No public installable release or Amazon Appstore
listing is available.

**Looking for the app source?** The current code, tests and technical
documentation are on the
[feature/immich-photo-mvp development branch](https://github.com/Manantra/Immich-Vega-TV/tree/feature/immich-photo-mvp).
The default branch contains the reviewed overview; the development
branch is not a production release.

- [Source code](https://github.com/Manantra/Immich-Vega-TV/tree/feature/immich-photo-mvp/src)
- [Technical documentation](https://github.com/Manantra/Immich-Vega-TV/tree/feature/immich-photo-mvp/docs)
- [Integration pull request](https://github.com/Manantra/Immich-Vega-TV/pull/2)
- [GitHub Actions](https://github.com/Manantra/Immich-Vega-TV/actions)
- [Development workflow](https://github.com/Manantra/Immich-Vega-TV/blob/feature/immich-photo-mvp/docs/CONTRIBUTING.md)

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

The `main` branch is reserved for reviewed changes. Development takes place on `develop` and feature branches.

## Security

Never submit real API keys, personal server URLs, private photos or credentials in issues, logs or commits. The initial app will use read-only API permissions, HTTPS by default and platform-backed credential storage. No destructive actions are planned.

## License and affiliation

GPL-3.0; see [LICENSE](LICENSE). This is an independent community project, not an official Immich or Amazon product. Branding and Appstore distribution requirements must be reviewed before release.
