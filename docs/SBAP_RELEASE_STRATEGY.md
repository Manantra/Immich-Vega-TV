# Appstore publication strategy and SBAP cutoff

Reviewed 2026-12-07. Planning only, not release authorization.

## Official cutoff and unresolved account questions

Amazon updated its Developer Services Agreement on 2026-12-01.
The SBAP schedule and current program page require an app published in the
Amazon Appstore no later than 2026-12-31, and aggregate Appstore revenue
below USD 1 million in 2026 and every subsequent calendar year. New
participants are not accepted from 2027-01-01. The wording is developer-
level, not a per-Vega-binary publication requirement. Check the actual
developer identity, eligibility and applicable account terms with Amazon.

- https://developer.amazon.com/support/legal/da
- https://developer.amazon.com/docs/reports-promo/small-business-accelerator
- https://developer.amazon.com/docs/app-submission/add-release-details
- https://developer.amazon.com/docs/vega/2.0/app-submission

Submission, review, approval and public availability are distinct. Target
the public Live on Appstore status, not merely an upload, approval or
private Live App Test. Do not rely on a staged rollout as qualification
without confirmation. Amazon has not confirmed the exact cutoff timezone,
whether a first free app without IAP qualifies in this account's situation,
or how SBAP participation/registration is recorded after the cutoff.
The quoted eligibility conditions do not establish this account's status.
A free app does not directly generate sales royalties or revenue-based
credits. Do not monetize or provision AWS solely to meet the deadline.

## Platform decision

Prioritize evaluation of the existing Fire OS candidate for a useful,
safe initial release. The other project's local fire-os branch at a4e7b81
has initial Quality Central install/launch/exit evidence on Fire OS 6/7/8,
but optimized APK retest, startup and playback/memory evidence, account
isolation and final signed release checks remain open according to
docs/store/release-checklist.md. Its publisher, branding, GPL corresponding
source and distribution review, privacy, reviewer access, store assets and
actual listing status still require verification. This is a read-only
cross-project assessment, not an Android release approval. No Android
files, review instance, signing material or console settings were changed.

Vega has green host contracts, a closed live-login gate, outstanding
renderer retention and native HTTPS/credential/image ownership evidence,
no confirmed physical hardware tests, and pending platform guidance on
secure storage and authenticated playback. Do not submit a diagnostic
package, offline-only placeholder masquerading as a working client, or
weaken these gates to obtain SBAP eligibility.

Amazon documents one listing with separate Fire OS APK and Vega VPKG
release tracks sharing an ASIN and metadata. Evaluate this option after
verifying package identities, ownership/rights, feature claims and account
configuration; no listing merge, creation or identifier change authorized.
Vega may follow later under the same developer if supported and approved.

## Schedule (targets, not promises)

- Dec 7–10: confirm eligibility and actual listing status, select viable
  Fire OS candidate, review existing blockers and plan remaining official tests.
- Dec 11–14: close safety, legal, signing/source and store-readiness gates.
  Defer optional features only when the resulting binary and listing are
  accurate, useful and compliant.
- Dec 15: conditional target for first public-review submission, only if
  all mandatory release gates pass and operator explicitly authorizes it.
- Dec 16–30: review feedback, retest changes, and monitor publication.
  Amazon suggests contacting support after six days in review; this is
  not a guaranteed review duration. Do not assume approval equals live.
- Dec 31: verify actual public availability and account eligibility with
  Amazon; document evidence without exposing account identifiers.
- If safety/rights/review cannot be completed, miss the deadline rather
  than distribute an unsafe or misleading app. Vega retains its independent
  release gates and may be released later.

## Proposed private developer-support clarification (not sent)

Given the updated SBAP terms, does an otherwise eligible developer who
first publishes a free Fire TV app (without in-app purchases) by
December 31, 2026 satisfy the publication requirement for 2027 onward?
Does a subsequent Vega OS version, under the same developer account,
remain within the developer's eligibility, including when added to a
separate release track? Is any SBAP registration or opt-in required before
the cutoff, and which timezone/status defines timely publication?
How can the developer verify eligibility in the Developer Console?
No account status, payment information or program enrollment was accessed
or changed in this review. A support inquiry and any external submission,
signing, monetization, enrollment or terms acceptance require separate
explicit authorization.

## Private support update (2026-12-08)

The earlier unsent clarification section is historical. The approved
questions were submitted through the developer support portal. Last
reviewed status remains pending Amazon action (case created and last
updated December 7). The private case identifier is not repeated in
this public documentation. No eligibility, registration or publication
confirmation, and no new follow-up sent in this documentation step.
