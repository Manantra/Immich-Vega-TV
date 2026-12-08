# R16 — reviewer environment plan (2026-12-08)

Preparation only. No endpoint provisioned, Docker started, certificate issued,
DNS changed, account created or external access granted. The photo client
login gate remains closed. Review environment and private test instructions
must match the exact approved release; a synthetic offline demo is not
a substitute for the working live client.

## Isolation and account model

- Dedicated disposable Immich instance with its own database, storage,
  network and distinct TLS identity. Never connect reviewer traffic to
  the operator's production Immich account or personal library.
- Start from the already exercised 3.4.2 contract only if its current
  security advisory review permits it. Re-run contract and actual device
  tests for any different server version. Record the server image digests.
- Synthetic images created for testing, with known licenses and no private
  faces, locations, EXIF, names, secrets or copyrighted test media.
  Include timeline pages, albums, empty album, favorites, visible people
  metadata where supported, shared album and account-isolation controls.
- Reviewer is a regular non-admin account. Separate administrative
  bootstrap and isolation-control identities. Give the reviewer API key
  only the read permissions required by the actual shipped setup
  (currently asset.read, album.read, person.read, server.version).
  Confirm the actual permission identifiers against the tested server.
- Dedicated valid public-trust HTTPS hostname and certificate chain
  verified against the exact packaged CA. Separate bounded synthetic
  TLS/redirect failure fixtures from the public review account.
- Reject administrative endpoints at the review boundary where feasible;
  verify the allowed API routes end to end. No open registration,
  unnecessary ports, default credentials, public API-key distribution
  or public diagnostic log access. Review rate limits for compatibility
  with legitimate reviewer traffic. No trust bypass.

## Deployment and acceptance sequence

1. Obtain approval for the specific host, network boundary, domain,
   certificate and exposure window. Review resource budget and current
   service ownership; do not restart existing Docker workloads implicitly.
2. Pin approved server/dependency images; allocate isolated persistent
   volumes and a separate network. Ensure machine learning and other
   unnecessary resource-heavy jobs are disabled if compatible with the
   review data. Verify the synthetic fixture before any exposure.
3. Generate credentials locally, store them in the approved private
   channel, keep them out of source, build bundles, screenshots, command
   arguments, public logs and GitHub. Do not copy secrets into this plan.
4. Verify TLS chain offline via check-public-https-identity.py, then actual
   external reachability and hostname trust from the supported device.
   Verify read permissions, denial of mutation, account boundaries,
   logout, token revocation and no unintended destination requests.
5. Test the actual release binary in the reviewer environment, including
   input, gallery, slideshow, background/reconnect and error paths.
   Verify the exact account works from outside the operator's network,
   with no VPN, private DNS or manual CA installation needed.
6. Confirm availability for the planned review window; define monitoring,
   incident contact, extension procedure and owner. Keep server/health
   logs minimal and avoid sensitive headers or personal data.
7. Enter access information only into the authorized private review
   instructions when the exact submission is approved. Verify it works
   after the final build and before submission. Never share credentials
   in public listing, forum, GitHub or app binary.
8. Keep the environment available while review is pending. After the
   reviewer no longer needs it, revoke the review key, close exposure,
   stop isolated services and dispose of synthetic data only after
   verifying exact resource ownership and retention requirements.

## Private instructions template (not filled; do not publish)

- HTTPS server URL: supplied privately after endpoint approval.
- Read-only review API key: supplied privately after creation.
- Enter the server address, continue, enter the API key, connect.
- Open albums and timeline, select a photo and start/stop slideshow.
- Expected: synthetic library images; no personal user data.
- Return to the app after backgrounding; reconnect as required.
- Report failures using the approved support channel. Do not request
  administrator access or change TLS trust settings.

Final instructions must be tested on the actual release and translated
where needed. Record the approved review availability dates and key
revocation plan outside version control. No actual reviewer account,
certificate, URL or availability is claimed by this document.

## Acceptance evidence (all open)

Record actual fixture image/server version and image digests, pinned
CA and leaf/intermediates validation, restricted-account permission
tests, outside-network connection, exact release device/package,
feature tests, availability owner, private instructions reviewed and
post-review cleanup plan. Bind to the R16 evidence for the exact
candidate; a plan or synthetic host-only test is not acceptance.
