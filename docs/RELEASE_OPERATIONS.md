# R19 — maintenance and release operations (2026-12-08)

Internal draft. No public support address, telemetry, automation,
scheduled service, release or account change created.

## Before the first submission

- Confirm approved publisher and public support/security contact.
- Prepare public DE/EN setup guidance covering supported device/server
  versions, HTTPS requirements, read-only key permissions, session-only
  connection, logout/background behavior and unsupported features.
- Publish accurate privacy and corresponding-source materials only after
  rights review; identify exact version, source commit, artifact digests
  and supported architecture. No diagnostic package as a release.
- Maintain a private review environment owner, availability plan and
  revocation/cleanup procedure (REVIEW_ENVIRONMENT.md).
- Define a support triage owner and check cadence. No autonomous monitoring
  is configured. Do not promise response times that cannot be staffed.
- Keep a release evidence record and the explicit operator submission
  decision separate. R18 is never closed by an automated check.

## After release (proposed procedure)

For incoming reports, collect app version, device/OS, server version,
general error category and reproduction steps using synthetic data where
possible. Ask users not to share API keys, private server addresses,
personal photos, unredacted logs or crash dumps publicly. Use a private
approved channel for any necessary sensitive diagnostic exchange.
Treat suspected cross-account visibility, credential exposure or TLS bypass
as urgent security incidents: preserve sanitized evidence, assess affected
versions, consider disabling distribution through approved console controls
and coordinate a reviewed fix. Never disable verification to restore access.
Recommend key revocation when exposure is plausible; do not claim remote
deletion or revoke a user's key without authorization.

Review upstream Immich, curl, c-ares, OpenSSL, public CA changes, React/SDK
and Amazon platform advisories before each release and on a regular
operator-managed cadence (proposed weekly). Record affected versions,
mitigation, exact tested versions and decision. Do not automatically
upgrade or add server support based solely on a version number.
Monitor existing renderer, keystore and video support threads when
there is a material update; do not duplicate escalations.

## Updates and rollback

Use a separate reviewed branch, tests, exact dependency pins, native
device checks and package validation. Test upgrade from the current
store version, preference compatibility and safe recovery of temporary
images. Rebuild and re-review affected artifacts; never reuse an old
approval for a changed binary. Record release notes, update source
delivery and store claims, then obtain explicit submission approval.
If a serious regression is confirmed, evaluate a store-supported
withdrawal or corrective release. Do not assume version downgrades,
remote kill switches or rollback are supported. Verify current Amazon
console controls first. Keep support guidance and affected versions
current. No analytics, remote switch or background agent is added.

## Acceptance checklist

Public contact and documentation approved, vulnerability reporting
route tested, rights/source delivery verified, named maintenance owner,
advisory review cadence, incident procedure, update and withdrawal
procedure, and review cleanup plan. These are preparation tasks; actual
post-release operations cannot be evidenced before publication.
