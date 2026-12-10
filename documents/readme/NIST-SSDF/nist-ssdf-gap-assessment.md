# SecureNotes NIST SSDF v1.1 Gap Assessment

**Assessment date:** December 4, 2026  
**Framework:** NIST SP 800-218, Secure Software Development Framework version 1.1 (final).  
**Evidence source:** `gloomy-penguin-kim/devsecops-secure-notes`, default branch as reviewed December 4, 2026; user-reported local OpenSSL scan result.  
**Status key:** **Demonstrated** = observable repository implementation/evidence; **Partial** = implemented but missing documentation, ongoing verification or production proof; **Lab only** = exercise not verified as production control. This is a qualitative task-level assessment, **not** a NIST compliance score or certification.

| NIST practice | Status | Evidence | Material gap or next evidence |
|---|---|---|---|
| PO.1 Security requirements | Partial | Validation controls exist in Flask; STRIDE document | Formal requirements-to-tests mapping (see `security-requirements.md`) |
| PO.2 Roles and responsibilities | Partial | Solo maintainer / course labs | Record responsibility for PR review, vulnerability response, release and rollback |
| PO.3 Supporting toolchains | Demonstrated | `security.yml`, `container.yml`, scan reports | Record tool updates and evidence retention consistently |
| PO.4 Security check criteria | Partial | `security-gate`; scanning exit-code policy | Written thresholds and exception procedure (see `security-strategy.md`) |
| PO.5 Secure development environments | Partial | Separate SQLite testing, read-only PR permissions, OIDC release | Verify GitHub MFA/permissions, build environment controls, secret segregation |
| PS.1 Protect source and artifacts | Demonstrated | GitHub ruleset, Git history, SHA-pinned Actions | Periodic access review; prove exact current required check |
| PS.2 Release integrity verification | Demonstrated in workflow | Cosign sign-by-digest, provenance and `verify` job | Consumer verification instructions and an example successful release |
| PS.3 Release archival/provenance | Partial | SBOM, artifact uploads, attestations | Release-specific SBOM and defined retention, release evidence index |
| PW.1 Secure design / threat model | Demonstrated | STRIDE documents and `README.md` threat list | Update threat model as endpoints and architecture evolve; add decision log |
| PW.2 Design review | Partial | CI security tools and threat-model work | Dated independent/reviewed architecture decision against requirements |
| PW.4 Secure components | Partial | Dependabot, Trivy and pinned OS package versions | Python requirements are unpinned, lock/constraints and controlled update process absent |
| PW.5 Secure coding | Demonstrated | Input validation, owner-scoped queries, JWT revocation | Security coding standard and missing negative boundary tests |
| PW.6 Secure build configuration | Demonstrated | Multistage Dockerfile, non-root user, Hadolint, pinned OS packages | Improve reproducible dependency management; base image review |
| PW.7 Source review/analysis | Demonstrated | Semgrep plus custom policy and merge checks | Document triage/accepted false positives and manual review policy |
| PW.8 Executable security tests | Demonstrated/Partial | pytest, CI smoke test, ZAP baseline, ZAP reports | Authenticated DAST automation; database integration and negative tests |
| PW.9 Secure default configuration | Partial | JWT secret required, 30-minute JWTs, size limits, headers | Shared rate limit store for multi-worker deploy, TLS termination and settings baseline |
| RV.1 Vulnerability identification | Partial | Dependabot weekly, Trivy/Semgrep per PR | Post-release periodic scans and vulnerability intake/disclosure policy |
| RV.2 Vulnerability response | Demonstrated/Partial | OpenSSL triage, patching, re-scan; reports | Written response targets, ownership and exception review (`vulnerability-response.md`) |
| RV.3 Root-cause analysis | Partial | Lab postmortem and OpenSSL investigation | Track root causes and recurring patterns; use findings to revise process |

## Priority actions

1. **Document and verify requirements:** adopt `security-requirements.md`; implement missing negative tests; link each new test.
2. **Specify security gates:** adopt `security-strategy.md`; distinguish blocking gates and nonblocking reports; confirm `security-gate` in branch ruleset.
3. **Record vulnerability decisions:** adopt `vulnerability-response.md`; add a vulnerability issue template; document the OpenSSL fix as an example.
4. **Make dependency builds more repeatable:** constrain/lock Python production dependencies; update via reviewed Dependabot PRs. Avoid claiming builds are reproducible until validated.
5. **Close deployment and operations gaps separately:** production-like staging, authenticating ZAP in CI, shared rate limits for multiple workers, Neon backup/restore test, release/archive retention, rollback plan.

## Evidence links

- [Security validation workflow](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/blob/main/.github/workflows/security.yml)
- [Container release workflow](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/blob/main/.github/workflows/container.yml)
- [Application routes](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/blob/main/app.py)
- [Application regression tests](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/tree/main/tests)
- [STRIDE and labs](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/tree/main/documents)
- [Dependabot configuration](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/blob/main/.github/dependabot.yml)
- [NIST SP 800-218 official publication](https://csrc.nist.gov/pubs/sp/800/218/final)

**Important limitations:** This is based on visible repository files and project reports. It does not independently confirm production infrastructure, actual GitHub organization permissions, secret rotation, continuously running monitoring, or successful backup restoration. NIST SSDF is outcome-oriented; one tool or document does not automatically fulfill an entire practice.
