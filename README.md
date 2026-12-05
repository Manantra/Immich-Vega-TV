# Vega renderer support reproduction — topic 30094

These are the two reviewed support archives for the [Amazon Developer Community report](https://community.amazondeveloper.com/t/30094).
They contain original synthetic reproduction code, validated phase summaries and reduced numeric Memory Monitor JSON for the two renderer-only experiments. No app release, real Immich media, credentials, raw device logs or signing material.

- Source reproduction: vega-renderer-support-review.zip
- Reduced numeric measurement supplement: vega-renderer-support-followup-review.zip

Both runs were on the official Vega Virtual Device (OS 2.0, SDK 2.0.15159), not physical hardware. Measurements do not establish a leak or cache eviction behavior. The supplement is not the full original Memory Monitor JSON envelope. Each archive contains SHA256SUMS.
