# Live connection gate: current evidence and next integration test

Updated 2026-12-05. This is a development gate, not a release
certification. LIVE_CONNECTIONS_ENABLED remains false.

Current result: the disposable Immich 3.4.2 API and actual
platform-independent app-client contract passed with two
independent non-admin accounts, 56 photos, 14 videos, three
persons and two private albums. See the latest evidence at the
end of this document. The test-only Node loopback HTTP adapter
does not establish native Vega HTTPS or image-renderer safety.
Earlier sections below retain historical development evidence;
later dated results supersede earlier pending test statements.

## Exact Immich API contract

The upstream GitHub release API returned v3.4.2, published
2026-11-18 20:14:51 UTC, as the latest stable release at
inspection. The first page of the official release list also
contained v2.7.5 as the highest v2 tag on that page.
Use these two reviewed representatives, not an assertion that
all 2.x/3.x releases are compatible or safe to deploy.
Source: https://api.github.com/repos/immich-app/immich/releases/latest

Downloaded the tagged public OpenAPI documents over normal HTTPS.
The three exact reviewed files (including v3.2.0 added for the cursor migration) are pinned in
scripts/check-immich-api-contract.py. Reproduce in a new local
directory using the official source at the reviewed tags:

    curl -fsS --proto '=https' --max-time 25 https://raw.githubusercontent.com/immich-app/immich/v2.7.5/open-api/immich-openapi-specs.json -o v2.7.5.json
    curl -fsS --proto '=https' --max-time 25 https://raw.githubusercontent.com/immich-app/immich/v3.2.0/open-api/immich-openapi-specs.json -o v3.2.0.json
    curl -fsS --proto '=https' --max-time 25 https://raw.githubusercontent.com/immich-app/immich/v3.4.2/open-api/immich-openapi-specs.json -o v3.4.2.json
    python3 scripts/check-immich-api-contract.py /path/to/that/directory

Review a new upstream version deliberately before pinning it;
the verifier never automatically accepts a changed digest.
Do not commit the upstream schemas. Local report and inputs:
.vega-local/security-gate-review. The checker verifies the seven
reviewed operations, API key header, required query parameters,
response schema references, selected consumed fields and enum
values; it is not a full OpenAPI validator or runtime proof.
Six synthetic checker regression tests passed and are registered
in core CI, which has not yet been rerun remotely.

| Existing read operation | Minimum documented permission |
|---|---|
| GET /server/version | No permission specified |
| GET /albums | album.read |
| GET /albums/{id} (v2 album path) | album.read |
| POST /search/metadata (read-only search) | asset.read |
| GET /people | person.read |
| GET /people/{id}/thumbnail | person.read |
| GET /assets/{id}/thumbnail | asset.view |

The four permissions album.read, asset.read, asset.view,
person.read are the documented union for these operations on
both pinned releases. No full access, write, delete, administrator
or download permission is indicated. Use a disposable regular
test account, not the administrator, and confirm enforcement
by actual requests. The private video stream remains disabled.

Compatibility observations:
- Both schemas still expose all seven operations and the legacy
  nextPage field. In v3.4.2 the MetadataSearchDto fields albumIds,
  personIds, isFavorite, visibility, type and page, and the
  SearchAssetResponseDto.nextPage field, are deprecated since
  v3.2.0. The newer filter and cursor are now implemented and host-tested (see the migration section below).
  Test actual filter/pagination behavior before accepting v3.4.2;
  plan a version-aware migration with regression coverage. Do not
  remove the current v2-compatible behavior or silently drop a
  visibility filter.
- The v3.4.2 duration field is nullable integer milliseconds;
  v2.7.5 uses a string. The current video metadata decoder
  displays only validated strings, so numeric durations are
  previously omitted. Both formats are now decoded and host-tested.
  This does not enable private video.
- Schema inspection cannot show actual authorization, sharing,
  hidden assets, locked albums, response MIME type, pagination
  progress, or server configuration behavior.

## Fresh host regression

On the Mac, the native Session policy and concurrent-shutdown
test passed. All 209 TypeScript tests passed. The ordinary host
HTTPS test initially failed the positive second-origin test:
curl 8.7.1 selected by default pkg-config (system SecureTransport)
returned tls/0/0 for the synthetic IP-address TLS host. No
credential leakage was demonstrated. The exact cause of that
backend-specific observation was not independently isolated.

An explicit repeat of the same suite, with the already installed
Homebrew libcurl 8.23.0/OpenSSL 4.1.0 selected, passed all 46
checks, including 30 redirect sources, zero sink requests, no
cookies, TLS rejection, size limits, timeout and cancellation:

    PKG_CONFIG_PATH=/opt/homebrew/opt/curl/lib/pkgconfig bash scripts/test-native-https.sh

No certificates, trust stores or TLS-verification flags were
modified. This is a host test, not the exact packaged Vega
OpenSSL 3.5.10 build and not a new on-device transport test.
Both log files are preserved locally. Existing device evidence
and native teardown limitations remain documented in
native/transport/README.md. No production code, trust or
package changed.

## Disposable actual Immich deployment: preflight only

Docker Desktop is now reachable (Engine 29.9.2, Compose
v5.6.1, aarch64). The Mac has 24 GiB RAM and about 114 GiB
free disk; the Docker VM reports 8,318,976,000 bytes of total
memory (about 7.75 GiB) and 14 CPUs, with four running containers.
No container names, configurations, credentials or data were
inspected. No workloads were started/stopped, no resource
allocation changed, no images pulled. The official Immich
requirements specify 6 GB minimum, 8 GB recommended, and
at least 2 GB for PostgreSQL if resource limits are configured.
Sources:
https://docs.immich.app/install/requirements/
https://docs.immich.app/install/docker-compose/

A separate disposable test deployment is feasible in principle,
but available VM memory with existing workloads has not been
established. Do not start it on this shared Docker engine
without explicit permission and sufficient measured headroom.
Do not alter the current containers or Docker resource settings.
Prefer a separate Linux VM or other dedicated test environment
if the existing engine cannot accommodate it.

Before deploying:
1. Review the current stable pinned official release, its
   official Compose files, ARM64 images and security advisories.
   Use an isolated Compose project/network and unique data
   directories. Review rendered configuration before starting;
   prevent collisions with existing container names, ports,
   volumes and networks. Bind any host-facing test service only
   to loopback. Do not reuse a production Immich database,
   photo library, shared mount or password.
2. Use synthetic media only, a disposable normal account and
   the four read permissions above. Never print actual API
   keys, auth headers, secrets, or upload diagnostics with keys.
   Test missing permissions as well as positive reads.
3. For an isolated fixture TLS endpoint, use a matching hostname
   and temporary test CA exclusively in an explicitly separate
   diagnostic package (the existing approved test approach).
   Do not merge a test CA into the public bundle or turn off
   certificate/hostname verification. An actual public-CA
   endpoint needs a separately authorized host with a valid
   public certificate. Do not expose a test installation to
   the Internet simply to obtain a certificate.
4. Use the existing official serial-bound Vega tooling and
   only the simulated TV, not Android. A separate diagnostic
   build with dummy/disposable credentials must not expose
   real production login or displace the installed main app
   without a verified rollback plan and approval.
5. Exercise actual version, album listing/detail, album and
   timeline pagination, favorites, people, thumbnail/preview
   and video metadata. Confirm no mutation requests, no
   original/fullsize download, no hidden/locked asset exposure,
   bounded errors, wrong/revoked key, missing permission,
   disconnect, cancellation and credential disposal. Verify
   the actual server request history without retaining keys.
   Test v3 first; review v2 separately rather than exposing
   an old server version publicly.

## Remaining release blockers

- Actual Immich compatibility with the least-privilege key,
  including the v3 search/cursor migration and duration format.
- Production native DNS/worker teardown bounds; diagnostic
  managed-worker alternatives have not been adopted.
- Renderer retention/privacy and sustained memory behavior,
  including physical supported Fire TV verification.
- Trust maintenance/review, complete licensing and final
  Appstore release checks.
- No permanent credential storage or private video stream
  until their own security gates are satisfied.

The offline app remains usable. A positive host test or
documented API contract cannot open the production login gate.

## Version-aware metadata search migration (2026-12-04)

Implemented independently of the resource-blocked Immich
test deployment. The exact v3.2.0 OpenAPI specification was
retrieved from the official tagged upstream source and its
SHA-256 pinned alongside v2.7.5 and v3.4.2. The offline audit
now verifies the nested search filters, order fields, cursor
types, required visibility/trash/favorite response fields
and compatible enum values at the two modern versions.
Read-only review of the tagged v3.4.2 search service confirmed
separate legacy/modern request handling and nextCursor
responses. It is not necessary to know how the server encodes
its cursors; the client treats them as opaque.

The client's existing version() call still returns a supported
major number, but records the search mode from major/minor:
2.x and 3.0/3.1 retain numbered pages; 3.2+ uses filter,
orderBy and nextCursor. Existing major-only synthetic fixtures
keep legacy mode. Explicit malformed minor/patch values fail
instead of selecting a mode. Major-only responses are still
accepted for compatibility, not asserted to be compliant modern
server responses. The real connection path calls version before
browsing. No new request endpoints are needed.

Modern timeline, favorites, people-photo and video searches
explicitly request timeline visibility; modern album searches
use the selected album ID and timeline/archive visibility.
This intentionally excludes hidden/locked media, even inside
an album. The legacy query behavior is unchanged. For modern
responses, unexpected visibility/type, missing or true
isTrashed and mismatched favorite flags fail closed rather
than becoming displayable cards. A server-side membership
filter still needs real-instance verification. Modern order
is explicitly fileCreatedAt descending. Photo page size 50
and video page size 12 remain unchanged. The people-list
endpoint itself still uses numeric pages.

Cursor handles expose only a display page number; the original
token is held in a per-client WeakMap, bound to the exact
query filter and size. They are neither written to disk nor
placed in a URL. Tokens are transmitted only inside the
existing JSON search POST. The client refuses forged,
foreign, wrong-query or version-stale handles before sending
a request; repeated/cyclic cursors, invalid/missing or
oversized tokens, empty nonterminal pages and oversized
result pages fail with a sanitized response error. The
new cursor path caps tokens at 4096 printable ASCII characters
and chains at 1000 pages; if the latter limit is reached with
further results the request fails rather than silently
claiming completeness. These are defensive implementation
limits, not upstream limits. Previous video pages reuse
their original handles; no cursor is reconstructed from a
number. Legacy numeric nextPage remains supported. Modern
failures never fall back to broader legacy filters.

Video metadata accepts the legacy time string or a
nonnegative integer millisecond duration through the
documented 32-bit upper bound, formatted as a time string.
Invalid/unknown values remain absent; no video streaming
or download was enabled.

222 TypeScript tests passed (13 new cursor/version,
duration, session-adapter and failure tests); six offline
API-contract checker regression tests passed, including
the new modern-schema rejection test. All three pinned
specifications passed the extended checker. The native
C++ session policy/shutdown test passed. Native bridge
coverage for the new query uses mocked native envelopes,
not actual Vega HTTPS. No native dependency, trust policy,
permissions, queue/response byte limit or release-gate
change. The current installed bilingual setup app remains
untouched. Mac memory pressure still reported warning
(level 2), so no full Vega build, SDK typecheck, emulator
installation, Docker deployment, or actual server login
was attempted in this step. No remote CI run or push.
Actual 3.2/3.4 server filter semantics, cursor pagination,
and hardware/renderer/teardown stability remain open.

## Modern search exercised through the extended offline demo

To exercise the version-aware client before real server
integration, the app's extended demo now uses a separate
modernExtendedDemoFetch fixture in extendedDemo.ts. It
advertises synthetic version 3.4.2 (including minor and
patch) and accepts only the reviewed modern nested search
shapes, explicit order, page sizes, fixed synthetic origin
and demo key. The small demo still advertises major-only
3 and uses legacy numeric pages. The original extended
legacy fixture is retained for comparison in tests.

Modern timeline and album queries retain the intentionally
short first page (12 photos) followed by six remaining
photos where applicable. This is a fixture choice, not
a claim about real server page length. Modern continuations
use a finite deterministic token specific to the exact
synthetic scope; no arbitrary offset parsing or mutable
cursor registry in the fixture. The client handles these
through the same opaque-page path used by a negotiated
modern server. Unknown scope, token, broadened visibility,
extra filter fields or legacy search body fail rather than
falling back to the legacy search API.

The 18 original synthetic photos, 13 albums and existing
local image bytes are unchanged. The two original synthetic
person galleries and demo video reuse their existing fixture
data; video metadata now exercises integer milliseconds.
Only known read routes delegate to the existing fixture.
The modern response supplies the visibility, favorite and
trash fields used by the client validator. This is a small
synthetic contract fixture, not a fully compliant mock of
all Immich DTOs, nor evidence of server-side filter,
authorization or pagination semantics.

Five additional host tests passed (227/227 TypeScript tests
in total): two-page timeline and media equality, all 13
album galleries and six favorites compared to the legacy
fixture, both people and video duration, strict modern
filter/cursor rejection, and origin/key/mutation/abort
rejection. All six API checker tests also passed. The
existing offline scenarios using open-extended-demo will
exercise the new path after the next approved installation.
No new app screen, live request, image source, native
policy, permission, production login or private video
playback change. The Mac still reported warning-level
memory pressure. No release build, SDK typecheck, app
installation, emulator run or Docker service was started.
Actual Vega runtime and real Immich server verification
remain open.

## SDK typecheck and gallery continuation guard

The current modern-search and extended-demo source passed
the actual installed Vega SDK TypeScript check after the
interrupted previous tool call was confirmed not to have
created a compiler workspace. The 29 source files and
native wrapper were copied into a fresh local verification
directory using the existing generated server-setup
project's tsconfig and dependencies (SDK 2.0.15159).
No dependency installation or package modification.
The verified installed rollback package digest remained
unchanged. The compiler ran with a 384 MiB V8 old-space
limit, a 45-second deadline and critical-memory-pressure
stop guard. This is a compiler heap limit, not a total
process RSS guarantee. Both the unmodified modern-search
snapshot and the final gallery change passed with exit 0.
The final copied sources were byte-checked and hashed.
Local evidence:
.vega-local/modern-search-sdk-typecheck/
.vega-local/modern-search-gallery-sdk-typecheck/

The gallery merge now deduplicates identities on initial
load and continuation, preserves order, updates metadata
for overlapping identities and selects the first genuinely
new photo when it exists. If a nonterminal page adds no
new identities, reject it with the existing sanitized
response error before changing gallery or continuation
state. The user can retry or reopen the gallery; no automatic
retry, skipping a page, fallback query or falsely declaring
the library complete. A duplicate-only or empty terminal
page is accepted. This defensive rule applies to both
numbered and cursor-based searches; a live changing library
may legitimately overlap and require reopening/retrying.

229/229 TypeScript tests passed, including two new gallery
merge tests; six API checker tests passed. SDK typecheck
of the final source passed. Host pressure remained at
warning level 2, four existing containers remained running,
and the isolated Immich test project still had no containers.
No full release build, new package, installation, emulator
input, actual server test or production gate change.
Runtime focus behavior on this edge case remains unverified.

## Hosted actual-server contract preparation (2026-12-05)

The user approved preparation of a disposable hosted test
environment instead of loading the shared Mac Docker engine.
The official release API again reported v3.4.2 (2026-11-18).
The official Compose release asset SHA256 is
1455e3f474687cb96ecb2eab23a0a7268ac5515b094022c66f3902ceb7f0a564.
The reviewed public advisory metadata contains 36 entries,
with no changes in the repeat verification. This is a pinned
review, not a complete vulnerability scan or a guarantee of
security. The server image index is now digest-pinned in
addition to the original database and Valkey image indexes.
Registry metadata confirms linux/amd64 for all three.
No images were pulled or containers started locally.

The isolated test job lives in
.github/workflows/immich-hosted-contract.yml and is called
only from the existing registered native-vega.yml workflow
via its explicit boolean immich_contract dispatch input.
Default false preserves the package-build route. Push and PR
events cannot select the actual-server job. A new standalone
workflow_dispatch file would require registration on the
default branch per GitHub documentation; main is untouched.
See https://docs.github.com/actions/how-tos/manage-workflow-runs/manually-run-a-workflow .
The actual dispatch against the feature branch with this
new input remains unverified. If GitHub refuses, stop rather
than merging or changing the default branch without approval.
Pushing the native workflow change also triggers its normal
package build and Core API tests, not the server job.

After explicit push and execution approval, the intended
manual command is:

    gh workflow run native-vega.yml --repo Manantra/Immich-Vega-TV --ref feature/immich-photo-mvp -f immich_contract=true

The hosted runner requires the exact repository and branch,
workflow_dispatch, GitHub-hosted Linux x86_64, explicit job
opt-in, local default Docker socket, an empty Docker daemon,
at least 7 GiB Docker RAM, 6 GiB host MemAvailable, two
logical CPUs and 12 GiB free disk. It checks project names
and labels, fixed loopback port availability, exact rendered
Compose structure, mounts, images, environment and limits
before pulling. These accidental-use guards are not an
adversarial-runner security boundary. The 25-minute hosted job
has bounded pulls, startup, test and project-scoped cleanup.
A random disposable DB secret is in a private temporary
directory, never printed. Synthetic media and keys are
in memory only; no server logs or artifacts are uploaded.
The server uses a local plain HTTP loopback endpoint for
the API contract only; this deliberately does not test the
Vega TLS path. No TLS exceptions or public trust-store
changes in the app. No production credentials or photos.

The contract script checks the exact server version, creates
a disposable admin for account bootstrap and a separate
non-admin user, creates five synthetic PNGs (three timeline,
one archived, one hidden), an album and two scoped keys.
It exercises album listing/detail, modern cursor traversal
with exact identities/order, favorites, visibility, empty
video/people responses, generated thumbnail and preview.
It checks missing/wrong/revoked key, missing read scopes,
admin, update and original-download denials; the sole
attempted mutation with the read-only key targets a
synthetic asset. Positive setup uses only fixture account
session credentials. Finally it revokes the two keys and
removes only the disposable project and its volumes.

Not covered: real person thumbnail/face and video fixtures,
locked assets, actual Vega transport/decoder behavior, v2
server compatibility, sustained memory/privacy, physical
hardware, final licensing or Appstore approval. The first
real server run may expose differences from the documented
API or image generation behavior. No runtime pass is claimed.

Local checks: seven offline Python regression tests passed
(including fixed target/redirect rejection, cursor guards,
authorization failures, upstream drift and modified Compose
rejections). Shell/Python/YAML syntax and actual Docker
Compose config rendering passed; local invocation guards
refused execution before deployment. Tests are registered
in Core API CI. The initial local Python HTTPS trust backend
could not verify api.github.com; the public metadata checker
now uses platform curl with normal HTTPS verification, no
curlrc, proxy or redirect following. Repeat metadata check
passed on the Mac; no CA/trust changes. The workflow fails
closed on release or advisory drift, metadata errors, or
unexpected pagination. Mac memory pressure remains level 2.
No server started or workflow dispatched; no app source
or live-login gate modified. Explicit approval required
before push and separate actual hosted execution.

## First hosted real-server contract passed (2026-12-05)

Manual workflow 47508635812 at 000461d93904f2052c38bd69ce2964b1b7204cff
succeeded on the first attempt. The new dispatch input routed
only to the reusable contract job; the native package job was
skipped as intended. Separate normal push build 47508635709 and
Core API runs 47508635668 (push) and 47508638751 (PR) also passed.

The actual hosted job ran from 10:17:57 to 10:19:02 UTC (65s).
Its downloaded full log records explicit PASS markers for:
- isolated Compose configuration and unchanged upstream review;
- actual v3.4.2 server version and disposable non-admin account;
- five synthetic image fixtures, album and exactly scoped keys;
- album list/detail, real cursor traversal, favorite and visibility
  filtering, empty video and people responses;
- generated thumbnail and preview;
- missing permissions, wrong key, update/admin/original download
  denials and revocation, then project-scoped cleanup.

The original log is retained locally at
.vega-local/ci-000461d-contract-review/full.log.
Success establishes the reviewed server-side contract at this
version, not a direct Vega connection or rendering result.
No local container or real private server was involved.

The tagged v3.4.2 person DTO and service source were checked
because hasNextPage is optional in the OpenAPI schema.
PeopleResponseSchema defines this optional boolean and
PersonService.getAll explicitly returns the repository's
hasNextPage together with people, total and hidden. There is
no demonstrated client defect here; retain fail-closed decoding.

## Actual app-client integration follow-up (prepared, not run)

Extend the approved hosted fixture rather than opening live login.
tests/immich-hosted/client-contract.ts imports the unchanged
src/immich/client.ts directly under Node 24 (same transform-types
mechanism as Core API CI). Its test-only adapter maps the exact
logical HTTPS .invalid origin to the fixed isolated loopback
HTTP endpoint using node:http. It checks read route, method,
headers, search envelope and exact fixture key; does not follow
redirects, use cookies, or expose original/private video routes.
Responses are bounded to 8 MiB and abort/timeout guarded.
This is not TLS and is not included in production src or the
Vega package. It does not modify normalizeServer or native trust.
The Python harness pipes ephemeral keys and fixture IDs to the
child stdin only. It suppresses raw child stdout/stderr and
reports only fixed known stages. Check the actual client for
version, album metadata, exact timeline/favorites/album photos,
empty people/video, thumbnail/preview data URIs, quality choice,
wrong/limited/revoked key errors. The limited client negotiates
the real server version before the search rejection. The fixture
contains only five images, so the app's normal 50-photo page does
not traverse a second page; the Python server contract does test
actual cursor traversal using a size of two. Real-client
multi-page traversal, nonempty person and video fixtures and
Vega native transport are future independent checks.

Four new transport unit tests, eight Python tests (including
private stdin and sanitized child failure handling), all local
236 TypeScript tests, and local direct client admission refusal
passed. Actual hosted follow-up is not yet executed. Node 24
setup is added to the reusable job only. No app source or gate
changes, no local install or server startup. A new push and
manual execution require explicit approval.

## Hosted client follow-up blocked at upstream review (2026-12-05)

Manual run 47509271179 at f41aaac2d7ad851c69904bb7d16fabb1aaa9d4c8
failed before image pull or server startup. Node 24 setup and
rendered Compose validation passed. The full log (locally
.vega-local/ci-f41aaac-contract-review/full.log) explicitly
reports the upstream metadata review failure, not a client
or Immich failure. Both accompanying Core API runs
47509270795 and 47509275195 succeeded. No client runtime
result exists yet. The same pinned metadata review on the
Mac still succeeds; the exact hosted HTTP/transport failure
is unknown because the previous diagnostics suppressed it.

Keep all release/digest/advisory comparisons unchanged.
Report only fixed endpoint labels, numeric HTTP status/curl
exit code or predefined validation errors; never print raw
responses or curl stderr. Permit one bounded retry with a
two-second delay only for specified transient transport
failures, HTTP 429 or selected 5xx statuses. TLS validation
failure, HTTP 403, redirects, malformed responses,
pagination, release or advisory drift remain fail-closed.
No authentication, TLS overrides or alternate unreviewed
sources were added. Nine offline Python tests (including
retry and rejection cases) and fresh actual upstream review
on the Mac passed. No server, app or native transport change.
The next hosted run requires approval; the diagnostic
improvement does not establish that the original failure
has been resolved.

## Actual app-client integration passed (2026-12-05)

Manual run 47509685235 at e97c6313edd37e159cc28282bebbc67214d7219e
completed successfully, as did Core API runs 47509685100 and
47509689240. The retained full log is
.vega-local/ci-e97c631-contract-review/full.log.
Upstream review passed without a logged retry; the previous
metadata failure's precise cause remains unknown.
The actual v3.4.2 server-side checks passed again, plus explicit
PASS client active contract and PASS client revoked key markers.
This verifies the unchanged TypeScript client's reads, image
data URI conversion, quality selection and tested error mapping
against the small disposable real-server fixture through the
test-only Node loopback adapter. Scoped cleanup succeeded.
No direct native Vega transport or device renderer was tested.

## Real client pagination extension (prepared, not executed)

Increase the fixture from five to 55 distinct 96x64 synthetic
PNGs with valid consecutive UTC dates (including month rollover).
Expected sets: 53 timeline photos, 52 favorites, one archived
photo included in the 54-photo album, and one hidden photo
excluded from all app searches. Check unique uploaded IDs.
The independent Python contract traverses 12-item pages with
the same ordering and visibility filters. The actual client
retains its real 50-item page size: verify exact ordered IDs
on both pages for timeline (50+3), favorites (50+2), album
(50+4), terminal cursor, previous page handle and replay.
Reject timeline cursor reuse across filter scopes and client
instances. Existing small-fixture auth, image and empty video/
people checks stay in place. No larger image rendering workload
is introduced; the server must generate more fixture thumbnails.
Nine Python tests (including unique PNGs and valid date rollover)
and 236 TypeScript tests passed locally. The direct host
execution refusal also passed. The larger real-server fixture
has not yet been executed; server job resource/time limits remain
unchanged. No changes to app source, native transport, private
server or local containers. Live connection gate remains false.
Push and manual hosted run require approval.

## Larger fixture blocked by public API HTTP 403 (2026-12-05)

Manual run 47510733710 at 42538a9bc1072cff96d5c5f9853ccbcd94317780
failed after the rendered Compose check, before pulling images
or starting Immich. Its downloaded log
.vega-local/ci-42538a9-contract-review/full.log explicitly
reports "release: HTTP 403". The 55-photo fixture and actual
client pagination are still untested against the real server.
Core API runs 47510734050 and 47510738842 both succeeded.
The same unauthenticated upstream check succeeds on the Mac.
The HTTP 403 alone does not establish whether the hosted
request hit a rate limit or another access restriction.

GitHub documents an independent REST API rate limit for the
built-in short-lived GITHUB_TOKEN:
https://docs.github.com/en/actions/reference/limits
https://docs.github.com/en/actions/tutorials/authenticate-with-github_token

Use that existing contents:read workflow token exclusively
for the two exact public Immich metadata GET endpoints, with
no added permissions or personal access token. The disposable
job exposes it to the guarded launcher only; the launcher
unsets the exported variable before spawning other processes,
and supplies it to the review checker only. The checker
removes the token from its environment and passes the
Authorization header through curl stdin, not command-line
arguments or the curl child environment. It never follows
redirects, uses a proxy, or prints token/raw response bodies.
The token is not forwarded to the server or client fixtures.
The exact release, asset digest and advisory comparisons
remain unchanged. HTTP 403 remains a hard failure, and
authenticated failure never falls back to an unauthenticated
request or skips review. The built-in token's ability to
read these public endpoints in another repository is not
yet verified on the hosted runner.

Ten Python regression tests passed locally, including fixed
endpoint admission, header injection rejection, token
handling and the existing retry/fail-closed tests. Fresh
unauthenticated upstream review on the Mac, shell/YAML syntax
and non-hosted invocation refusal passed. No personal token
was requested or used. No app, native transport, private
server or local container changes. No workflow dispatched.
Push and manual execution still require approval.

## Hosted metadata token format correction (2026-12-05)

Manual run 47511046418 at eb2f0aa57261e54b3c62c474ed77b9a9c582787d
failed after Compose validation with "invalid metadata token
format", before any metadata HTTP request, image pull, or
server startup. Log retained locally:
.vega-local/ci-eb2f0aa-contract-review/full.log.
Core runs 47511046318 and 47511049326 succeeded.
GitHub documents the new stateless ghs_APPID_JWT installation
token format and warns against fixed legacy token lengths:
https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app

Treat the workflow token as opaque; validate only bounded
ASCII Bearer header syntax (maximum 8192 bytes), including
dots and base64url characters, rather than a legacy length
or local token authentication. No real token was inspected,
printed or decoded. The new format is a plausible explanation
for the previous rejection, not an observed token shape.
Exact HTTPS destinations, stdin-only header, scrubbed child
environment, no redirects and fail-closed review remain
unchanged. No additional privileges or personal tokens.
Eleven Python regression tests passed, including synthetic
long JWT-shaped and legacy tokens, header injection, control
characters and excessive length rejection. Unauthenticated
local review passed again. Hosted authentication and the
55-photo contract remain unverified. No app source or native
transport changes, no local server started. Push and manual
execution require explicit approval.

## 55-photo actual client contract passed (2026-12-05)

Manual run 47511406249 at 10611d8c68f5ae674604862d3226f983454b894c
succeeded, as did Core API runs 47511405630 and 47511409586.
Full log retained at .vega-local/ci-10611d8-contract-review/full.log.
Authenticated upstream metadata review passed without a logged
retry. The opaque Bearer syntax correction worked on the runner.
The actual workflow token was never inspected or disclosed.
The precise reason for the earlier anonymous HTTP 403 remains
unproven; the authenticated run was successful.

The real v3.4.2 server and unchanged app client completed the
55-image contract, including timeline (50+3), favorites (50+2)
and album (50+4), previous handle, replay and rejection of
cross-filter and foreign-client cursors. Both active and revoked
client markers passed. Server-side scope/visibility checks,
image generation and project-scoped cleanup passed.
This tests metadata and selected image responses through the
Node-only loopback adapter; no Vega TLS or renderer load result.

## Real video metadata extension (prepared, not executed)

Retain the successful 55-photo fixture. Add 14 original tiny
silent H.264 MP4 fixtures (96x64 at 4fps, 1.25 to 4.5 seconds,
single encoder thread). Only 13 are timeline-visible; the last
is hidden. Fixed synthetic color and unique creation dates;
generate each in its own temporary directory, independently
check stream and container duration with FFprobe, limit file
size to 256 KiB and bound subprocess time. No external media.
Wait at most 90 seconds for visible fixture metadata, check
millisecond duration, verify actual server search and client
video pages 12+1, previous-page navigation, duration formatting
and cross-type cursor rejection. Playback URL construction is
checked without requesting the video; the test adapter must
reject the playback route. No new scopes, playback support,
native code or production connection changes.

Local FFmpeg 8.1.1 cannot start because its Homebrew-linked
libx265.216.dylib is missing (current x265 cellar 4.3). The
attempt to generate the first synthetic clip failed before
encoding. No global dependencies were installed, upgraded,
relinked or repaired. Mac memory pressure remains level 2.
Use the existing hosted Core CI FFmpeg prerequisites for
the actual two-clip generation/FFprobe regression; the
manual contract checks for FFmpeg and FFprobe before pulling
images. The local encoder test is deliberately skipped.
Local results: 236 TypeScript tests passed; 12 Python tests
passed, one real encoder test skipped. Mock generation and
metadata readiness tests passed; shell/YAML syntax and direct
local client admission refusal passed. Real video fixtures,
server metadata processing, duration equality, ordering and
resource/time behavior remain to be verified. No hosted
execution dispatched, no local Immich containers started.
Push and manual execution require explicit approval.

## Video contract blocked before startup by missing runner tools (2026-12-05)

Manual run 47512408205 at 5f87236d389c5e65839eff6cbb3d858db38719de
failed at the explicit FFmpeg/FFprobe prerequisite check:
"Missing runner FFmpeg tools." No Immich images pulled, no
server started and no real-server video assertions executed.
Full log retained at .vega-local/ci-5f87236-contract-review/full.log.
Core runs 47512408078 and 47512412310 succeeded, including
the enabled real synthetic video generation/probe regression.
The Core workflow already installs missing FFmpeg tools from
the Ubuntu package repositories. Apply the same prerequisite
to the disposable Ubuntu 24.04 integration workflow, before
the guarded launcher and without its metadata token environment.
Bound the preparation step to five minutes and require both
version commands to succeed. Keep the launcher guard and all
server resource, image digest and upstream security checks.
No dependency changes on the Mac; no change to app or transport.
Local YAML structure validation and 12 offline Python tests
passed, with the real local encoder regression skipped because
of the previously documented broken Homebrew dependency.
Hosted prerequisite installation and actual video API contract
remain to be confirmed. Push and manual run require approval.

## Real video metadata and pagination passed (2026-12-05)

Manual run 47512979881 at d8a80ce6947027edf3c571b25a14af9e28b656b0
succeeded, as did Core API runs 47512978935 and 47512982284.
Full log retained at .vega-local/ci-d8a80ce-contract-review/full.log.
FFmpeg preparation, authenticated upstream review, the exact
v3.4.2 server, 55 photo and 14 video fixtures, visible video
metadata duration and 12+1 client pages, previous-page navigation,
cross-type cursor rejection, existing photo and permission checks,
active/revoked client markers and scoped cleanup all passed.
No playback request or device-side video decoding was performed.

## Manual person fixtures (prepared, not executed)

Reviewed the pinned v3.4.2 OpenAPI and tagged person.service.ts:
POST /people (201), POST /faces (201, empty response), and
PUT /people/{id} featureFaceAssetId. The service supports manual
face rectangles and queues a PersonGenerateThumbnail job;
no automatic face recognition required. Use only synthetic
96x64 color-pattern PNGs and a fixed in-bounds rectangle.
Three invented named persons, A and B visible and C hidden.
Eight manual face assignments: A on three timeline photos,
one archived and one hidden photo; B on two timeline photos;
C on one timeline photo. Wait for the three feature previews,
then set feature face assets. All setup writes use only the
disposable non-admin session, never the restricted app key.
Retain the empty-people check before person creation. Assert
exact visible person IDs and names (order not assumed), no
next page, person-specific timeline filters and two generated
person thumbnails through the unchanged actual client. Reject
timeline cursor reuse for a person and missing person.read
on list/thumbnail; reject a person update with the read key.
The Node test adapter adds only exact GET /people/{uuid}/thumbnail
(no mutation, arbitrary path or extra query). No new app scopes.
237 TypeScript tests passed; 13 local Python tests passed,
one real encoder test skipped due to the documented Mac FFmpeg
failure. Pinned API shape, synthetic write/read mock checks,
adapter allowlist and non-hosted invocation refusal passed.
Actual person creation, visibility semantics and thumbnail
generation with ML disabled are not yet runtime verified.
No app/native changes, no local server or system repair.
Push and manual hosted run require approval.

## Person contract blocked by server readiness (2026-12-05)

Manual run 47513848440 at 8a22f925fc9faa8972043e97dbcb0ede358daf78
passed FFmpeg preparation, isolated Compose validation, upstream
review and image pull. The version endpoint did not become ready
during the existing 180-second polling window. The run failed with
"server readiness timeout" before any fixture account or person
creation. Both Core API runs 47513847762 and 47513851235 passed.
Retained full log: .vega-local/ci-8a22f92-contract-review/full.log.
No person API defect or server OOM is established by that log.
No cleanup failure was reported.

Add fixed, bounded diagnostics before scoped cleanup on failure:
enumerate only containers with the exact admitted project and
expected service labels, require exactly one valid container ID
per service, recheck both labels in a formatted inspect result,
and report only allowlisted state/health, OOM boolean and numeric
exit code. No raw inspect, logs, environment or credentials.
Limit each Docker query to four seconds and the diagnostic script
to 30 seconds; diagnostic failure must not block cleanup.
Log explicit cleanup verification success. Readiness timeout now
includes attempt count and the last numeric HTTP status or a
fixed transport/protocol error category. The polling window,
container limits, security checks, scopes and startup procedure
are unchanged. Do not retry startup blindly or increase limits.
15 local Python tests passed, one real encoder test skipped due
to the existing local Homebrew FFmpeg issue. Tests cover exact
project/service scope, missing/ambiguous state, unexpected field
rejection, readiness reporting and unchanged exact version check.
Shell syntax and application gate checks passed. Actual hosted
state diagnostics and person runtime assertions remain unverified.
No app/native code, local Docker workloads or system settings
changed. Push and manual run require approval.

## Real person contract passed (2026-12-05)

Manual run 47514419110 at 45703c7e39aa7fe8f19538131e52494ec3ee2982
succeeded, as did Core API runs 47514418838 and 47514422053.
Full log retained at .vega-local/ci-45703c7-contract-review/full.log.
Server readiness, 55 photo and 14 video fixtures, three named
synthetic persons and eight manual face assignments succeeded.
Visible person listing, exclusion of the hidden person,
timeline-filtered person photos and generated person thumbnails
passed through the unchanged actual client. Missing person.read,
read-key mutation rejection, active/revoked key markers and
explicit scoped cleanup verification passed. No ML or native
device transport was used. The previous transient readiness
failure's cause remains unknown; failure-only container
diagnostics were not exercised on this successful hosted run.

## Independent account isolation (prepared, not executed)

Add a second non-admin account with one independent synthetic
favorite photo and private album, the same four read scopes,
and no sharing. Verify exact second-account lists and searches,
empty people/video views, and generated preview/thumbnail.
Check both directions of foreign album detail and image access
(403 or 404 only), foreign person thumbnail rejection, and
foreign album/person filters (denial or an exact empty page).
Execute actual client checks under the second key, including
own album/chronik/favorites and image, denial of foreign
image/person access, and cross-client cursor rejection.
The independent Python HTTP assertions require 403/404 for
direct foreign reads; the client maps those to permission/server.
Revoke the second key and verify rejection separately before
the original key revocation checks. The existing first-account
exact identity assertions now run while the second account
exists. No new app scopes or production transport changes.
This does not test shared albums, partner sharing, native
renderer isolation, or every possible account-access route.
16 local Python tests passed, one real encoder test skipped
due to the existing Mac FFmpeg dependency failure; 237
TypeScript tests passed. Mock isolation and leak rejection
checks, direct non-hosted invocation refusal and unchanged
application gate passed. Actual multi-user server behavior
is unverified. No local server or system changes. Push and
manual hosted run require approval.

## Independent account test blocked by Immich startup exit (2026-12-05)

Manual run 47515521292 at 2f374701bb66ac8b07a885d6a83e3693dd934269
failed before account or fixture setup, after image pull and 60
readiness attempts over 180 seconds (last: transport error).
Both Core API runs 47515520974 and 47515523785 passed.
Full log retained at .vega-local/ci-2f37470-contract-review/full.log.
Failure diagnostics confirmed:
- immich-server: exited, unhealthy, oom=false, exit=1
- database: running, healthy, oom=false, exit=0
- redis: running, healthy, oom=false, exit=0
Explicit scoped cleanup verification passed. This establishes
the server exited, not its underlying reason or the absence
of all possible resource problems. No account isolation result.

The original short-form Compose dependencies wait for service
startup, not health. A startup race remains a plausible cause.
Use Compose long-form depends_on condition service_healthy for
both database (existing image healthcheck) and Redis (existing
explicit check). This is a conservative test-harness change,
not an upstream Immich fix or a demonstrated root cause.
Retain pinned images, no restart policy, resource limits,
network exposure, credentials, ML-disabled config, 240-second
Compose startup limit and 180-second API readiness window.
Reject missing, optional, service_started or restart-enabled
dependencies and unexpected dependency edges in validation.
16 local Python tests passed, one real encoder test skipped
because of the previously documented Mac FFmpeg problem.
Actual Docker Compose config rendering with synthetic temporary
credentials passed the strengthened validator; both required
dependencies rendered as service_healthy. Config rendering
did not start or modify containers. Runtime effect remains
unverified. No app/native code or system package changes.
Push and manual hosted run require approval.

## Object-level access denial contract (2026-12-05)

Manual run 47516212219 at 31264b67c31fc4c82c389338a92148974559cba6
passed dependency health ordering, v3.4.2 server readiness,
photo/video/people fixtures and generated thumbnails. It reached
the foreign-object access check but failed on HTTP 400 rather
than the expected 403/404. The server remained running; both
dependencies were healthy, no OOM flags, scoped cleanup passed.
Core API runs 47516211842 and 47516217432 passed.
Log: .vega-local/ci-31264b6-contract-review/full.log.
The startup change passed once, not proof of the previous
failure's root cause or long-term reliability.

Reviewed official tagged v3.4.2 source (server/src/utils/access.ts,
services/album.service.ts, asset-media.service.ts, person.service.ts,
enum.ts, middleware/global-exception.filter.ts). Direct album,
asset-thumbnail and person-thumbnail routes require object
access with album.read, asset.view or person.read respectively.
requireAccess and requirePersonAccess throw BadRequestException
with "Not found or no <permission> access". The exception filter
removes Nest's statusCode/error fields. The prior CI log did not
capture the response body, so its exact reason is not yet verified.

Update only the direct foreign-read assertions to accept HTTP 400
with application/json and the exact single-field permission-specific
message, or the previously allowed 403/404. Reject any other 400,
wrong permission, extra data, malformed/non-JSON body, success,
401 or server error. General missing-scope, authentication,
mutation, foreign search and revocation tests remain unchanged.
The actual client already maps non-401/403 failures to a safe
generic server error; no production change needed. 17 local Python
tests passed, including wrong-message and leaked-data rejection;
one real encoder test remains skipped due to the local FFmpeg
problem. Actual account isolation remains unverified. No local
container or application changes. Push and manual run require
approval.

## Foreign album filter access contract (2026-12-05)

Manual run 47516849422 at be3a14d76b0656e0369a6e0542a431eb4c2990be
passed dependency ordering, server readiness, all original fixture
setup and first-account API checks, second-account setup and
own-data checks, and all seven direct foreign-object read denial
assertions. It then failed with "unexpected foreign filter response".
The old message did not identify which filter or HTTP status.
The server was still running, dependencies healthy and no OOM
flags were reported; scoped cleanup verified. Both Core API
runs 47516849337 and 47516852226 passed.
Log: .vega-local/ci-be3a14d-contract-review/full.log.

Reviewed tagged v3.4.2 server/src/services/search.service.ts:
searchMetadataV3 uses resolveSearchScopeV3, which explicitly
collects albumIds and calls requireAccess with AlbumRead.
The reviewed access.ts and global-exception.filter.ts therefore
support the exact JSON HTTP 400 album.read access denial for
this POST search too. Person filters use the viewer search scope;
do not generalize the album-specific HTTP 400 exception to them.
Reuse exact permission-specific JSON error validation only for
foreign album search, retaining existing 403/404 or empty
terminal-page expectations. Reject leaked items, extra cursors,
arbitrary 400 messages, wrong permission, extra error fields,
401 and 5xx. Report fixed filter name/status on unexpected status
and separate PASS markers for the three denial groups.
18 local Python tests passed, one real encoder check skipped
due to the documented Mac FFmpeg dependency failure.
No app/native changes. The previous failure's actual status and
body were not logged, and this fix's hosted effect and overall
multi-user client/revocation result remain unverified.
No local container or system changes. Push and manual run
require approval.


## Independent account isolation passed (2026-12-05)

Manual run 47538759446 at 868d4c2521c2519917dec20a9d67a8b1a2b44f1b
passed. Core API runs 47538758990 and 47538763124 also passed.
Full log retained at .vega-local/ci-868d4c2-contract-review/full.log.
The isolated server reported exact version 3.4.2. First account:
55 photos, 14 videos, three named synthetic persons and one
album. Second account: one favorite photo and one independent
private album. The two normal accounts have the same four
read scopes and no sharing. Both own-data checks, all seven
direct foreign-read assertions, album and person search denial
or empty terminal-page assertions, actual client account
isolation, second-key revocation and original active/revoked
client markers passed. Missing scope, wrong key, write/admin
rejection and scoped cleanup verification passed. No raw
response bodies or credentials were logged. Individual exact
denial status codes are not established by the PASS markers.
Three subsequent hosted starts with healthy dependencies have
now succeeded; this is not proof of the earlier exit cause.

This concludes the current v3.4.2 independent-account API test
milestone. It does not certify shared albums, partner sharing,
all v2/v3 versions, native Vega transport or device cache
isolation. Next priority is the Vega renderer/private-image
lifecycle and native authenticated transport release gate,
not additional repetitions of the same host contract. Keep
the public login disabled. The renderer support post and the follow-up with measurements
are now published (see update below). Do not silently downgrade image
quality or alter certificate verification to unblock release.
Physical-device validation, native video streaming, final
privacy and distribution/license review remain open.


## Renderer support follow-up and account capability regression (2026-12-05)

Amazon Developer Community topic 30094, post 5, was verified
visible in Safari. The follow-up includes renderer-only results,
seven diagnostic conditions, anonymized measurements and the
request for a secure channel for complete logs and guidance on
physical test hardware access. Both public source and measurement
archive URLs in the post were downloaded and SHA-256 matched to
the reviewed local originals. A separate diagnostic pre-release
also holds identical archives, not an app build:
https://github.com/Manantra/Immich-Vega-TV/releases/tag/support-vega-renderer-2026-12-05
https://community.amazondeveloper.com/t/vega-2-0-rn-0-83-retained-pss-grows-when-remounting-byte-identical-packaged-images-under-different-asset-names/30094/5
No full device log was published. Await platform guidance; do
not infer a confirmed leak or hardware access commitment.

Added a host regression for two independent mocked scoped-file
sessions with different synthetic keys but deliberately reused
native token, request ID and file URI. Closing the first session
invalidates its source, cancels pending and queued JS work,
clears its timers and leases; stale release, metadata, scope
transition and image requests cannot affect the replacement
session. This is JS capability isolation only: the test does not
exercise a shared native module, actual native cleanup, file
path uniqueness, private renderer caches or physical hardware.
All 17 scoped-file tests and all 238 TypeScript host tests passed
on Node 24.22.1. No production code, login gate, trust policy,
image quality or device configuration changed.

## Native scoped account replacement regression (2026-12-05)

Both Core API CI runs for ab61b9d (47546485423 and 47546478844)
completed successfully. Added a C++ host regression to the existing
scoped-image-session suite using the same actual candidate native
owner and private filesystem root with two distinct synthetic keys.
With an old image file retained and another request in flight,
opening the replacement is rejected until close cancels and joins
the old worker and removes its file. The old transport deliberately
returns success after cancellation. Reopening generates a different
token and admits a reused request ID. Old-token start, take, cancel,
close, scope switch and release operations cannot affect the new
session. New path differs from old; file bytes match only the new
synthetic account. Closing removes the new file. The complete scoped
native host suite passed locally on macOS, including existing lease,
budget, crash recovery and cleanup-failure checks. Log:
.vega-local/native-account-replacement-regression.log.
This exercises actual candidate C++ ownership and local filesystem
operations with a synthetic transport, not Vega runtime, HTTPS,
secure credential storage or native renderer cache eviction.
No production code or release gate changed. Push requires approval.

## Offline Vega account fixture preparation (2026-12-05)

Both Core API CI runs for f85803e (47547046307 and 47547039987)
passed. The host account replacement regression now uses a shared
AccountReplacementFixture.h with explicit failure returns (not
assert-dependent), bounded cooperative synthetic transport, a fresh
private random test root, exact-byte and file-mode checks, and
non-recursive cleanup of only the known lock names. The same source
is callable through a dedicated offline TurboModule exposing only
accountReplacementFixture(), with no caller-supplied keys, origin,
paths or actual HTTP calls. A separate local-only React Native screen
reports a fixed PASS/FAIL marker without logging tokens or file paths.
The scoped native host suite passed; the standalone fixture also
passed with -DNDEBUG -O2 and a 15-second process timeout on macOS.

Ran python3 scripts/stage-vega-account-fixture.py: candidate/session
source equality checks and official Kepler codegen succeeded; staged
module .vega-local/CaresManagedAccountFixtureTransportProbe version
0.0.24. Existing probe projects remain unchanged. The generated bridge
exposes the fixture method only, no session API. The aarch64 VVD was
listed as available. Native SDK compilation, consumer app build and
installation/execution remain pending. Use a fresh diagnostic package
identity, not the existing main or netprobe app; no real server or
credentials and no renderer image display. A successful runtime test
will prove only synthetic native ownership/filesystem behavior on
VVD, not private renderer eviction, real HTTPS or physical hardware.
No production code, gate, trust policy or live-login state changed.
Push and new diagnostic installation require approval.

## Offline account fixture on VVD passed; cleanup incident (2026-12-05)

Commit 7c1be5b pushed and both Core API runs (47549825033,
47549822061) passed. Initial native build failed: c-ares generated
CMakeSystem.cmake identified Darwin despite Linux input; OpenSSL
make reported missing .d.tmp. Preserved failed diagnostic build and
user presets. Fresh official aarch64 Release build, with
CMAKE_BUILD_PARALLEL_LEVEL=1 and explicit architecture CMake flags,
completed OpenSSL, c-ares, curl and module link/package. New c-ares
CMakeSystem.cmake identified Linux and cross-compiling TRUE. Exact
root cause of earlier inconsistent state remains unknown.

Fresh SDK consumer com.manantra.immichvegatv.accountfixture used
local module tarball 0.0.24, removed explicit network manager want,
passed TypeScript and ARM64 release build. Official VPT validate:
zero manifest errors and ABI passed, default icon info only.
Unpacked identity and component verified, one expected native
library, no certificate/key fixtures. VPKG SHA-256:
31faf4b99c75801f57dd503b76b5a80b4da23ed20f734b06eface6b044dfe96b.
Verified simulated ARM64 Vega TV emulator-5554, main app installed,
diagnostic identity absent before install. Installed and launched
only the diagnostic; visible PID 445735, scoped log recorded START
and exact PASS distinct keys; old worker joined; stale tokens refused;
private files removed. Same process remained visible. No fixture server
or port forwarding started. Log .vega-local/account-fixture-device.log.
This verifies the offline synthetic C++ ownership/filesystem fixture
on VVD, not real HTTPS, real image decoding, renderer cache eviction,
physical hardware or production login.

CLEANUP INCIDENT: SDK device terminate-app and uninstall-app with
full component com.manantra.immichvegatv.accountfixture.main resolved
instead to package com.manantra.immichvegatv, as shown by command output.
Post-check failed: the main app was absent and the diagnostic remained.
No further device modifications attempted. Possible loss of local main
app preferences/data; cannot establish whether they were removed.
Candidate main restore artifact .vega-local/ImmichVegaTV/build/
aarch64-release/immichvegatv_aarch64.vpkg SHA-256
9e568745700ab302aaa01bbe0e83df2ccaf74c7782523565ab4669a5c1e810c3
passed existing verified_main_restore.verify_restore (ABI, identity,
transport library and CA digest). It is not proof of the exact prior
installed binary or restoration of preferences. Obtain explicit
approval before reinstall. Do not retry the same cleanup command.
Investigate documented exact package removal and avoid shared prefix
for future diagnostics. Production sources, trust and login gate
unchanged. No push of this documentation yet.

### Cleanup incident resolved (2026-12-05)

With explicit user approval, verified the simulated aarch64 Vega TV
emulator-5554 and revalidated the main restore artifact listed above.
Installed the main package and verified its component became VISIBLE.
The installed app set changed only by adding the main component.
Recovery of prior app preferences and data cannot be established.

The device's own help confirmed exact package operations:
`vlcm terminate-app --pkg-id <pkg-id>` and `vpm uninstall <package-id>`.
With both exact package IDs present, executed those operations only for
com.manantra.immichvegatv.accountfixture through the SDK's vda shell
explicitly bound to emulator-5554. Termination preserved the complete
installed package set. Removal reported the exact diagnostic package.
Verified that the post-removal package and component sets differed from
the pre-removal sets solely by the diagnostic and its component. The
main component remained installed and VISIBLE. Do not use the CLI
component-to-package cleanup path for nested package IDs. Future
probes must use verified exact package operations and pre/post package
set comparisons; use a separate namespace where practical. No other
device or production source changed. Login gate remains closed.

## Platform-backed credential storage investigation (2026-12-05)

Both Core API CI runs for 2cb84b1 passed. Amazon documents
AsyncStorage as unencrypted; current production source uses it only
through the allowlisted UI preference store. Login is still disabled.
No API key or server URL persistence is introduced. Added a host
regression for extra account fields and whole-object serialization
hooks, including an untrusted preference record with synthetic secrets.
This verifies preference serialization, not absence of credentials from
all process memory, logs or storage paths. Loading ignores extra fields;
it does not erase a preexisting contaminated record until overwritten.

Official Vega Native 2.0 references document IKeystoreModule,
IKeystore, IKeystoreSymmetricKeyBuilder, and IKeplerSecurityModule:
- https://developer.amazon.com/docs/vega-native/2.0/api-reference
- https://developer.amazon.com/docs/vega-native-api/2.0/interfaces.IKeystoreModule.com_amazon_kepler_keystore
- https://developer.amazon.com/docs/vega-native-api/2.0/interfaces.IKeystore.com_amazon_kepler_keystore
- https://developer.amazon.com/docs/vega-native-api/2.0/interfaces.IKeplerSecurityModule.com_amazon_kepler_security
- https://developer.amazon.com/docs/vega-api/2.0/react-native-async-storage
- https://developer.amazon.com/docs/vega/2.0/vvd-limitations

SDK 2.0.15159 contains KeplerCryptoInterface-1.0.43987.0 and
keystore.idl and security.idl in the generated ARM64 sysroot (follow
symlinks). IDL includes private keystore selection by security
principal, TEE/software security levels and GCM block mode. Public
interface presence is not proof of third-party authorization, a public
component ID, runtime availability or persistent non-exportable keys.
The VVD limitations page warns that retail access rules may differ.
No private keyvault service, privileged access or guessed component
identifier was used. No SDK or device changes were made.

Candidate only, pending confirmation: use the app's own current
security context, a documented private keystore and an app-specific
non-exportable encryption key, if supported. Encrypt the credential
record with authenticated encryption and unique nonces, bind it to
canonical origin/account and record version, and store only ciphertext
in app-private persistent storage. Do not silently downgrade security
level, persist the encryption key next to ciphertext, derive it from a
public device identifier, or fall back to plaintext. Verify key policy,
service discovery/manifest, algorithm availability, restart persistence,
tamper rejection, logout/deletion, cross-app isolation, and physical
hardware before admitting real secrets. Never clear all keystore keys.
If unsupported, retain session-only authentication as a separate
future UX option; this does not relax other live connection gates.

Open question for Amazon: supported component ID and manifest/privilege
requirements for third-party access to private keystore, supported
persistent AEAD key lifecycle and VVD/retail security guarantees.
Request guidance before implementing a native probe. No forum post sent.

## Provisional live server-version admission (2026-12-06)

Both Core API CI runs for 871da73 passed (47580505744,
47580500448). The approved separate public Keystore Q&A was posted:
https://community.amazondeveloper.com/t/vega-os-2-0-supported-persistent-private-keystore-for-third-party-app-credentials/30099
No keystore implementation is assumed pending official guidance.

Refreshed public upstream release and advisory metadata using the
GitHub API. Latest stable release returned v3.4.2 (2026-11-18).
November 10 advisories GHSA-qcp2-7vph-gq64, GHSA-v7v2-63g5-gwf7
and GHSA-7j23-rprg-3g5q all list affected versions <= v3.3.6
and patched version v3.4.0. They concern read-scoped key write
behavior, partner locked-folder metadata exposure, and OAuth account
linking/takeover respectively. See:
https://github.com/immich-app/immich/security/advisories
https://github.com/immich-app/immich/security/advisories/GHSA-qcp2-7vph-gq64
https://github.com/immich-app/immich/security/advisories/GHSA-v7v2-63g5-gwf7
https://github.com/immich-app/immich/security/advisories/GHSA-7j23-rprg-3g5q
These upstream issues are not proof of an exploit in our app. This
review is not a comprehensive vulnerability assessment.

Do not treat old schema compatibility as permission to recommend or
run vulnerable servers. Deferred the proposed real v2.7.5 and v3.2.0
server runs; no containers, images, networks, volumes or hosted jobs
started. The conservative provisional development policy is exact
reported 3.4.2, the already real-server-tested release, not all versions
above a minimum. This is not a final supported-version commitment.
Before release, review the security metadata and support policy again;
future security patches must not be stranded by an outdated allowlist.

Added versionForLiveConnection() in the app client and wired the
future live setup to call it before albums, preserving the existing
connection cleanup on failure. Only the exact numeric major/minor/
patch tuple 3/4/2 passes. Older, unknown/newer, partial and malformed
reported tuples reject with a localized version error. The legacy
version() negotiation remains available for offline fixtures and
protocol tests, and future hosted client contract runs now call the
strict admission method. A reported version is not attestation of the
server binary or security status; the check occurs after the HTTPS
version request (which currently carries the API key), not before
any credential exchange. It is an app setup check, not a native
transport-wide security boundary. Existing trust and authorization
requirements remain. No production live gate opened.

All 240 TypeScript host tests passed; the new regression checks
13 rejected tuples and no follow-on search in the tested sequence,
plus cursor-mode acceptance of 3.4.2. SDK TypeScript check passed
in a fresh temporary source copy using the existing SDK dependencies.
No device build/install or actual-server rerun performed. Logs:
.vega-local/core-reviewed-live-version.log and
.vega-local/reviewed-version-sdk-typecheck.log.

## Authenticated private video: native header API and bounded hosted probe (2026-12-06)

Both Core API CI runs for c614fd1 passed (47590485008 and
47590481452). Experimental VVD smoke run 47590481458 was still
in progress when checked. No new hosted run dispatched here.

Official Vega Native 2.0 references document IW3CMedia5 and
IHtmlMediaElement5, including an opaque custom header builder and
atomic setSrcWithCustomHeaders(url, headers). Verified those
interfaces in the installed SDK 2.0.15159 ARM64 w3cmedia.idl.
The IDL associates the headers with the supplied source URL, and
specifies a new header object for each URL. The installed React
Native W3C media 2.3.5 public VideoPlayer/HTMLMediaElement declarations
expose src/srcObject but no corresponding custom-header method was
found there. Native availability is a promising candidate, not an
existing safe integration with our React Native player. References:
https://developer.amazon.com/docs/vega-native-api/2.0/README.com_amazon_kepler_w3cmedia
https://developer.amazon.com/docs/vega-native-api/2.0/interfaces.IHtmlMediaElement5.com_amazon_kepler_w3cmedia
https://developer.amazon.com/docs/vega/2.0/media-player-select-playback
https://developer.amazon.com/docs/vega/2.0/vega-release-notes
MSE is another documented path but requires app-controlled compatible
media segments/buffering; an arbitrary progressive MP4 is not assumed
to be directly appendable. Release notes also warn against removing
SourceBuffer during an append. No new media library adopted.

Reviewed official tagged Immich v3.4.2 asset-media.controller.ts:
GET /assets/{id}/video/playback requires asset.view and advertises
byte-range support. Prepared dedicated loopback-only hosted contract
probe (not production transport) for 128-byte ranges 0-127 and
128-255, first-range replay and total consistency. Requires HTTP 206,
MP4 MIME, identity encoding, exact Content-Range and Content-Length,
and exact bounded payload size. Refuses whole-file HTTP 200 and
redirects before reading their bodies. Checks no key, wrong key,
missing scope, independent foreign account, and revoked owner key.
Foreign HTTP 400 only accepted with the already reviewed exact
asset.view access error, bounded to 4096 bytes; no secret-bearing
responses logged. Existing hosted workflow isolation/admission remains.
Mock tests cover positive, malformed and denied responses, size bounds,
redirect refusal, replay consistency and authorization test order.
This does not prove actual server response or playback behavior yet.

Next: explicitly approved disposable hosted contract run; then a
separate native synthetic HTTPS media probe using distinct package
namespace, exact package cleanup and controlled fixture endpoints.
Before handing any real API key to the native player, demonstrate
header behavior on initial/range/seek/retry requests, valid TLS and
certificate failures, same/cross-origin redirects (no secret leakage,
fail closed), teardown and late requests, storage/cache and metrics
behavior, account isolation and physical hardware. If those guarantees
cannot be established, leave private streaming disabled and evaluate
an app-owned transport/MSE alternative with bounded memory. No private
video URL or API key passed to a native player, no emulator changes,
no actual server launched, no live-login or private streaming gate
changed. Host tests only; real encoder test remains a CI check.


## Actual video-range contract and next native probe admission (2026-12-06)

Hosted run 47645105905 at 074ae22 passed, including explicit
PASS bounded video ranges and authorization checks, client active
and revoked checks, and scoped cleanup verification. Job
146068120305 logs confirm the test executed rather than skipped.
Both Core API runs (47645055528 and 47645051256) passed. This
establishes the bounded authenticated range contract for the
synthetic MP4 on actual Immich 3.4.2, not TLS or Vega playback.
https://github.com/Manantra/Immich-Vega-TV/actions/runs/47645105905

Refined the React Native API review: the public Vega 2.0 reference
also documents W3CMediaTurboModuleInterface.setSrcWithCustomHeaders.
Installed react-native-w3cmedia 2.3.5 declares it in the turbo module
interface and MediaPlayer.d.ts. The public package index exports
VideoPlayer and W3CMediaTurboModule. This supersedes any implication
that custom headers are absent from the entire RN package.
https://developer.amazon.com/docs/vega-api/2.0/interfaces.W3CMediaTurboModuleInterface.amazon-devices_react-native-w3cmedia
https://developer.amazon.com/docs/vega-native-api/2.0/interfaces.IHtmlMediaElement5.com_amazon_kepler_w3cmedia
A fresh SDK typecheck of the public VideoPlayer method passed; this is compile-time evidence only.

Before native integration, confirm the supported public player ownership
and lifecycle path (no private native handle). Use a separate diagnostic
package outside the production package prefix and exact package-ID cleanup.
Proposed synthetic fixture: short generated H.264 MP4, two HTTPS origins
with valid trusted certificates, per-run synthetic header value, no real
server credentials. Record only origin category, request path category,
range class, credential match/presence boolean, and bounded counters.
Predefine expected rejection of plaintext HTTP, invalid/expired/mismatched
certificates, same-origin and cross-origin redirects, and any request
with an old header after session replacement or teardown. No public
listener/credential relay, no CA changes to production, no bypass flags.
Inspect actual seek/retry behavior, native resource release, cache/metrics
and bounded memory; a successful range fetch alone does not establish
these guarantees. Fail closed if the API cannot enforce the policy.
Physical device and native HTTPS/player tests remain open. No server,
player or emulator changes were made in this step. No live gate change.

## Keystore support response and shared album contract preparation (2026-12-07)

Amazon response in topic 30099, post 3:
https://community.amazondeveloper.com/t/vega-os-2-0-supported-persistent-private-keystore-for-third-party-app-credentials/30099/3
The support representative escalated the application-scoped persistent key
questions internally. She explicitly advises against designing around the
private keystore API until third-party support is confirmed. The response
notes the exposed security level and key management methods, but not a
supported credential principal, privileges, uninstall lifecycle or persistent
non-exportable encryption key. The previously documented crypto plus private
file-storage approach does not resolve key protection. Our no-persistence
fallback was supported. Keep the existing live-login gate and credential
persistence restrictions. This is guidance, not a platform security guarantee.
Separate video header/TLS question published as topic 30113:
https://community.amazondeveloper.com/t/vega-os-2-0-https-certificate-trust-and-redirect-handling-with-videoplayer-setsrcwithcustomheaders/30113
The isolated diagnostic branch passed its x86_64 build; no native playback
or direct TLS trust proof is implied.

Prepared a new shared album grant/revoke scenario within the existing
explicitly admitted disposable Immich 3.4.2 hosted contract. Reviewed tagged
album and user controllers, album DTO and search/access implementation.
References:
https://github.com/immich-app/immich/blob/v3.4.2/server/src/controllers/album.controller.ts
https://github.com/immich-app/immich/blob/v3.4.2/server/src/services/search.service.ts
https://github.com/immich-app/immich/blob/v3.4.2/server/src/repositories/access.repository.ts
After the existing independent-account client contract, the fixture owner
creates a separate three-photo album (two timeline, one archive) and uses
its synthetic account session to grant the second user viewer membership.
Both app keys keep the exact four existing read scopes. Checks list/detail,
forced cursor traversal, thumbnails/previews, own-only general timeline,
nonshared album and unrelated asset refusal, denied role escalation using
the read-scoped key, owner revocation and rechecked denial of all three
images and album reads/filters with the same second key. Owner retains
access after revocation. No actual user account or server is involved.
No sharing feature or new permission added to the app. Existing API client
integration still runs before sharing; these new cases test the server
contract, not the actual app UI or native cached image invalidation.
Partner sharing, public links and actual client shared-album integration
remain separate untested scenarios. Previously authorized sharing does not
establish deletion of media cached before revocation.
Local mocked hosted-contract suite: 21 passed, one real FFmpeg test skipped
(22 total). No new hosted server started. Actual grant/revoke behavior still
requires an approved hosted run. No production or gate change.

### Shared album result and partner-sharing preparation (2026-12-07)

Hosted run 47867806949 at 955112b passed; job 146798790062 explicitly
logged PASS shared album grant, scoped access and revocation, actual Immich
contract completion and scoped cleanup verification. Core API run
47867759438 passed. No native build was performed in the hosted contract.
https://github.com/Manantra/Immich-Vega-TV/actions/runs/47867806949
This verifies actual Immich 3.4.2 album membership grant/revoke for the
synthetic fixtures and existing read-scoped keys, not cache invalidation or
client shared-album UI behavior. The regular actual-client contract ran
before the sharing scenario.

Prepared a separate one-way partner grant after the album grant was revoked.
Reviewed v3.4.2 partner controller, service, table, search service and access
repository. The default inTimeline flag is false. Changing it controls the
search universe, not direct object permission. Test fixture owner grants
sharing, the recipient toggles timeline inclusion on and off, then owner
revokes. Both app keys retain their original four read scopes. Check exact
photo/video timeline sets in all phases, direct thumbnail/preview and
bounded video range access while shared (even with timeline inclusion off),
archive image denial, unshared album list-item access/filter refusal,
reverse-direction denial, read-key partner mutation rejection, and direct
access denial after revocation. Verify owner still has access. No real data.
https://github.com/immich-app/immich/blob/v3.4.2/server/src/controllers/partner.controller.ts
https://github.com/immich-app/immich/blob/v3.4.2/server/src/services/partner.service.ts
https://github.com/immich-app/immich/blob/v3.4.2/server/src/schema/tables/partner.table.ts
https://github.com/immich-app/immich/blob/v3.4.2/server/src/services/search.service.ts
https://github.com/immich-app/immich/blob/v3.4.2/server/src/repositories/access.repository.ts
Hidden is not equivalent to locked: the tagged partner access query includes
Timeline and Hidden for direct object permission. Exact timeline results
must omit hidden/archive fixtures, but this test does not assert direct
hidden denial. Locked-folder behavior, partner favorites/person filters,
partner-specific app client integration, cache invalidation and public
links are not covered. No new permission or feature enabled in the app.
Local mocked suite: 22 passed, one real FFmpeg test skipped (23 total).
No actual partner grant occurred; a new approved hosted run is required.
No production code, local server, device or live gate changes.

### Partner-sharing result and actual-client shared album preparation (2026-12-07)

Hosted run 47869345253, job 146804253532, at acdb1fc passed: exact Immich
3.4.2, independent accounts, shared album grant/revoke, directional partner
sharing, timeline inclusion, direct access and revocation. Scoped cleanup
verification passed. Core API run 47869303100 passed. No native build.
https://github.com/Manantra/Immich-Vega-TV/actions/runs/47869345253
This is server-side evidence, not native media or UI/cache validation.

Prepared a separate actual ImmichClient shared-album integration harness
using the existing test-only, fixed loopback HTTP adapter. It accepts only
three fixture phases, strictly validates input identities, and is admitted
only on the existing explicitly approved disposable hosted contract. The
same recipient read-scoped key is used before grant, while shared, and after
revocation, with a new client/subprocess per phase. It verifies the exact
album list and counts, own timeline/album/image availability, shared album
photo identities, thumbnail and preview results, and rejected access to
unshared albums and images in every phase. The original Python server
contract independently checks access errors. Credentials are passed through
private stdin only; the parent accepts fixed output markers and redacts
child diagnostics. No changes to app code, native transport or permissions.
The 24-test local Python suite passed 23 tests, with the real FFmpeg test
skipped. Node 24.22.1 --check did not process TypeScript annotations; the
actual --experimental-transform-types invocation successfully loaded the
harness and rejected local execution at admission before reading input.
No actual shared-client phase was executed locally. New hosted test approval
required. Fresh clients do not demonstrate same-process stale cursor/image
invalidation, already displayed media cleanup, partner client behavior or
Vega runtime safety. Live login and private playback remain disabled.

### Actual-client shared-album result (2026-12-07)

Hosted run 47871140162, job 146810638143, at 0794471 succeeded and
explicitly logged PASS client shared album before, granted and revoked,
PASS partner direction, timeline inclusion, direct access and revocation,
and PASS scoped cleanup verification. Core API run 47871095881 succeeded.
https://github.com/Manantra/Immich-Vega-TV/actions/runs/47871140162
The new phases used the same recipient read-scoped key and separate
client processes. This is real Immich 3.4.2 host/client evidence; not
same-process revocation, renderer cache, native HTTPS or hardware proof.
The SBAP cutoff does not change any live connection admission condition.
See SBAP_RELEASE_STRATEGY.md for the conditional Fire OS-first strategy.

### Actual-client partner timeline preparation (2026-12-07)

Prepared a hosted-only actual ImmichClient partner test for the existing
one-way partner fixture. Five separately instantiated clients use the same
recipient read-scoped key before grant, granted with timeline off, timeline
on, timeline off again, and after revocation. Verify own album/photo access,
exact timeline identity sets, photo and video cursor traversal and replay
(54 images across 50+4; 13 videos across 12+1 when visible), cross-search
cursor rejection, direct thumbnail/preview access while shared even with
timeline off, direct denial before grant and after revoke, and archive and
unshared album denial. Existing server checks independently cover bounded
video range access. The new client does not play video. No new permissions,
production code or gate changes. Child diagnostics remain fixed and redacted,
with credentials transferred via private stdin. Local tests: 24 of 25
Python tests passed, one real FFmpeg test skipped; TypeScript loaded and
rejected non-hosted invocation at admission. New hosted test approval
required. Fresh client phases do not verify same-process stale cursor
revocation, favorites/person filters, native caches or hardware behavior.

### Same-client permission changes: offline regression (2026-12-07)

Two synthetic transport regressions now keep one ImmichClient alive across
a modeled album revocation and partner timeline scope reduction. Verify that
retained album cursors and media IDs trigger fresh requests, receive rejection
after the modeled grant is revoked, and cannot return prior bytes through
the preview-to-thumbnail fallback (the pinned server uses HTTP 400 for
object-level access denial). Retained photo/video timeline cursors likewise
request fresh results rather than returning cached pages, and fresh first
pages reflect the reduced timeline scope. These are mocked responses, not
evidence of real-server stale-cursor behavior. Previously returned objects
remain with their caller; neither displayed content nor native renderer
memory or file caches are erased by these tests. Actual same-process
revocation, UI invalidation and native retention need separate verification.
No production behavior, scopes or live gate changed.

### Partner client result and same-client hosted session preparation (2026-12-07)

Hosted run 47876097355, job 146828068616, at 9059484 succeeded:
PASS client partner before, granted, visible, hidden and revoked,
including photo/video cursor pagination and replay, direct media access
and unrelated album rejection. Shared-album and other contracts passed;
scoped cleanup verified. Core API runs 47876049331 and 47877033004
(at 9e29a91) succeeded.
https://github.com/Manantra/Immich-Vega-TV/actions/runs/47876097355

Prepared a separate actual-client session test after both previous sharing
scenarios have revoked their grants. A single recipient client and key
survive six synchronized phases: baseline, sharing the existing 54-image
album, album revocation, partner grant with timeline on, timeline off,
and partner revocation. Retain the original opaque album and photo/video
timeline page handles and request them again after permission changes.
The client must reject revoked album searches and direct image requests.
After partner timeline reduction it must receive an empty terminal page
or server/permission rejection on the retained cursor, and own-only fresh
pages. Direct image requests remain allowed while sharing exists but
timeline inclusion is disabled. Other HTTP statuses than 200/400/403
cause failure, so an unrelated 5xx cannot count as successful denial.
Python uses only fixture account sessions for mutations; the child gets
only the existing read-scoped recipient key and synthetic IDs over stdin.
A bounded fixed-marker pipe protocol has a 180-second overall deadline
for exchanges and child completion, capped input and marker sizes, and
kills a surviving child on failure; parent HTTP requests retain their
existing per-request timeouts. The child stderr is discarded; no arbitrary
output or credential values are printed. Local Python tests exercise
protocol markers, timeout, malformed output, sequencing, and child cleanup
with mock calls and harmless non-network child processes. 26 of 27 pass;
one real FFmpeg test skipped. TypeScript loads and refuses local admission.
No actual session phases have yet executed against Immich. A new approved
hosted run is required. No changes to production code, scopes, persistence,
native runtime or live gate. Previously returned image bytes, native cache
erasure and in-flight revocation races remain outside the test's evidence.

### Same-client real-server result and scoped navigation teardown (2026-12-07)

Hosted run 47879747588, job 146840949023, at 2c02803 passed
all six same-client phases and the independent server and client
contracts. The final marker confirms the same client across album
and partner permission changes. Scoped cleanup verification succeeded.
Core API run 47879702025 succeeded.
https://github.com/Manantra/Immich-Vega-TV/actions/runs/47879747588
This verifies fresh requests through retained cursors and media IDs,
not erasure of previously delivered bytes, native renderer caches,
or revocation of requests already in flight.

Shift focus to the remaining native release gates. The scoped file
adapter and navigation screen are still evaluation-only; the current
main-app native entry uses the older response transport, and live
login is gated off. Do not equate host client coverage with a fully
integrated native media path.

Two new host TypeScript regressions combine the actual scoped file
adapter, navigation controller and viewer lifecycle with a modeled
native bridge. A ready viewer with an armed slideshow and simultaneous
active and queued image work is closed through the same logical
navigation close path used by the experimental lifecycle handler.
Verify the displayed image reference is cleared, old requests reject,
queued work cannot start, stale viewer/slideshow callbacks cannot revive
navigation, and repeated closure is harmless. A second scenario forces
native close failure while an image is held and a request is active:
the logical view disappears, the navigation enters failed state,
old capabilities cannot be reused, and the mock intentionally retains
the file because native deletion was not confirmed.

All 244 core TypeScript tests passed. The existing native C++ scoped
session test also passed on the Mac with the explicitly selected
installed Homebrew curl/OpenSSL backend: distinct keys, worker join,
stale-token rejection, private file removal, 12/2 leases, limits,
handoff and failure latching. These are host results, not new Vega
runtime evidence. No actual background event, React renderer eviction,
physical hardware run, production wiring or safety-gate change.
The next native investigation must retain existing trust restrictions
and use an explicitly isolated diagnostic rather than enable real login.

## Main-app cleanup admission hardening (2026-12-08)

The actual ConnectionSlot and existing native-session adapter now
propagate cleanup results, rather than treating native false/throw as
success. A live handle must affirm true, while the offline demo may
still return void. Ownership is invalidated before cleanup; failures
latch for the lifetime of the slot, preventing replacement/admission.
A candidate already constructed when replacement fails is disposed
without acquiring ownership. Retired handles cannot be re-admitted,
and a reentrant new admission during cleanup fails closed. Native
close invalidates the local token/queue before native close and
returns the cached result on repeat. Main app checks the cleanup
result before calling the connection factory, clears session/UI
state on disconnect and displays a localized cleanup failure.
No retry of an uncertain native teardown is represented as success.

Seven additional regression tests cover owner failure/throw, stale
and reentrant admission, exact native confirmation, idempotent
successful/failed close and invalidated requests. 251/251 TypeScript
tests passed. A fresh scratch copy of actual main sources and the
production native entry passed the SDK TypeScript check using the
previously installed SDK dependencies. No new main package built,
installed or launched; no new native-module runtime evidence.
LIVE_CONNECTIONS_ENABLED remains false. This closes only a
JS ownership integration gap, not the native production file
transport, cleanup verification on retail, or renderer gate.

Next main-app work: integrate a reviewed production scoped-file module
and its lifecycle without exposing login. Existing album cover and
photo gallery effects still use client.preview(), and people use
personThumbnail() (base64 legacy image methods). A scoped metadata
client deliberately rejects thumbnail requests; merely replacing
the connection factory would therefore break these paths. Asset
covers and photo cards must use scoped leases with invalidation/
release; person portraits require a separate reviewed bounded native
route or a text-only fallback. Do not silently fall back to the
legacy image transport. Screen transitions within a gallery scope
must also retire old page ownership, not rely on a same-scope no-op.
Retain existing metadata/cursor validation and demo independence.

## Main-app scoped screen ownership integration (2026-12-08)

The actual main-app source now requires a scoped-file session for
any future native connection factory. The legacy native entry no
longer injects the response-body factory. It remains offline even
if the old transport library is present in the staged package.
The explicit LIVE_CONNECTIONS_ENABLED constant remains false.

The new refreshScope operation renews an image generation within a
scope using two real native transitions inside one shared queue slot.
This deliberately does not rely on the current native same-scope
no-op. Invalidate old sources, abort old image requests, drain the
active worker, switch to the empty intermediate scope, switch back,
and only then publish a fresh source. Failure at either transition
closes the owner. Metadata client identity and cursor validation
remain intact; no intermediate image request or source is admitted.

ScreenImageOwner serializes scope selections, supersedes obsolete
pending selections, suppresses stale transition completions and
closes on unexpected source invalidation. The React commit-bound
adapters in useScopedImages.ts select the gallery region for an
album-cover page or photo page, viewer for the preview screen, and
an empty region for screens without managed images. Old page images
are not selected by a new region snapshot. Actions that can initiate
metadata work are disabled during region selection. Page-owned
thumbnail requests are bounded by the existing full-page lease
controller; repeated album cover IDs share one lease. Image errors
are forwarded only to the matching current thumbnail owner. Preview
uses the generation-bound source, not a live client's image method.
The existing demo keeps its independent synthetic image path.
For future live people browsing, use names/initials until a bounded
native portrait route is reviewed. No live legacy thumbnail fallback.

Host checks: 258/258 core TypeScript tests passed (seven added tests
cover same-scope renewal, stale leases, intermediate/final failure,
metadata identity, screen transitions and shutdown). The native
scoped host script passed with actual synthetic PNG pathname absence
and a distinct renewed gallery path, and the fresh scratch copy of
main-app and legacy native-entry sources passed Vega SDK TypeScript
checking. No new main app build, React renderer integration run or
device installation. The existing diagnostic probe package was not
changed. The production scoped module still needs a reviewed native
entry, private-root policy, exact request admission and public CA
HTTPS integration; do not install a diagnostic module as production.
The native factory must open the initial gallery scope. The double
transition has additional filesystem cost; measure on target
hardware before accepting it for release. No claim of cache eviction,
retail behavior or live-gate clearance.

## Production scoped module candidate and offline main-UI build (2026-12-08)

Introduced the independently named ImmichScopedTransport native module
(0.0.1) and explicit createProductionScopedFileSession factory. The
existing diagnostic factories retain their original path admission.
Production accepts only /tmp/immich-image-store-v1/gallery/ and
/viewer/ beneath the fixed native root, with the existing exact file
name, MIME, byte, generation and lease checks. Neither namespace is
accepted in the other factory. The native root must pass directory
owner/mode/no-follow lock checks and recover both stores before
admission. The application-specific /tmp isolation and recovery
behavior still need verification on retail hardware.

ScopedTransportCore adds an explicit read-only route allowlist in
front of Session's independent admission and scoped worker. GET
server/version, albums/list/detail, people list with hidden=false
and exact asset thumbnail/preview paths; POST only search/metadata
with the existing bounded body. No portraits, original assets,
video, mutation, alternate CA path, origin override per request or
legacy image-body envelope. Successful JSON metadata is bounded
to 2 MiB (version 64 KiB), base64 encoded; HTTP errors discard
response bodies. File terminals carry only restricted MIME, length,
path and digest, not image bytes. Native key-string wiping remains
best effort; runtime/libcurl/SDK copies are not proven erased.
Metadata search JSON semantics and authorization still rely on the
existing validated client/server contract; native admission is not a
full JSON-schema or server-version/permission validator.

The fresh SDK module is staged from explicitly enumerated shared
headers, without the diagnostic adapters or offline fixture images.
The staging script derives the same previously tested curl multi
transfer implementation, retains fixed public CA and TLS verification,
no redirects/proxy/netrc/cookies, and selects pinned libcurl 8.23.0,
OpenSSL 3.5.10 and c-ares 1.34.9 with threaded resolver disabled.
The resolver build guard is explicitly restricted to this separate
scoped candidate target. SDK linkage/notice and current dependency
security clearance remain open; no production package distribution.
The shared candidate headers remain in tests/cares-vega for now;
the staging allowlist copies exact source files, not a probe package.

Host verification: 260/260 TypeScript tests, three staging tests,
production scoped C++ test and main SDK typecheck passed. Host C++
test injects synthetic response bytes, verifies exact request origin,
API prefix and fixed public CA path, read-only route rejection, a
70,000-byte metadata body, error-body suppression, cancellation,
account replacement, private-root symlink rejection and pathname
removal. It does not perform TLS or decode the image bytes. The
new host and stage tests are included in core CI. SDK 2.0.15159
official fresh basic-turbo-module generation, offline dependencies,
codegen, JS build and ARM64 Release cross-compile passed.
Native library SHA-256:
7a49df363d08e12559f9c8ca2f20980763fcf8d344b2ef9218d4c06ceb675024.

The separate main-UI consumer uses ImmichScopedApp.tsx, which
lazily imports the exact new module only if a future live connection
is admitted. The legacy native entry remains offline. Existing
LIVE_CONNECTIONS_ENABLED remains false, so no real address/key input
or native network session is invoked during this smoke test.
Fresh SDK consumer com.manantra.immichscopedcandidate, ARM64 Release,
whole-app SDK typecheck and VPT manifest/ABI validation passed.
Local artifact:
.vega-local/ImmichScopedCandidateApp/build/aarch64-release/immichscopedcandidateapp_aarch64.vpkg
Size 3439695 bytes; SHA-256:
fed60fe29399d4fca06d76eb3625cce828a3b61ed188f17cc09fca7910c683e9
The extracted sole native library is byte-identical to the new module.
The only certificate asset is the independently verified pinned
118-certificate public CA (SHA-256 427c064216761a1e72a8b30f0d954d08cb6e4435a82091fb865afd20c8497285).
The only video asset is the previously generated synthetic demo
(SHA-256 9d3a106125e5c093c89b9e91ec04eb1e3a340e77c83caf78894e09bae777004d).
No diagnostic native library, synthetic network keys, fixture CA or
private key asset observed in the package checks. VPT reports zero
manifest errors, successful ABI and default-icon/network-manager
optional-privilege information plus regenerated meta-info warning.
No added Wi-Fi credential, scan or network admin privileges. Final
manifest least-privilege review remains required; existing offline
demo media services are retained.

Installed exact independent candidate on verified simulated ARM64
Vega OS 2.0 emulator-5554; only that package added, main and all
previous packages preserved. First launch briefly VISIBLE then absent
before screen capture. No matching app-scoped snapshot error or
candidate crash-vault artifact was found; cause unknown. One
diagnostic relaunch with package-filtered follow log before launch
remained same instance VISIBLE at cumulative 2, 8 and 18 second
checkpoints. No matched fatal/error strings in the bounded retrieved
startup log (1151 bytes). Visual inspection: welcome login-disabled
note; example-only server setup; second step displays four read
permissions and no real key field, server connection not yet
available; offline demo library cover, two timeline thumbnails and
first larger demo preview displayed. This is a limited offline
main-UI smoke result after a failed first start, not a clean
cold-start pass, full regression suite or native-module runtime
admission. Local-only evidence in
.vega-local/scoped-production-runtime. Candidate remains installed;
main unchanged. No raw screenshots/logs published; no real user
credentials, Immich server, or live gate change.

Next: isolated direct native scoped-module runtime verification and
positive/negative HTTPS against an approved synthetic test endpoint
with the actual public CA, followed by integrated main-UI live-flow
testing only under a separately reviewed test admission. No real
login gate toggle before release evidence. Recheck first-start
stability, target-specific performance and exact retail architecture.

## Exact scoped-module policy runtime and host HTTPS composition (2026-12-08)

Built independent com.manantra.immichscopedpolicy on the existing SDK
2.0.15159 ARM64 Release target, using NativeProductionScopedProbe.tsx,
the exact 0.0.1 scoped module tarball and pinned 118-certificate CA.
Typecheck, VPT zero manifest errors, ABI, expected bundle markers,
sole native library and public CA asset checks passed. Extracted
library byte-identical to the main-UI candidate (7a49df363d08e12559f9c8ca2f20980763fcf8d344b2ef9218d4c06ceb675024).
Package 2814518 bytes, SHA-256
b414cbef82a31ebb5ad3b33cba1663048bb529a0db2ba8eb253f86e72908b40f.
Installed only this independent package; main and previous packages
preserved. Existing optional network-manager privilege/default icon
information remains; no privilege added.

Admitted only simulated emulator-5554. Confirmed no reverse mapping
and no TCP/IPv6 listener on port 18787 via /proc/net/tcp and tcp6
before running. The app uses synthetic keys and HTTPS IPv4 loopback
only. All 26 ordered PASS markers and one ALL PASS 26 terminal,
no FAIL, observed in one package/PID-filtered follow stream from
PID 227191, instance 180, continuously verified visible at checkpoints.
Checks include HTTP/prefix/key rejection; exact route, mutation,
portrait, original, video and gallery limit rejection; stale tokens,
unknown lease/request and replay rejection; actual native scope
transitions, negative loopback connection, token replacement,
production JS client error mapping, source renewal/old-source
rejection and affirmed idempotent close. No successful image or
metadata transfer on device, no decoded-image/issued-path evidence.
Screenshots and scoped logs remain local under
.vega-local/scoped-policy-runtime. The last screenshot clips the
bottom two lines; terminal evidence comes from the full log.
The probe remains installed with sessions closed.

Re-ran the existing 46-case host HTTPS matrix with pinned curl 8.23.0,
c-ares 1.34.9 and local OpenSSL: all passed, 30 redirects and zero
destination requests, no cookies; partial-response cancellation,
worker shutdown and managed-session reuse passed (peer closure
observed about 26 ms on this host, not a device latency bound).

New test-production-scoped-https.sh composes the actual scoped core
with the generated multi worker and disposable loopback TLS servers.
The host-only injected performer checks the fixed production CA
path before substituting a temporary test CA and shorter test timeout;
no change to production CA admission, SDK adapter or main app.
The fixture creates distinct valid 1x1 synthetic PNGs for accounts
A/B and checks exact SHA-256 against actual issued files and envelope.
Metadata GET and search POST succeed; thumbnail-to-viewer transition,
close and explicit release remove prior pathnames. New account
receives distinct path and expected bytes. Redirect downgrade, wrong
trust and trusted certificate with wrong hostname fail. Independent
server ledger verifies six exact requests, correct synthetic keys
and method/body, zero wrong-host HTTP or redirect sink requests, no
cookies or Authorization. Both default host dependency and pinned
curl/c-ares variants passed. Expected resets during rejected TLS
are handled by fixture, unexpected handler errors are recorded.
Added to core CI. Not a real Immich server, not a retail test,
not a public-CA positive runtime test. No real credentials used.

Remaining R06/R08 blocker: an approved controlled synthetic endpoint
with a hostname matching a certificate chained to the exact packaged
public CA, reachable from Vega. Need operator-controlled source and
redirect sinks, bounded synthetic accounts and independent request
ledger, successful metadata and image responses first, then negative
cert/host, redirect, limit, timeout, cancellation, IPv4/v6, reverse
proxy and private LAN controls. Do not send dummy API keys to
unrelated public sites, reuse personal Immich data, change DNS,
issue certificates or expose services without specific approval.
Docker remains stopped. No live gate change.

## R07 setup lifetime and private video admission (2026-12-08)

Main UI now clears both server/key draft when a connection attempt
consumes them, on disconnect, non-active lifecycle and setup exit to
settings. Back from step 2 retains only the server for correction,
clears key, and retires the prior input generation. Advancing to
step 2 retires prior callbacks. Draft generation checks plus input
remount keys reject callbacks from retired fields, and foreground/
busy/gate checks restrict editing and live connect. Unmount invalidates
generation and foreground. The secure key field requests disabled
autocomplete and no text-content type; actual platform keyboard
behavior needs a test on the target device. This is logical input
lifetime control, not a memory-erasure claim. Private video listing
is gated demo-only in both navigation and action; local demo playback
remains independent. No change to native playback support or
public feature promise. 262 core tests and complete scratch SDK
typecheck passed. No rebuilt package, device input test or live login.

## R06 public-CA identity preflight (2026-12-08)

New scripts/check-public-https-identity.py checks a proposed endpoint
offline before runtime authorization. Requires canonical nonreserved
DNS hostname (not IP), exact pinned public CA, certificate-only leaf
and optional intermediate bundle, bounded regular no-follow input
files. OpenSSL 3 verifies SSL-server purpose and hostname, chain
against only the supplied pinned trust bundle (no system CA path/
store) at present and +24h. No certificate issuance, private key
read, DNS resolution or network connection. Four tests passed
including untrusted/incorrect-name/expired synthetic cert rejection,
pin mismatch and unsafe input file rejection. Added to native HTTPS CI.
The CLI has no alternate-trust option; only the internal chain
function is tested with disposable local certs.

After a controlled domain/certificate and fixture are specifically
authorized, the local command is:

```bash
python3 scripts/check-public-https-identity.py \
  --hostname CONTROLLED_DNS_NAME \
  --ca .vega-local/ImmichScopedCandidateApp/assets/immich-public-ca.pem \
  --leaf LOCAL_PUBLIC_LEAF_PEM --chain LOCAL_PUBLIC_INTERMEDIATES_PEM
```

Use the local OpenSSL 3 executable via --openssl if necessary.
No actual endpoint identity admitted yet. Certificate verification is
not proof of control of a domain, deployment of that certificate,
private key possession, routing/reachability, revocation status or
the fixture being safe. Before runtime: explicit endpoint owner
approval, isolated synthetic source/sinks, no personal data, verified
local-only network/routing boundary where practical, bounded lifetime
and independent exact-request ledger. A DNS-01 issuance for an
operator-controlled name with private resolution can avoid a public
HTTP listener, but issuance and DNS changes are not performed or
authorized here. Prefer an existing dedicated controlled test
identity if one is available and appropriate. Never copy production
keys to the app or repository. Keep main login gate closed.

## Amazon support follow-up checkpoint (2026-12-08)

Previously reviewed public support responses, not a new verification:
- Renderer thread 30094/6: additional evidence and logging/physical
  hardware questions forwarded internally; no solution or hardware offer.
- Keystore thread 30099/3: supported third-party use not confirmed;
  recommendation not to build on the private keystore yet. Session-only
  credential architecture remains the working approach.
- Media thread 30113: documented custom headers are URL-associated and
  must be supplied again for a new URL; debugging-only Charles Proxy
  certificate configuration must not ship. Redirect, range/seek,
  certificate trust and credential lifetime details remain escalated.

Sources: https://community.amazondeveloper.com/t/30094/6,
https://community.amazondeveloper.com/t/30099/3,
https://community.amazondeveloper.com/t/30113.
These responses do not authorize any private API, credential persistence,
private video playback, live-gate change or distribution. Do not repeat
already escalated questions without a material new result. No new
support message sent.

## ARMv7 build-only checkpoint (2026-12-08)

Fresh independent SDK project ImmichScopedTransportRetailCandidate,
same generated module identity and 0.0.1 interface. All staged shared
native files byte-identical to the previous ARM64 project; exact
adapter source staged from repository. SDK 2.0.15159 offline npm,
codegen, JS compilation and native ARMv7 Release build succeeded.
OpenSSL 3.5.10, curl 8.23.0, c-ares 1.34.9 pinned archives; existing
no-DSO and multi/resolver settings retained. CMake outer build
parallelism 1, upstream OpenSSL make uses its existing -j4.
Native build elapsed approximately 2:29 per SDK. Library SHA-256:
6807a1b223d87563378f434dcde3011fa702ef907a4112ab790357d8d975a10d.
ELF32 ARM shared object verified with SDK readelf. Local npm pack
SHA-1 3ff3efbbb8bf6c33ffa2e2d1684bd60114f434e7, exact installed native
library compared. Existing ARM64 package and module hashes unchanged.

Fresh independent consumer prepared with
scripts/prepare-scoped-candidate-app.sh --retail-build-only.
Application source matches 3d51f75 (including the latest setup draft
lifetime and private-video gate changes); SDK full typecheck passed.
The native scoped factory remains gated, LIVE_CONNECTIONS_ENABLED
false. Two Metro workers, ARMv7 Release build successful.
Local VPKG:
.vega-local/ImmichScopedRetailCandidateApp/build/armv7-release/immichscopedretailcandidateapp_armv7.vpkg
2759089 bytes; SHA-256
ed75f8f7e19849c1975d25c4e10c3aa17236073780e97afab952635d874ccbb3.
Identity com.manantra.immichscopedretailcandidate.main, OS 2.0 min
and target, generated version 0.1.0/build 1, default icon.
Not a final app identity, version or release signature.

New verify-scoped-candidate.py checks exact known candidate file list,
manifest component, permission categories and IDs, native ELF class/
machine, matching library hash, pinned assets and expected JS/native
markers using official VPT strict ABI validation. Both existing ARM64
and new ARMv7 candidates passed; five unit tests cover wrong identity,
extra permissions/files, wrong ELF and diagnostic markers. This is
a layout/consistency check, not a complete secret scan or proof of
runtime gate behavior, permissions necessity, signature trust, rights
or app-store acceptance. The VPT output still includes default-icon
and optional network-manager privilege information plus regenerated
meta-info warning. No additional privileges requested. Final
least-privilege review remains open.

No package installed, no live request, no retail execution or
hardware compatibility claim. Normal host pressure (1) at build
completion; no unrelated processes stopped. No actual release gate
closed. Do not submit the gated diagnostic/candidate app.

## Minimal-network manifest candidate (2026-12-08)

Core CI runs 48132163440 and 48132146479 at 166f364 completed
successfully. Reviewed the Vega 2.0 W3C media API setup:
https://developer.amazon.com/docs/vega-api/2.0/README.amazon-devices_react-native-w3cmedia
and https://www.developer.amazon.com/docs/vega/2.0/media-player-setup.
The media service, audio, group IPC and accessibility declarations
are documented for the existing local video demo, so retained for
this experiment. App source does not directly use the optional
INetManager API; indirect runtime needs and positive network
behavior are not ruled out by source inspection.

Added --minimal-network as an independent ARM64 build mode in the
candidate preparation script. Removes exactly the template
wants.module INetManager entry, with parsed-manifest equality for
the change. Other declarations remain unchanged. The package
verifier requires the distinct identity and absence of that module
for this mode; six local package-verification tests passed.
No removal of actual Wi-Fi credential/admin privileges was needed:
they were never granted. No new privileges added.

Fresh SDK 2.0.15159 consumer, source at 166f364, exact existing
0.0.1 ARM64 library, offline install, complete SDK typecheck and
Release build passed. Local artifact:
.vega-local/ImmichScopedMinimalNetworkApp/build/aarch64-release/immichscopedminimalnetworkapp_aarch64.vpkg
3441501 bytes; SHA-256
61b139a1236a01b4b12e2780ed1c757094c7a861af3cb52401a6c0b35b8d4538.
Native library SHA-256 unchanged:
7a49df363d08e12559f9c8ca2f20980763fcf8d344b2ef9218d4c06ceb675024.
Strict VPT manifest and ABI checks passed, zero manifest errors.
The four optional network-manager privilege information messages
are absent. Default icon and regenerated meta-info warning remain.
Earlier ARM64 and ARMv7 candidates rehashed unchanged.

Installed sole inventory addition com.manantra.immichscopedminimalnet
on verified simulated emulator-5554; all previous packages preserved.
First launch stayed visible in PID 573638, instance 933 across
three startup checkpoints (nominal cumulative 2, 6, 12 seconds).
Visual checkpoints in the same process: welcome with disabled-login
notice, offline library with album cover, two timeline thumbnails,
first photo preview. Local-only screenshots in
.vega-local/scoped-minimal-net-runtime. Candidate remains installed.
No actual native session, live HTTPS, slideshow, video, keyboard,
settings or retail execution in this run. No claim that all network
or media permissions are unnecessary. Before adopting this reduction
for the release, repeat exact positive public-CA native HTTPS and
supported feature/device tests without INetManager. No live gate
change or final manifest approval.

## Current minimal-network offline UI test admission (2026-12-08)

Core CI runs 48133576009 and 48133559840 at f4769b0 completed
successfully. At the next local inspection the previously visible
minimal-network candidate process was absent. The package-specific
snapshot log query returned no matching fatal/exception/crash lines.
No cause established; do not infer stable long-duration runtime or
attribute the exit to the removed network manager or memory pressure.
Host pressure remained level 2 (45–46% reported free reserve), so
no new launch, Appium server, build or device mutation was performed.

Added a separate explicitly approved local minimal-network mode to
the existing offline UI runner. Only exact com.manantra.immichscopedminimalnet.main
on the sole admitted ARM64 simulated emulator-5554 is accepted.
Requires normal Mac pressure, offline source gate, installed target,
recognized absent process, one allowlisted scenario, and pre-existing
automation-toolkit flag. Refuses running candidate rather than
terminating it. No reset, memory profiling or background scenarios
in this mode. Existing hosted and legacy modes remain independent.
Appium is provisioned in the runner's temporary directory on loopback,
with unused port and own listening-process checks. It is not started
by the read-only preflight. Existing Appium dependencies are still
downloaded by the full runner; do not execute under resource pressure.

Example read-only preflight:

```bash
IMMICH_UI_DEVICE_SERIAL=emulator-5554 \
IMMICH_UI_MINIMAL_NETWORK=1 IMMICH_MINIMAL_UI_APPROVED=1 \
IMMICH_UI_SCENARIO=fullscreen bash scripts/run-vvd-ui.sh --preflight-only
```

Actual preflight returned exit 1 due to Mac pressure level 2.
No full scenario executed. When normal pressure and the existing
automation-toolkit admission are available, the same command without
--preflight-only runs one scenario. The allowed scenarios are full,
extended-demo, fullscreen, server-setup-de, server-setup, slideshow,
video and quality-main. Language and quality scenarios can change
this independent test app's local synthetic preferences; no main
app preference changes or reset. Establish the initial settings
expected by each scenario before interpreting results.
Candidate guard verifies exact visible PID/instance at successful
element checks, before remote input and before/after screenshots,
and at final completion. Rejects malformed or changed process
identity or increased pressure. Local exclusive screenshot directory;
no overwriting. These are checkpoints, not continuous monitoring.
Installed identity is not proof of installed binary bytes; rely on
the previous documented exact package installation and inventory,
reverify provenance before a release. Appium interaction, timings,
server ownership checks and scenario focus sequences are not yet
verified in this new mode on actual Vega.

Shell stub regression tests (including 14 candidate refusal cases)
and existing hosted orchestration tests passed; five new pure
Python identity-guard tests passed. CI includes the guard tests.
No UI pass claimed from mocked tooling. No release gate change.

### Manual follow-up on the same installed minimal-network candidate

After the automation commit, host pressure normalized. Repeated actual
candidate preflight passed. The existing automation-toolkit flag was
absent, so no Appium installation/server or toolkit mutation was
attempted. Used the documented direct remote input instead. Exact
already-installed candidate relaunched (no package change) into PID
592892, instance 972. Same visible identity and normal host pressure
were checked before each input/capture group; no unrelated process
terminated. The prior unexplained process disappearance remains open.

Visually reviewed synthetic UI checkpoint evidence:
- Welcome with locked server login; opened offline demo and timeline,
  first larger preview.
- Fullscreen photo 1/2 with OK/Back controls hint, OK restores normal
  viewer and the same photo.
- Slideshow running at photo 1/2 with 5-second setting, automatic
  advance to photo 2/2 without intervening remote input; paused and
  same photo/state confirmed after an additional six-second wait.
- Remote Back returns to gallery with second photo focused, then
  library with timeline focused.
- Settings reachable; English selected initially, switched to German
  and observed translated settings, switched back to English. Other
  shown preferences unchanged. No reset or persistence-after-restart
  claim.
- Local synthetic 20-second MP4: initial paused frame at 0.000,
  playing at frame timestamp 2.833, paused at frame timestamp 4.125
  and UI 00:04; same paused frame and UI after three additional seconds.
- Seek forward/back changed paused UI position 00:04 -> 00:14 -> 00:04,
  but the rendered video retained frame timestamp 4.125 at the forward
  checkpoint. Do not count decoded-frame seeking as passed. Need
  distinguish platform paused-seek behavior from UI-only position
  updates, verify resume after seek and end/reopen behavior. No code
  change to player based on a single snapshot.
- Remote Back returned to the video list, library and logged-out
  welcome, with visible login-lock notice, same process throughout.

All screenshots local under .vega-local/scoped-minimal-net-ui-followup.
No screenshot published, no real login, successful HTTPS, private
video or renderer-cache evidence. Manual checkpoint smoke only, not
an Appium suite pass, full advanced preferences/paging test, media
release proof or retail certification. Candidate left installed at
welcome. Host pressure level 1, reserve 44% at final capture.

### Paused-seek pixel evidence and test follow-up

Reanalyzed the six saved synthetic-video PNGs from the previous
manual run. Each has geometry 2050 x 1060. The manually reviewed
video-only interior crop (x=450, y=250, width=800, height=430)
was decoded as RGB24 by FFmpeg with single-thread settings.
The new compare_video_frames.py compares actual byte equality,
records source PNG and crop SHA-256 digests, rejects mismatched
geometry, invalid bounds and invalid inputs. Three tests with
generated PNGs passed; no new dependencies beyond existing FFmpeg.

| Captured checkpoint | Crop SHA-256 |
| --- | --- |
| Ready | 893f0a9181b2b60993184f77106cfe4b2ea687f615a559b35379ea81ea3d7a74 |
| Playing | 419dd7d4e1aa8f8320d723596339c139d41e462d2ea269bb23208a7944740710 |
| Paused, paused later, seek ahead, seek back | 9c7e4b7e33cc795b052f29d4b934bebbb6dfa76885fcf4903dc945a6de8175f7 |

The four paused crops are byte-identical; ready/playing are not.
Forward-seek and backward-seek PNGs as a whole differ from paused
PNG, consistent with visible clock/focus changes. Paused and
paused-later full PNGs are identical. This is measured evidence
from existing captures, not a second runtime reproduction.
No frame timestamp extraction or proof of behavior between captures.
The exact bundled fixture hash is
9d3a106125e5c093c89b9e91ec04eb1e3a340e77c83caf78894e09bae777004d;
ffprobe reports H.264, 320x180, 24 fps, 480 frames, 20 seconds.
Full local evidence JSON at
.vega-local/scoped-minimal-net-seek-followup/paused-frame-comparison.json.

The existing video scenario now explicitly labels seek checks as
displayed native-clock evidence, saves the paused and resumed
checkpoints for separate visual inspection, and checks resumed
clock position against the observed forward target. A changed
clock is not decoded-frame acceptance. No player implementation
change, automatic play/pause workaround or support message.
The full minimal-network runner also now checks the existing
automation-toolkit flag before provisioning dependencies, with
stub regression coverage.

At follow-up the exact app PID 592892, instance 972 was still
VISIBLE. Host pressure initially 2, then 1. Both attempts to
capture verified Mac window 24012 failed with "could not create
image from window", including after activating only the existing
emulator application on the unlocked console. No remote keys
injected, no new build or restart. Amazon VDA documentation says
gwsi-tool-screenshooter is unsupported by VVD:
https://www.developer.amazon.com/docs/vega/latest/vda-tools
The public currentTime API documents a seek operation, not
evidence that our paused target frame is presented:
https://developer.amazon.com/docs/vega-api/2.0/classes.HTMLMediaElement.amazon-devices_react-native-w3cmedia

Next manual verification: capture ready frame, play and pause
around 2–4s; seek +10 while paused; capture after settling,
resume immediately and capture both UI position and embedded
timecode around 12–17s; verify EOS, reopen at zero and repeat
reverse direction independently. Keep exact process and synthetic
fixture. Record if clock and embedded timecode disagree. Do not
admit private video or claim a platform defect without reproducible
runtime evidence. Extended demo and quality settings remain
pending on-device because capture is unavailable. Core 262/262,
frame comparison 3/3, process guard 5/5, and shell preflight/
hosted orchestration passed. No live gate change.

### Hosted offline quality extension (2026-12-08)

Verified actual completed GitHub Actions run 48146691346 at c4a2892:
https://github.com/Manantra/Immich-Vega-TV/actions/runs/48146691346
The x86_64 hosted VVD job validated a package with no native
libraries and completed six real Appium scenarios: full (including
photo pagination, timed slideshow, pause/resume/wrap and favorites),
extended-demo (album/photo page changes and restored focus),
fullscreen, server-setup-de, preferences-reset and server-setup.
The log explicitly reports each scenario complete. Core runs
48146705707 and 48146691531 also succeeded. This is current-source
offline UI evidence, not native scoped transport, ARMv7 or retail QA.

Extended the fixed disposable hosted suite with quality-main after
the previous six scenarios, using the existing remote navigation
sequence and restoring server preview. Captures both image-ready
quality labels at photo 1 and verifies same visible app process.
Label/readiness assertions are not visual quality or decoded
resolution proof. The actual seven-scenario run is still pending.
Standalone quality-main now requires IMMICH_QUALITY_APPROVED=1
before provisioning, including in the isolated local candidate
mode. Hosted suite grants this only after its existing disposable
runner/reset admission. Updated stub orchestration, admission
tests and documented command; all passed. Core 262/262 passed.

Corrected R16 review-plan permissions to the same four reviewed
setup/API contract permissions: album.read, asset.read, asset.view,
person.read. No server configuration or API key changes. Actual
review account permission acceptance still requires runtime tests.

Local emulator-5554 was online but the previously visible
minimal-network candidate was absent at the new inspection.
Cause unverified; no fresh start, window capture, remote input
or build attempted because host pressure was 2 (31–35% reserve).
No new local paused-seek/resume evidence. Prior video observation
remains open; no player workaround or live gate change.

### Hosted quality scenario failure and focus correction (2026-12-08)

Actual hosted x86_64 offline run 48169647635 at d75551a:
https://github.com/Manantra/Immich-Vega-TV/actions/runs/48169647635
Build, VPT (no native libraries), startup and all first six Appium
scenarios succeeded. The seventh (quality-main) failed before
selecting thumbnail: the old two Down/Right sequence ended on
repeat-on, and the focus assertion refused to Select. Both core CI
runs 48169655708 and 48169647631 succeeded. The UI suite as a whole
failed; no quality selection or renderer failure established.

The settings layout now includes slideshow options above quality.
Replaced the outdated fixed quality-main route with bounded
observed-focus navigation (vvd_quality_focus.py). It reads the
currently focused control, moves down at most eight times until
one of the two quality IDs is focused, then moves horizontally
if needed and revalidates the exact visible enabled target before
Select. No Select in the navigation helper; fail if the reset
control is reached, the target cannot be reached, or the horizontal
neighbor does not receive focus. The existing diagnostic
quality-probe route is unchanged. Six pure helper tests passed.
Added helper to core CI and hosted workflow path filters.
Actual runtime route still needs verification; simulated focus
sequences are not a device pass. No app or media code changes.

Local Mac pressure 2 (39% reserve at inspection), simulator online,
minimal-network process absent. No relaunch, build, input, global
test flag modification or private video test. No live gate change.

### Scoped real-HTTPS rejection and recovery coverage

Expanded the existing host-only production scoped integration test
from six to 23 expected authenticated HTTP requests. Still uses the
actual ScopedTransportCore and generated curl multi worker with the
test-only disposable TLS CA substitution; production trust settings
and adapter are unchanged.

Thirteen thumbnail requests cycle through HTTP 403 (error body
suppressed), HTML MIME, HTTP 204 with no body, 512 KiB + 1 byte
response against 512 KiB cap, and same-origin HTTPS redirect.
Every result is checked against its exact expected envelope; none
admits a lease or permits replay. After each rejected image request
the independent recursive inspection of the trusted synthetic root
finds only directories and zero-byte owner/scope lock files.
A valid image is then received, hashed against the independent
fixture digest and released; subsequent metadata 403 and HTML
responses are rejected/suppressed and valid version JSON succeeds.
The final close and file inspection pass. Existing account isolation,
cross-origin HTTPS-to-HTTP redirect, wrong CA and wrong hostname
checks retained. The independent fixture ledger requires all 23
exact source requests (method/path/key/body), zero Cookie or
Authorization headers, no HTTP request at the redirect sink or
wrong-host TLS server. Same-origin redirects must not issue an
additional request either.

Both the Homebrew curl 8.23.0/OpenSSL 3.6.2 host build and the
pinned static curl 8.23.0/c-ares 1.34.9 host variant with local
OpenSSL passed. The pinned host link emitted duplicate library
warnings but returned success. The test is already called by core
CI's native-https job. No claim of production binary revalidation,
all gallery reservation slots being independently enumerated,
image decode bounds, actual Immich server, public-CA positive
Vega network operation, native on-device cancellation or retail
behavior. No production source, DNS, Docker or device changes.

Both core runs 48181093832 and 48181083301 at 276925d passed.
Corrected hosted UI run 48181082995 was still in progress at
inspection; do not claim the new quality route passed yet.

### Production scoped static-image dimension admission

Added ImageDimensions.h and a production-only performer wrapper in
ScopedTransportCore, before the shared owner can write or publish
any successful thumbnail/preview response. Existing transport byte
limits, account/scope ownership and API response handling remain.
Malformed/unsupported image containers use the existing response
error; excessive declared dimensions use the existing limit error.
Neither supplies a private image path. No new bridge interface,
dependency, decoder or diagnostic root is introduced.

| Route | Maximum declared edge | Maximum declared pixels |
| --- | ---: | ---: |
| thumbnail (gallery or viewer) | 1024 | 1048576 |
| preview (viewer) | 4096 | 8388608 |

These are conservative development policy choices, not measured
retail memory budgets or Immich-server configuration limits.
At four bytes per pixel the maximum single decoded RGBA surface
would nominally be 4 MiB or 32 MiB respectively. Actual allocation,
stride, color conversion, temporary buffers, GPU resources and
cached/duplicate surfaces are not bounded by that calculation.
Existing compressed-byte, gallery-count and lease limits still apply.

The bounded parser inspects static PNG (up to 8 bits per channel,
checks chunk boundaries and rejects APNG), 8-bit sequential and
progressive JPEG (walks scans, rejects deferred height, unsupported
SOF modes and multiple frames), and static simple/extended WebP
(checks RIFF sizes, image dimensions against extended canvas,
rejects animation and unsupported chunks). Malformed MIME/format
combinations and trailing container bytes are rejected. This is a
deliberately restricted format subset, not a fully conformant
codec validator. In particular no full PNG CRC or compressed
stream validation, complete metadata/ICC/EXIF validation,
decoder resource/cpu bound, pixel-content verification or decoder
security guarantee. Some otherwise valid files are intentionally
unsupported, including 16-bit PNG and animated images. Verify
real Immich thumbnail/preview variants and user-facing failures
before accepting this policy for release. No change to old
diagnostic shared owners. Existing staging and adapter revalidation
now include the exact new header.

Host checks: six synthetic real static image fixtures (two PNG,
baseline/progressive JPEG, lossy/lossless WebP), encoded locally
using Python/cjpeg/cwebp and checked with host decoders for JPEG/WebP.
All 1403 proper truncations and 4209 deterministic single-byte
mutations of these fixture bytes, plus explicit limits, animation,
duplicate-frame/container, MIME and size cases passed with
AddressSanitizer and UndefinedBehaviorSanitizer, configured to
fail on sanitizer errors. Header-only dimension mutation fixtures
are not claimed decodable. This finite corpus is not exhaustive
fuzzing. Three staging tests and production host route/session
test passed with actual synthetic PNG bytes replacing prior fake
PNG strings. Added sanitizer suite to native HTTPS CI.

Expanded actual scoped TLS fixture to 26 exact HTTP requests,
17 rejected/suppressed responses. Valid 1025x1 PNG rejected on
thumbnail route but admitted, byte-hash verified and released on
preview route. Preview header 4096x2049 rejected on pixel budget
despite acceptable edge lengths and small compressed body; that
fixture intentionally has synthetic inconsistent compressed data.
MIME-matching invalid PNG also rejected. Independent root inspection
finds no residual image files at rejection checkpoints. Both
Homebrew and pinned static curl/c-ares host variants passed;
duplicate host link library warning remains. No public trust bypass,
real credentials, production Immich server or new VVD test.

Actual hosted UI run 48181082995 at 276925d also completed with
all seven scenarios successful, including thumbnail/preview labels
and readiness in the same process, preview restored. This is
offline x86_64 UI evidence without native libraries, not evidence
of the new image header policy or native rendering quality.
Existing ARM64/ARMv7 packages predate this native change and
must not be represented as containing it. SDK builds and exact
on-device/native successful positive HTTPS transfer remain open.
The live login gate remains closed.

### Real partial HTTPS image cancellation and active close (2026-12-08)

Extended the scoped TLS host integration from 26 to 31 exact
authenticated HTTP requests. Separate local TLS handler flushes
32 bytes of a promised 65536-byte image response, never sends
the remainder, then observes terminal peer conditions. The
Python orchestrator acknowledges the exact path and byte count
on the runner's private stdin; the C++ runner independently
requires pending before cancellation/close. No sleep-only
assumption that a request reached the server.

Gallery thumbnail: cancel, exact cancelled envelope, replay
and release refused, no residual image files, successful new
image and scope transition deletes that lease.
Viewer preview: retain an issued valid image, start partial
preview, close while pending, verify old image path absent,
old request rejected and no residual image files. Replacement
synthetic B session obtains its own independently hash-verified
image; stale token cannot close/cancel it. Release and close
remove its file.

Independent peer observes terminal socket conditions before
the configured 4s transport timeout (assert <3.5s, not an
on-device performance requirement). Both local Homebrew and
pinned static curl/c-ares host variants passed, measured partial
thumbnail peer end 0.026s and preview end rounded to 0.000s
in each run. These are local peer observations, not end-to-end
JS latency, proof of clean TLS close_notify, retail metrics or
a guarantee of zero retained RAM. All 31 method/path/key/body
ledger entries matched, no Cookie or Authorization, redirect
sink or wrong-host HTTP request. Existing 17 rejection and
image dimension cases retained. Production source unchanged
in this extension.

Both f26b736 core CI runs 48183662596 and 48183653030 completed
successfully (core and native-https). No successful live login,
public CA Vega transfer or physical-device cancellation claim.

### ARM64 bounded-image native module 0.0.2 build checkpoint

Fresh independent ImmichScopedTransportBoundedCandidate generated
with SDK 2.0.15159, same module/IDL identity and interface, root
package version changed to 0.0.2. Exact staged production policy
headers checked against repository source at 0da72f2 (native
source unchanged since f26b736):
ScopedTransportCore.h SHA-256
4417a0a9edee6a10d01bfd33ea148b9b3b6bfed35e73acd48068f2e72c959a42;
ImageDimensions.h SHA-256
7d4815dd1da482afd4e2062d95870732326c48afe984a70b3902e5032252026c.

Fresh npm install --offline failed ENOTCACHED for the SDK API.
Reused the exact prior dependency lock with only the root version
updated; npm ci --offline also failed ENOTCACHED (yocto-queue).
No online install or version substitution. Compared all 678
installed lock records against prior resolution, all equal,
45 internal symlinks, no external symlinks. Separate clone
copy of previous node_modules compared by content SHA-256,
link targets and entry types (18175 entries, equal). This
is reuse of prior local dependencies, not a clean reproducible
installation or independent supply-chain verification.

SDK codegen, adapter staging, JS build, aarch64 Release with
CMAKE_BUILD_PARALLEL_LEVEL=1 and pinned curl 8.23.0,
c-ares 1.34.9, OpenSSL 3.5.10 succeeded. Native build reported
2:26, vtbuild and rnpackage exit 0. ELF64 AArch64 DYN,
build and dist libraries byte-identical.
Native SHA-256:
2fd60758f713c47f2003702246837960397e3ff1b829c658b5a202744cd518d8.
Local npm pack --ignore-scripts output:
.vega-local/scoped-bounded-module-package/amazon-devices-immichscopedtransport-0.0.2.tgz
10440219 bytes, SHA-256
9ab4b140e12fc118bbb02669822b46343802c2a57bc0b84895387638d5d2b517.
Exact 11 regular file layout, expected package identity/version,
packed library compared byte-for-byte. Includes SDK debug artifact;
not an app package, final redistributable or release signature.
Native inventory local:
.vega-local/license-review/scoped-bounded-candidate-native-inventory.json.
Nine explicit native libraries, same names as earlier; three
static SDK archives remain a redistribution-rights blocker.
Old ARM64 and ARMv7 libraries rehashed unchanged.

No consumer app built with 0.0.2, no installation or runtime
test. New ARMv7 build and independent clean dependency install
remain open, as do exact positive public-CA Vega image transfer,
real Immich formats and renderer limits, physical hardware and
rights. Normal host pressure 1, reserve 46% after packing.
