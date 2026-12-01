# SecureNotes: DevSecOps Security Project

SecureNotes is a small Flask REST API for creating and retrieving private notes. It uses JWT-based authentication, password hashing, SQLAlchemy, and PostgreSQL. This repository serves as a practical DevSecOps project: an application used to explore how source-control practices, CI/CD automation, dependency scanning, container hardening, infrastructure policy, and threat modeling work together.

The project grew through a series of labs. Rather than presenting every lab control as a production deployment feature, this README distinguishes **implemented application controls**, **pipeline controls under development**, **controls exercised in labs**, and **future improvements**.


## Coursework and supporting documentation

The following lab write-ups, course handouts, and project artifacts document how the security controls were introduced and evaluated. These links are relative to the repository root, so they work when this README is stored as `README.md` at the root of the repository. **Lab exercises are learning evidence, not necessarily controls deployed in SecureNotes.**

| Lab | Focus | Documentation |
| --- | --- | --- |
| **Lab 3** | Baseline CI/CD pipeline | [Summary](documents/lab3_baseline_ci_cd.md) · [Coursework](documents/labs/devsecops%20lab3%20-%20Baseline%20CI_CD%20Pipeline.pdf) |
| **Lab 4** | Static application security testing (SAST) | [Summary](documents/lab4_sast.md) · [Coursework](documents/labs/devsecops%20lab4%20-Static%20Analysis%20(SAST).pdf) |
| **Lab 5** | Software composition analysis (SCA) and SBOM | [Summary](documents/lab5_sca_sbom.md) · [Coursework](documents/labs/devsecops%20lab5%20-%20%20Software%20Composition%20Analysis%20and%20SBOM.pdf) |
| **Lab 6** | Container security | [Summary](documents/lab6_container_security.md) · [Coursework](documents/labs/devsecops%20lab6%20-%20Container%20Security.pdf) |
| **Lab 7** | Infrastructure as Code and Policy as Code | [Summary](documents/lab7_ica.md) · [Coursework](documents/labs/devsecops%20lab7%20-%20Infrastructure%20as%20Code%20and%20Policy%20as%20Code.pdf) |
| **Lab 8** | Kubernetes and cloud-native security | [Summary](documents/lab8_kubernetes.md) · [Coursework](documents/labs/devsecops%20lab8%20-%20Kubernetes%20and%20Cloud%20Native%20Security%20(1).pdf) |
| **Lab 10** | Supply-chain provenance and build integrity | [Summary](documents/lab10_supply_chain_provenance.md) · [Coursework](documents/labs/devsecops%20lab10%20-%20Supply%20Chain%20Provenance%20and%20Build%20Integrity.pdf) · [SolarWinds](documents/lab10_solarwinds_response.txt) · [Notes](documents/lab10_supply_chain_provenance_notes.md) |
| **Lab 11** | Runtime security and incident response | [Summary](documents/lab11_runtime_sec_incident_response.md) · [Coursework](documents/labs/devsecops%20lab11%20-%20Runtime%20Security%20and%20Incident%20Response%20(1).pdf) |
| **Lab 12** | Compliance self-assessment (OWASP SAMM) | [Evaluation PDF](documents/labs/devsecops%20lab12%20-%20Compliance%20Self-Assessment%20(OWASP%20SAMM)%20%20.pdf) · [Evaluation Markdown](documents/owasp_samm.md) |

### Threat modeling and other project artifacts

- [STRIDE threat-model analysis](documents/midterm/devsecops%20-%20STRIDE%20Threat%20Modelling.pdf) and [pipeline architecture diagram](documents/midterm/midterm_diagram.png) support the architecture and threat-model sections above.
- [Midterm checkpoint](documents/midterm/response.txt) captures the intermediate project submission.
- [GitHub commit SHA explanation](documents/github_commit_sha.md) provides background on immutable references and integrity controls.

## Application overview

| Component | Technology / approach |
| --- | --- |
| API | Python, Flask |
| Application server | Gunicorn |
| Authentication | JWT via Flask-JWT-Extended |
| Password storage | Password hashing |
| Persistence | PostgreSQL with SQLAlchemy and Psycopg |
| Packaging | Multi-stage Docker image |
| CI/CD | GitHub Actions |
| Security analysis | Semgrep (SAST), Trivy (SCA and image scanning) |
| Cloud workflow authentication | AWS IAM role assumed using GitHub Actions OIDC (lab/deployment configuration) |

The primary API workflows are registration, login, and authenticated creation/retrieval of notes (`/register`, `/login`, and `/notes`). The database is PostgreSQL; any vulnerabilities reported in SQLite packages come from the operating-system image and do not imply that SecureNotes uses SQLite as its application database.

## Architecture and trust boundaries

The following diagram shows the *intended security-aware pipeline*. Some steps are implemented in the repository; others represent lab demonstrations or planned extensions rather than a verified end-to-end production deployment.

```mermaid
flowchart TD
    A[Developer / source changes] --> B[GitHub repository]
    B --> C[GitHub Actions: CI]
    C --> D[Unit tests: pytest]
    C --> E[SAST: Semgrep]
    C --> F[SCA / SBOM: Trivy]
    D --> G[Docker image build]
    E --> G
    F --> G
    G --> H[Trivy container-image scan]
    H --> I[Full JSON findings report / artifact]
    H --> J{Release security policy}
    J -->|Allowed| K[Image registry / deployment workflow]
    J -->|Blocked| L[Investigate and remediate]
    K --> M[Runtime: Flask + Gunicorn, non-root]
    M --> N[(PostgreSQL)]
    C -. OIDC temporary credentials .-> O[AWS IAM role]
    O -. Authorized deployment operations .-> K
    P[Checkov / OPA: Terraform policy lab] -. Planned IaC gate .-> C
    Q[Kyverno / restricted pods: Kubernetes lab] -. Planned runtime policy .-> M
    R[ZAP: DAST lab / future app scan] -. Test deployed API .-> M
    S[Image signing + verification: future] -. Verify provenance .-> K
```

**Important trust boundaries:** GitHub repository → CI runner; CI runner → AWS role; image build → registry/deployment; public API client → authenticated endpoints; application → PostgreSQL. Each boundary has distinct authentication, authorization, and tampering risks.

## Security controls

### Source control and CI

- **GitHub Actions:** automates the build, test, and security-check process.
- **pytest:** validates application behavior and catches regressions before deployment. Tests should include unsuccessful or unauthorized requests, not just successful flows.
- **Semgrep (SAST):** searches source code and workflow configuration for insecure patterns. Earlier scans flagged mutable GitHub Action tags and a `curl | bash` pattern; these demonstrate supply-chain and pipeline risks.
- **Trivy (SCA, SBOM, image scanning):** inventories dependencies and detects known vulnerabilities in Python packages and the Linux base image.
- **Branch protections and pinned actions:** useful integrity controls where configured; not assumed to be enforced merely because they were discussed in the labs.

### Application and container

- **JWT authentication:** protects note endpoints against unauthenticated requests; signing secrets must remain protected.
- **Password hashing:** avoids storing user passwords in plaintext.
- **Server-side note ownership validation:** important for preventing Broken Object Level Authorization (BOLA). Authentication alone is insufficient; confirm that every note read, update, or delete operation (where supported) is restricted to its owner. Complete test coverage remains a verification task.
- **Multi-stage Dockerfile:** installs Python dependencies in a build stage and copies them into a smaller runtime stage.
- **Non-root user:** the runtime uses UID/GID 1001 to reduce the privileges of the application process.
- **Separate production and development requirements:** `requirements.txt` is for runtime packages; `requirements-dev.txt` includes `-r requirements.txt` plus tools such as `pytest`. CI can install the development file while Docker installs the production file.
- **Gunicorn:** serves the Flask application rather than relying on Flask's development server.

### Credentials, infrastructure, and dynamic testing

- **GitHub Actions OIDC + AWS IAM:** enables short-lived AWS credentials instead of storing long-lived AWS access keys in the repository. Trust policy and least-privilege IAM permissions still require care.
- **Secrets management:** do not hard-code database passwords, JWT signing secrets, or cloud credentials in source code or Docker layers. Runtime environment variables are a configuration mechanism, not a substitute for properly secured secret storage.
- **Checkov / Open Policy Agent:** demonstrated IaC scanning and custom Terraform policy checks in a lab. The Project-tag policy is a governance check, not proof that the resource is otherwise secure.
- **Kubernetes Pod Security Standards and Kyverno:** demonstrated restricted pod settings, privilege limitations, and resource-limit policies in labs. These are not claimed as active production controls unless SecureNotes is actually deployed with them.
- **OWASP ZAP (DAST):** practiced scanning the deliberately vulnerable Juice Shop application. A dedicated, authenticated ZAP scan of SecureNotes is future work, not a completed assessment.
- **Image signing:** signing and verifying container artifacts would further protect build provenance; planned rather than confirmed as implemented.

## STRIDE threat model

STRIDE identifies **Spoofing**, **Tampering**, **Repudiation**, **Information disclosure**, **Denial of service**, and **Elevation of privilege** risks. The severity ratings below are qualitative planning estimates, not results of a full penetration test.

| ID | STRIDE category | Threat | Mitigation / architectural response | Severity | Status / remaining concern |
| --- | --- | --- | --- | --- | --- |
| T1 | Spoofing | Attacker forges or steals a user identity to access notes. | JWT validation, token expiration, strong signing-secret handling, password hashing. | High | Stolen valid tokens remain a concern. |
| T2 | Spoofing | Unauthorized workflow impersonates the CI deployment identity. | GitHub OIDC, constrained AWS IAM trust conditions, least privilege. | High | IAM trust and permissions must be reviewed. |
| T3 | Tampering | Malicious or insecure code enters the main branch or build. | Git history, pull-request review, pytest, Semgrep, branch protections where enforced. | High | Scanners and review can miss malicious logic. |
| T4 | Tampering | A dependency, action, or image is swapped or compromised. | SCA and image scans, pinned action references, immutable image digests; signing planned. | High | Signing and verification not yet confirmed. |
| T5 | Repudiation | A code change, scan, or deployment cannot be accounted for. | Git commits, Actions logs, retained JSON scan artifacts. | Medium | Logs/artifacts may expire; app-level audit trails incomplete. |
| T6 | Information disclosure | A logged-in user reads another user's note (BOLA). | Scope note queries to authenticated user and test cross-user denial. | High | Verify all relevant endpoint paths. |
| T7 | Information disclosure | Database credentials, JWT secrets, or AWS access keys leak. | Keep secrets out of Git and image layers; protected configuration; OIDC for AWS. | High | Secret rotation/centralized runtime secret management may be deferred. |
| T8 | Denial of service | Flooded login/API requests exhaust workers or database resources. | Gunicorn, safe limits/timeouts, Kubernetes resource limits in lab; rate limiting proposed. | Medium–High | Comprehensive rate limiting and load testing pending. |
| T9 | Elevation of privilege | Exploited Flask process gains excessive container permissions. | Non-root UID 1001, minimal runtime, restricted Kubernetes security context in lab. | High | Non-root does not remove kernel or library vulnerabilities. |
| T10 | Elevation of privilege | Compromised CI job accesses unnecessary cloud resources. | Scope OIDC trust and IAM role permissions; separate deployment permissions from test permissions. | High | Misconfigured role policies remain a risk. |

## Trivy vulnerability triage: November 30, 2026

The most instructive security exercise was scanning the actual SecureNotes runtime image and deciding how to respond to the results.

| Image / scan configuration | HIGH | CRITICAL | Interpretation |
| --- | ---: | ---: | --- |
| Debian 13 (Trixie), full scan | 53 | 0 | Findings originate in Debian OS packages; no HIGH/CRITICAL Python package findings reported. |
| Debian 12 (Bookworm), test image | 38 | 2 | Lower total count but introduced two CRITICAL findings. |
| Debian 13, `--ignore-unfixed` | 0 | 0 | **Only the filtered scan was clear.** The original 53 vulnerabilities were not fixed. |

Several CVEs were repeated against related OS packages (especially `util-linux` components), so **53 findings are not necessarily 53 distinct underlying CVEs**. In the November 30 reports, Trivy listed no fixed version for the HIGH findings. `--ignore-unfixed` excludes findings for which Trivy has no identified fix; it does **not** establish that those issues cannot be exploited.

Changes already explored include comparing Debian base images and moving `pytest` and related development packages out of the production image. The latter improved runtime dependency hygiene but did not remove the Debian findings.

### Proposed reporting and enforcement policy

1. Preserve a **full, unfiltered JSON scan report** for review and audit evidence.
2. Separately enforce a **blocking scan for fixable HIGH and CRITICAL vulnerabilities**, if course requirements and the project's approved risk policy permit this choice.
3. Review remaining findings for actual application exposure, reachable vulnerable functionality, available mitigations, and newly released fixes.
4. Avoid interpreting a passing filtered scan as a vulnerability-free image.

These two scans have different purposes: **visibility** and **release enforcement**. The policy must be documented, and the complete report must remain available even when a release is allowed.

Example local commands (PowerShell):

```powershell
# Build the runtime image
 docker build --pull --no-cache -t securenotes:test .

# Full HIGH/CRITICAL findings report (including unfixed findings)
trivy image --scanners vuln --severity HIGH,CRITICAL --format json --output trivy-report.json securenotes:test

# Separate view of findings that have available fixes
trivy image --scanners vuln --severity HIGH,CRITICAL --ignore-unfixed securenotes:test

# Install application + test requirements in a local virtual environment
python -m pip install -r requirements-dev.txt
python -m pytest
```

The CI workflow can save `trivy-report.json` using `actions/upload-artifact@v4`. To run Trivy inside Docker and retain the output on the Actions runner, mount `$GITHUB_WORKSPACE` into the scan container and write to that mounted path. Make sure the scanned image was built or pulled on the same runner, or configure authenticated registry access appropriately.

## Risk acceptance and deferred improvements

This project has a deliberately limited scope. Outstanding risks and planned work include:

- **Unfixed base-image CVEs:** monitor vendor updates, verify whether affected features are reachable, and record compensating controls. Running as non-root reduces some impact but does not patch vulnerable libraries.
- **Application authorization coverage:** confirm server-side ownership validation on all note operations and test with multiple accounts.
- **Rate limiting and availability controls:** consider login throttling, reverse-proxy limits, database timeouts, and measured resource limits.
- **DAST against SecureNotes itself:** perform an authenticated test against a disposable environment, then validate findings manually.
- **Supply-chain provenance:** add image signing and verification, deployment-by-digest, and stronger pinned-action review.
- **Operational security:** add practical application audit logging, monitoring/alerting, secret rotation, and recovery testing.
- **Infrastructure security:** integrate IaC checks and Kubernetes admission policies only where those technologies are actually part of the final deployment.

Risk acceptance here means *the risk is known, recorded, and scheduled for reassessment*, not that it has disappeared or is automatically low severity.
 

## Lessons learned

- A secure pipeline and a secure application are related but separate problems.
- A trusted, official base image can still contain known vulnerabilities.
- Comparing vulnerability totals without considering severity can be misleading.
- Removing development-only dependencies reduces attack surface but does not repair OS vulnerabilities.
- Authentication and authorization must both be evaluated; valid JWTs do not inherently prove note ownership.
- Security controls provide value when their results inform engineering and release decisions, not simply when a check turns green.
- The labs provided the starting structure; troubleshooting SecureNotes prompted concrete decisions about least privilege, dependency hygiene, vulnerability triage, evidence retention, and residual risk.

---

**Project note:** This README records an educational security architecture and the observed scan results as of **November 30, 2026**. Check the repository's current workflow files, deployment configuration, and latest scans for the precise status of individual controls. Security findings and available vendor fixes change over time.

My buddy, ChatGPT6, helped prepare this README.md for me based on the repo and coursework in the repo.