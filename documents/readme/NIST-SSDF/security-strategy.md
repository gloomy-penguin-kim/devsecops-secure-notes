# SecureNotes Security Strategy and Release Criteria

**Status:** Proposed project policy, prepared December 4, 2026.  
**Owner:** SecureNotes repository maintainer (solo-project role; not a separate security team).  
**Reference:** NIST SP 800-218 v1.1 PO.1.1, PO.2.1, PO.3.1–PO.3.3, PO.4.1–PO.4.2, PO.5.1, PW.7.1, PW.8.1.

## Objective and scope

Protect authenticated users and their private notes against account compromise, unauthorized cross-user access, credential leakage, availability abuse, and tampered software releases. The project includes a Flask application, Python dependencies, container build, Terraform policy examples, and GitHub Actions workflows. Local Kubernetes/Falco exercises are lab evidence and are not assumed to protect a deployed production instance.

## Ownership and security decisions

The repository maintainer owns application security requirements, code changes, threat-model review, vulnerability triage, release approval, and documentation for this solo project. GitHub Actions provides automated evidence but does not replace human review or risk acceptance. Reassess the STRIDE model when adding an endpoint, changing authentication, changing data storage, or modifying CI permissions.

## Development and test separation

- Feature-branch pushes: run Python/pytest and Semgrep for early feedback.
- Pull requests targeting `main`: run all security jobs; aggregate `security-gate` must pass before merging.
- Post-merge `main`: the separate release workflow may build, scan, sign, attest, verify, and publish a container image to GHCR/ECR.
- PR validation uses read-only repository permissions and must not receive AWS production credentials.
- Smoke tests and baseline DAST use isolated test credentials and SQLite rather than Neon production data.
- Publishing to ECR is **not** itself proof that ECS deployed or is serving the new image; an ECS rollout and rollback plan would be separate work.

## Current checks and their blocking criteria

| Check | Blocking policy implemented in workflow | Important limitation |
|---|---|---|
| pytest | Any failing test fails job. | Does not cover untested or production-only paths. |
| Semgrep | `--error` fails on configured scan findings. | Static rules do not catch every vulnerability. |
| Trivy repository SCA | Critical dependency findings fail scan. | High findings in this step are not necessarily blocking. |
| Terraform + Checkov + OPA | Invalid configuration, failed checks, or policy violations fail job. | Mock-plan validation is not proof of a successful AWS deployment. |
| Hadolint + Docker smoke test | Lint/build/health failures stop container check. | Health endpoint does not exercise auth or database persistence. |
| Trivy container | Fixable HIGH/CRITICAL findings fail scan (`--ignore-unfixed --exit-code 1`). | Unfixed or lower-severity findings may remain and require triage. |
| ZAP baseline | Job fails according to the configured ZAP exit policy. | `-I` ignores warning-level alert exit status; baseline scan is not a full authenticated penetration test. |
| `security-gate` | Requires all six preceding job results to equal `success` on PRs. | Branch ruleset must explicitly require this check. |

## Risk acceptance and exceptions

Never describe a clean filtered scan as proof of no vulnerabilities. For every exception, record: issue/CVE, affected component, severity, exposure, compensating controls, justification, accountable owner, approval date, and reassessment date. A proposed exception does **not** override a CI gate automatically; relaxing a gate requires a reviewed policy/workflow change.

## Recurring security measures (proposed)

- **Every PR:** Evaluate security-gate; review unexpected changes to Actions, permissions and dependencies.
- **Weekly:** Review Dependabot PRs and newly disclosed vulnerabilities affecting released images.
- **Monthly:** Review open HIGH/CRITICAL findings, accepted risks, secret/credential exposure, and completed remediation work.
- **After significant architectural changes:** Revisit the STRIDE model, security requirements and threat mitigations.

## Minimal metrics (proposed)

Record at least: number of unresolved HIGH/CRITICAL vulnerabilities (separate fixable/unfixed); time from discovery to closure; percent of PRs with a successful aggregate security gate; release artifact provenance verification outcome; and counts of documented accepted risks. No numerical baseline is claimed until real results are collected.

## Boundaries and residual risk

In-memory rate-limit storage is not adequate evidence of enforcement across multiple workers or replicas. Neon backup restoration, production alert routing, verified runtime secret rotation, actual ECS service deployment and rollback, and a full authenticated DAST run in CI remain outside demonstrated coverage until evidence is added.
