# Development and release workflow

- main: reviewed public project overview and approved changes.
- develop: integration after review and appropriate checks.
- feature/*: focused development and draft pull requests into develop.
- diagnostic/* and support/*: limited public-safe reproducible diagnostics;
  never attach raw device logs, proprietary SDK files or private fixtures.

Run relevant existing CI checks and review the exact diff before pushing.
Keep local-only evidence outside the public worktree. Use a separate public
sync worktree for curated updates and do not push private evidence branches,
all branches, or tags indiscriminately. Never commit credentials, real server
addresses, personal media, generated SDK projects, APK/VPKG binaries or keys.
A successful CI run is not release certification.

Create release branches or version tags only for an explicitly reviewed
candidate after compatibility, security, licensing and release gates are
resolved. No automatic deployment or publication is configured here.
