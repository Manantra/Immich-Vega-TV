# Isolated Immich v3.4.2 test deployment — prepared, not started

2026-12-04. The user authorized preparation and read-only
resource inspection on the Mac; existing containers must not
be changed. No deployment, image pull, resource reallocation,
network creation, volume creation, or production login was
authorized or performed.

## Resource preflight

Docker Engine 29.9.2, Compose 5.6.1, Linux ARM64 VM,
14 CPUs, total VM memory 8,318,976,000 bytes (7.748 GiB).
The four existing running containers reported 4.668,
915.8, 190.5 and 15.46 MiB memory usage in a read-only
docker stats snapshot (sum about 1.10 GiB).
This leaves about 6.65 GiB before VM/daemon overhead,
caches and variable existing workloads; it is not measured
available VM memory. Mac RAM 24 GiB, system-wide free
percentage reported by memory_pressure -Q 29%, free disk
115 GiB. Vega simulator remained running. No existing
container names, configuration or data inspected.
Official Immich requirements:
https://docs.immich.app/install/requirements/
At least 6 GB RAM, 8 GB recommended, 4 GB with ML disabled;
PostgreSQL requires at least 2 GB if resource limits are set.
Do not start a full ML deployment on the shared engine
without confirming adequate headroom and explicit approval.
A first API-only test with ML disabled is a possible separate
staged approach, not the prepared full configuration; it
cannot establish actual face recognition/person generation.
A dedicated Linux test host is preferable if headroom is
insufficient. Do not stop or change existing workloads.

## Official assets and local preparation

Fresh local directory, ignored by Git:
.vega-local/immich-vega-contract-v342/

The unmodified upstream release assets are in upstream/:
https://github.com/immich-app/immich/releases/download/v3.4.2/docker-compose.yml
https://github.com/immich-app/immich/releases/download/v3.4.2/example.env
Both SHA-256 values matched the official release API asset
digests (retained from the preceding API contract review):
docker-compose.yml:
1455e3f474687cb96ecb2eab23a0a7268ac5515b094022c66f3902ceb7f0a564
example.env:
dda820cecbcf5fd5d6afecc54107bbd3c973088c631d380dfc83e9f0f2c6b210

The prepared compose.yaml is derived from these exact
official assets, with only explicit test isolation changes:
- Unique project name immich-vega-contract-v342, removed
  upstream fixed container names so Compose scopes names.
- Published port changed to 127.0.0.1:18283:2283.
  No Redis, database or ML host ports.
- All restart policies changed from always to no.
- Added fixture-library and fixture-postgres named volumes
  instead of mounting any existing host library/database.
  Upstream model-cache volume remains project scoped.
  Named volumes keep database data within the Linux Docker VM.
  Only upstream read-only /etc/localtime bind mount remains.
- Private .env uses IMMICH_VERSION=v3.4.2, the two dedicated
  named volumes, database name immich_vega_contract and a
  generated 64-character hexadecimal database secret.
  Directory mode 0700, .env and compose.yaml mode 0600.
  Do not commit .env or print expanded Compose configuration.

The normal isolated Compose bridge is not a network sandbox;
outbound access remains possible. The loopback HTTP port is
for local setup/administration ONLY, not Vega app login.
The TV requires a separately approved diagnostic TLS endpoint
with certificate/hostname verification. Never turn off TLS
verification or add test CA certificates to production trust.

## Validation

Read-only docker compose config --format json using an explicit
project directory, project name, file, env file and stripped
shell environment succeeded. Checked exact services, versions,
single loopback binding, separate project volume names,
nonexternal default network, no fixed container names,
privileged/host-network configuration, devices, build steps,
or extra mounts/host ports; restart=no. Validated matching
generated database secret without displaying it. The temporary
expanded JSON containing secrets was removed. Redacted
validation.json records the result. No Compose up/pull/create
was invoked. Zero test project containers, networks or volumes
before and after; four existing containers remained running.
Port 18283 showed no listener or matching published port at
preflight; recheck immediately before a future startup.

Public registry manifest-index queries (not image downloads)
via docker buildx imagetools inspect --raw confirmed Linux
ARM64 descriptors for all four configured images.
image-platform-check.json preserves the reviewed digests.
Server ARM64: sha256:4405e8796d290edbd5317692ae630f12ca2e0c090d19ce7819f43e9d0665b9a8
ML ARM64: sha256:0cd97dedf573d2fd4a94fb0ff35b3c42edd04b32da3532e0fa3033e176e3bc55
Postgres ARM64: sha256:6244e923bfde05b58bc4fc26b21025415c166c6239b6b9886fb0e806dcc99001
Valkey ARM64: sha256:5a6ac3cceea0d4cebe48911dfa5f393f49feea86a2c55c5ac6b0ba733a1713b6
Tags for Immich server and ML are pinned to the release version,
not immutable digest references yet. Recheck manifests before
pulling; approve a digest pin if needed. Redis/Postgres retain
the upstream index digest pins. No runtime health or image
contents verified.

Reviewed public Immich repository security advisories from
https://api.github.com/repos/immich-app/immich/security-advisories?per_page=100
The recent November advisories examined list older affected
versions and v3.4.0 fixes. This is not a comprehensive vulnerability
assessment of all application or container dependencies. Refresh
the upstream release and advisories before launch; don't expose
this test deployment publicly.

Next gate: explicit startup authorization and sufficient resource
headroom, or a separately approved ML-disabled first phase.
Verify fresh ports/project collisions, then scope every command
to this project with its exact config and env file. Use synthetic
media and a dedicated non-admin account only. The existing app
and production live-login gate are unchanged. No server, test
account, API key, HTTPS endpoint or media data exists yet.
See LIVE_CONNECTION_GATE.md for the integration test plan.
