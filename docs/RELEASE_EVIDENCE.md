# R17 — offline release evidence register

The JSON template is intentionally empty and blocked. Copy it into an
ignored local release evidence directory under .vega-local/ and fill it
only with independently reviewed evidence for the actual candidate.
Do not place private review credentials or personal data in the record.

The checker verifies structural completeness and hashes, not the truth
of evidence, valid VPKG format, source provenance, platform compatibility,
rights, signatures or reviewer authority. A file with the .vpkg extension
is not necessarily a package. Independent VPT validation, signature/
ingestion checks and actual target hardware tests remain mandatory.
No network access, signing, upload, publish or automated gate changes.

```bash
python3 scripts/check-release-evidence.py docs/release-evidence-template.json
# Expected exit 1; all 18 pre-submission work packages open.
```

Fields:
- source_commit: exact 40-character reviewed Git commit.
- target_architectures: explicit nonempty selected architecture list,
  supported by actual device and console evidence, not the simulator alone.
- artifacts: mapping from each selected architecture to a relative local
  .vpkg path and lowercase SHA-256 digest.
- gates: R01 through R17 and R19 (pre-submission operational preparation).
  R18 is deliberately excluded: separate actual submission approval.
- An open gate contains only status=open. Accepted gate records require
  status=accepted, exact computed scope hash, reviewer, timezone-aware
  review timestamp, and one or more local evidence path/digest references.

The scope binds the source commit and architecture-to-binary digests.
First fill artifact fields, leave gates open and run to obtain the scope.
A changed commit or artifact invalidates every accepted gate record.
Changed evidence files invalidate their references. Record final store
metadata, privacy, source delivery, target devices and approval scope
in the relevant evidence files; if any material changes, reopen the
affected gates and obtain fresh review. File digests and human-entered
reviewer fields are not signatures or authentication. Never use a
fabricated reviewer, a diagnostic build, or placeholder evidence to
close a gate. For an omitted feature (e.g. private video), provide proof
of the actual exclusion, accurate listing and permission review, not
a blanket bypass. Explicitly document any accepted limitations.

Exit 0 means structurally complete for manual review, 1 means incomplete,
2 means invalid. The checker is not a security sandbox for hostile
concurrent filesystem modification; use a trusted private workspace.
No release candidate currently admitted. Keep R18 outside this tool.
