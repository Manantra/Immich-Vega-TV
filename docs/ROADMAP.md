# Development roadmap

## Milestone 0.1 — Vega proof of concept

- [ ] Install the official Vega SDK and generate the React Native 0.83 helloWorld project.
- [ ] Select an original, stable application identifier before distributing packages.
- [ ] Build and launch on the Vega Virtual Device and a supported Fire TV device.
- [ ] Verify remote directional focus, select, back and text input.
- [ ] Verify HTTPS requests and authenticated thumbnail rendering.
- [ ] Implement server URL validation and read-only Immich authentication; never log API keys.
- [ ] Verify platform secure storage before persisting credentials.
- [ ] Verify API compatibility against supported Immich server versions, including v3.
- [ ] Display a small album or photo list and a full-screen photo.
- [ ] Add automated tests for URL validation, authentication errors and request handling.

## Milestone 0.2 — Photo browsing

- [ ] Album and shared album browsing.
- [ ] Pagination, loading, empty and error states.
- [ ] Remote focus restoration and accessible focus indicators.
- [ ] Slideshow controls.
- [ ] German and English localization.

## Milestone 0.3 — Media and comfort

- [ ] Verify Vega-compatible video playback and authenticated streaming.
- [ ] Add favorites and people browsing (read only).
- [ ] Consider phone-assisted setup without introducing a public credential relay.

## Milestone 0.9 — Appstore beta

- [ ] Test real hardware, including constrained memory and network interruption.
- [ ] Verify HTTPS, local-network access and credential handling.
- [ ] Prepare original artwork, privacy policy and synthetic reviewer demo account.
- [ ] Review GPL distribution obligations, third-party notices and Immich branding.
- [ ] Verify current Amazon Appstore packaging, signing and submission requirements.

## Milestone 1.0 — Release

- [ ] Publish source and corresponding release artifacts.
- [ ] Submit to Amazon for review; acceptance is not guaranteed.

## Open decisions

Application identifier, supported device and server version matrix, secure storage API, local HTTP policy, final display name and branding. Never commit signing keys or reviewer credentials.
