# SecureNotes Security Strategy and Release Criteria

**Status:** Proposed project policy, prepared December 4, 2026.  
**Owner:** SecureNotes repository maintainer (solo-project role; not a separate security team).  
**Reference:** NIST SP 800-218 v1.1 PO.1.1, PO.2.1, PO.3.1–PO.3.3, PO.4.1–PO.4.2, PO.5.1, PW.7.1, PW.8.1.

## Objective and scope

Protect authenticated users and their private notes against account compromise, unauthorized cross-user access, credential leakage, availability abuse, and tampered software releases. The project includes a Flask application, Python dependencies, container build, Terraform policy examples, and GitHub Actions workflows. Local Kubernetes/Falco exercises are lab evidence and are not assumed to protect a deployed production instance.

## Ownership and security decisions

The repository maintainer owns application security requirements, code changes, threat-model review, vulnerability triage, release approval, and documentation for this solo project. GitHub Actions provides automated evidence but does not replace human review or risk acceptance. Reassess the STRIDE model when adding an endpoint, changing authentication, changing data storage, or modifying CI permissions.

## Development and test separation

| Execution event                            | Security activity                                                                 |
| ------------------------------------------ | --------------------------------------------------------------------------------- |
| Ordinary feature branch push               | Pytest and Semgrep                                                                |
| Pull request targeting `main`              | Complete security validation and aggregate gate                                   |
| Manual security workflow execution         | Complete security validation                                                      |
| Scheduled security workflow execution      | Weekly security reassessment                                                      |
| Push to `main`                             | Container assessment, signing, verification, publication and Lightsail deployment |
| Successful production deployment           | Production integration testing                                                    |
| Eligible deployment or integration failure | Automated rollback                                                                |
| Successful rollback                        | Recovery integration testing                                                      |
| Scheduled authenticated Terraform workflow | AWS identity establishment and infrastructure policy assessment                   |
| Scheduled Neon trigger                     | Eligible revoked JWT record cleanup                                               |

## Current checks and their blocking criteria

| Security control           | Blocking condition                                          |
| -------------------------- | ----------------------------------------------------------- |
| Pytest                     | Test failure                                                |
| Semgrep                    | Findings under `--error`                                    |
| Trivy SCA                  | CRITICAL dependency vulnerabilities                         |
| Terraform                  | Invalid configuration or unsuccessful planning              |
| Checkov                    | Noncompliance without configured exceptions                 |
| OPA                        | Policy violations                                           |
| Hadolint                   | Dockerfile linting failure                                  |
| Container smoke test       | Startup or health verification failure                      |
| Trivy container assessment | Fixable HIGH or CRITICAL vulnerabilities                    |
| OWASP ZAP                  | HIGH-risk alerts or required scan/report validation failure |
| Aggregate security gate    | Any required assessment job not successful                  |
| Cosign                     | Signature verification failure                              |
| Provenance                 | Attestation verification failure                            |
| Registry publication       | Publication or image identity validation failure            |
| Lightsail deployment       | Deployment activation or health verification failure        |
| Production integration     | Regression test failure                                     |
| Recovery verification      | Restored application fails required checks                  |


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

In-memory rate-limit storage is not adequate evidence of enforcement across multiple workers or replicas. Neon backup restoration, production alert routing, verified runtime secret rotation, actual AWS Lightsail Container service deployment and rollback, and a full authenticated DAST run in CI remain outside demonstrated coverage until evidence is added.
