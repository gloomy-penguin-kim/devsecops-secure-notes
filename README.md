# SecureNotes 
## Coursework and supporting documentation
| Lab | Focus | Documentation |
| --- | --- | --- |
| **Lab 3** | Baseline CI/CD pipeline | [Summary](documents/lab3_baseline_ci_cd.md) · [Coursework](documents/labs/devsecops%20lab3%20-%20Baseline%20CI_CD%20Pipeline.pdf) |
| **Lab 4** | Static application security testing (SAST) | [Summary](documents/lab4_sast.md) · [Coursework](documents/labs/devsecops%20lab4%20-Static%20Analysis%20(SAST).pdf) |
| **Lab 5** | Software composition analysis (SCA) and SBOM | [Summary](documents/lab5_sca_sbom.md) · [Coursework](documents/labs/devsecops%20lab5%20-%20%20Software%20Composition%20Analysis%20and%20SBOM.pdf) |
| **Lab 6** | Container security | [Summary](documents/lab6_container_security.md) · [Coursework](documents/labs/devsecops%20lab6%20-%20Container%20Security.pdf) |
| **Lab 7** | Infrastructure as Code and Policy as Code | [Summary](documents/lab7_ica.md) · [Coursework](documents/labs/devsecops%20lab7%20-%20Infrastructure%20as%20Code%20and%20Policy%20as%20Code.pdf) |
| **Lab 8** | Kubernetes and cloud-native security | [Summary](documents/lab8_kubernetes.md) · [Coursework](documents/labs/devsecops%20lab8%20-%20Kubernetes%20and%20Cloud%20Native%20Security%20(1).pdf) |
| **Lab 9** |Dynamic Testing (DAST) and API Security| [Summary](documents/lab09-dast.md) · [Coursework](documents/labs/devsecops%20lab9%20-%20Dynamic%20Testing%20(DAST)%20and%20API%20Security.pdf) |
| **Lab 10** | Supply-chain provenance and build integrity | [Summary](documents/lab10_supply_chain_provenance.md) · [Coursework](documents/labs/devsecops%20lab10%20-%20Supply%20Chain%20Provenance%20and%20Build%20Integrity.pdf) · [SolarWinds](documents/lab10_solarwinds_response.txt) · [Notes](documents/lab10_supply_chain_provenance_notes.md) |
| **Lab 11** | Runtime security and incident response | [Summary](documents/lab11_runtime_sec_incident_response.md) · [Coursework](documents/labs/devsecops%20lab11%20-%20Runtime%20Security%20and%20Incident%20Response%20(1).pdf) |
| **Lab 12** | Compliance self-assessment (OWASP SAMM) | [Evaluation PDF](documents/labs/devsecops%20lab12%20-%20Compliance%20Self-Assessment%20(OWASP%20SAMM)%20%20.pdf) · [Evaluation Markdown](documents/owasp_samm.md) |

### Threat modeling and other project artifacts

- [STRIDE threat-model analysis](documents/midterm/devsecops%20-%20STRIDE%20Threat%20Modelling.pdf) and [pipeline architecture diagram](documents/midterm/midterm_diagram.png) support the architecture and threat-model sections above.
- [Midterm checkpoint](documents/midterm/response.txt) captures the intermediate project submission.
- [GitHub commit SHA explanation](documents/github_commit_sha.md) provides background on immutable references and integrity controls.

## Project Overview

SecureNotes is a REST API and an experimental DevSecOps engineering platform developed as part of graduate coursework at Washington University in St. Louis.

The project integrates application security, automated security assessment, infrastructure policy enforcement, software supply-chain verification, cloud deployment, and operational recovery.

| Technology | Implementation |
|---|---|
| Application | Python, Flask, Gunicorn |
| Authentication | JWT, token revocation, password hashing |
| Persistence | SQLAlchemy, Neon PostgreSQL |
| Testing | Pytest, Requests, OWASP ZAP |
| Containerization | Docker |
| Static analysis | Semgrep |
| Composition analysis | Trivy, CycloneDX |
| Infrastructure security | Terraform, Checkov, OPA |
| Supply-chain security | Cosign, GitHub artifact attestations |
| CI/CD | GitHub Actions, Dependabot |
| Cloud infrastructure | AWS IAM, STS, ECR, Lightsail |
| Orchestration laboratory | Kubernetes, kind, Kyverno, kube-bench |
| Runtime security laboratory | Falco, eBPF |
| Security framework | NIST SSDF v1.1, STRIDE |

## Architecture

The application is deployed through an automated delivery pipeline that separates security validation, artifact construction, cryptographic verification, production deployment, and recovery.

```mermaid
flowchart TD
    A[Developer] --> B[GitHub Pull Request]
    B --> C[Security Validation]

    C --> D{Aggregate Security Gate}
    D -->|Failure| E[Remediation]
    D -->|Success| F[Eligible for Merge]

    F --> G[Main Branch]
    G --> H[Build and Assess Container]
    H --> I[Publish to GHCR]
    I --> J[Sign and Attest]
    J --> K[Verify Artifact]
    K --> L[Publish to AWS ECR]
    L --> M[Deploy to Lightsail]
    M --> N[Production Integration Tests]

    N --> O{Verification Result}
    O -->|Success| P[Release Complete]
    O -->|Eligible Failure| Q[Restore Previous Image]
    Q --> R[Recovery Verification]

    M --> S[(Neon PostgreSQL)]
```

Production infrastructure authentication uses GitHub Actions OpenID Connect (OIDC) and temporary AWS credentials rather than permanent AWS access keys.

## Application Security

SecureNotes implements a deliberately small API with explicit authentication, authorization, input validation, and security response requirements.

### API endpoints

| Method | Endpoint | JWT required |
|---|---|---|
| GET | `/health` | No |
| POST | `/register` | No |
| POST | `/login` | No |
| GET | `/notes` | Yes |
| POST | `/notes` | Yes |
| PUT | `/notes/{note_id}` | Yes |
| DELETE | `/notes/{note_id}` | Yes |
| DELETE | `/logout` | Yes |

The API is described by an [OpenAPI 3.0.3 specification](dast/openapi.yaml).

### Implemented application controls

- Password hashing.
- Time-limited JWT authentication.
- Persistent token revocation.
- Server-side resource ownership validation.
- Registration and note content validation.
- Registration and login rate limiting.
- Request size restrictions.
- Sanitized application error responses.
- Security-conscious authentication event logging.
- Defensive HTTP response headers.

Authorization is enforced through owner-scoped database operations rather than relying on client-side restrictions or authentication alone.

## Automated Security Validation

Pull requests targeting the main branch undergo multiple complementary security assessments.

| Security control | Tool | Blocking criteria |
|---|---|---|
| Application regression testing | Pytest | Test failure |
| Static analysis | Semgrep | Configured scan findings |
| Dependency assessment | Trivy | CRITICAL vulnerabilities |
| Infrastructure assessment | Terraform, Checkov | Invalid configuration or noncompliance |
| Policy as code | OPA | Policy violations |
| Container linting | Hadolint | Linting failure |
| Container smoke testing | Docker | Startup or health failure |
| Container vulnerability assessment | Trivy | Fixable HIGH or CRITICAL vulnerabilities |
| Dynamic analysis | OWASP ZAP | HIGH-risk findings or assessment failure |
| Aggregate security gate | GitHub Actions | Required job not successful |

The automated DAST job imports the OpenAPI specification and performs passive security assessment against a disposable application instance.

Production data and production authentication secrets are not required by these pre-merge assessments.

See the [Security Validation Workflow](documents/workflows/01-security.md) for execution architecture, enforcement criteria, and assessment evidence.

## Software Supply-Chain Security

The container delivery pipeline establishes a sequence of artifact integrity controls before production publication and deployment.

```mermaid
flowchart LR
    A[Source Commit] --> B[Container Build]
    B --> C[Vulnerability Assessment]
    C --> D[GHCR Digest]
    D --> E[Cosign Signature]
    E --> F[Build Provenance]
    F --> G[Verification]
    G --> H[AWS ECR]
    H --> I[Lightsail]
```

The implementation includes:

- Multi-stage container construction.
- Non-root container execution.
- SHA-pinned GitHub Actions.
- Unique image build identifiers.
- Container vulnerability enforcement.
- Digest-based signature and provenance verification.
- Protection against conflicting registry publication.
- Federated AWS authentication.

End-to-end verification of the exact artifact serving production requests remains an identified improvement.

## Production Verification and Recovery

Deployment activation alone does not establish application correctness.

The production integration suite evaluates the deployed API through six test functions covering:

- Application availability.
- HTTP security headers.
- Missing JWT rejection.
- Invalid JWT rejection.
- JWT revocation following logout.
- Note lifecycle and cross-user authorization.

Dedicated integration accounts represent independent application identities. Temporary test records are managed through Pytest fixtures with cleanup verification.

An eligible deployment or integration failure can initiate automated restoration of the previous application image.

A separate recovery verification job tests the restored application. Successful recovery does not conceal the failure of the original release.

### Demonstrated recovery experiment

A controlled verification failure was introduced after a successful deployment. The pipeline restored the previous image, verified application health, and successfully executed recovery integration tests.

This demonstrated application-level recovery without requiring manual intervention or an intentionally defective application release.

Database restoration is not part of the current rollback mechanism.

See the [Container Delivery Workflow](documents/workflows/02-container.md) for implementation and supporting evidence.

## Recurring Security Assessments

SecureNotes includes scheduled maintenance and security assessment activities.

| Activity | Frequency |
|---|---|
| Dependency update assessment | Weekly |
| Full security validation | Weekly |
| Authenticated Terraform policy assessment | Weekly |
| Expired JWT revocation record cleanup | Weekly |

Authenticated Terraform planning uses a separate federated AWS role. The workflow assesses infrastructure configuration without automatically applying infrastructure changes.

## Kubernetes and Runtime Security

Additional laboratory exercises extend the project beyond conventional CI/CD security assessment.

These exercises explore:

- Kubernetes Restricted Pod Security Standards.
- Non-root execution and privilege restrictions.
- Kyverno admission policies using CEL.
- CIS Kubernetes Benchmark assessment.
- Kubernetes audit logging and TLS configuration.
- Falco system call monitoring using eBPF.
- Custom runtime detection policies.
- Security incident investigation and postmortem analysis.

### Recorded Kubernetes assessment results

| Assessment result | Before hardening | After hardening |
|---|---:|---:|
| Passed checks | 63 | 75 |
| Failed checks | 12 | 1 |
| Warnings | 56 | 55 |

The laboratory hardening exercises achieved a 91.7% reduction in failed automated CIS checks.

### Recorded runtime detection results

| Controlled behavior | Detection result |
|---|---|
| Interactive container shell | Detected |
| Sensitive file access | Detected |
| Package manager execution | Detected |

These capabilities were demonstrated within local Kubernetes laboratory environments. They are not continuously enforced within the current Lightsail production deployment.

See the [Runtime Security Assessment](documents/readme/runtime-security.md).

## Documentation

### Workflow documentation

| Document | Responsibility |
|---|---|
| [Recurring Security Assessments](documents/workflows/00-scheduling.md) | Scheduled security and maintenance activities |
| [Security Validation](documents/workflows/01-security.md) | Automated application and infrastructure security gates |
| [Container Delivery](documents/workflows/02-container.md) | Build, scan, sign, verify, deploy and recover |
| [Dependabot](documents/workflows/03-dependabot.md) | Dependency update management |
| [Authenticated Terraform Planning](documents/workflows/04-terraform.md) | Federated infrastructure policy assessment |

### Technical documentation

| Document | Responsibility |
|---|---|
| [Custom Semgrep Rules](documents/readme/semgrep-custom-rules.md) | Project-specific static analysis |
| [OWASP ZAP and API Security](documents/readme/owasp-zap.md) | DAST, OpenAPI, authentication and BOLA |
| [JWT Revocation](documents/readme/jwt-revocation.md) | Authentication token lifecycle |
| [Login Rate Limiting](documents/readme/login-rate-limiting.md) | Authentication abuse prevention |
| [Neon Cleanup Trigger](documents/readme/neon-cleanup-trigger.md) | Scheduled token maintenance |
| [AWS Terraform](documents/readme/aws-terraform.md) | Infrastructure planning and OIDC |
| [Lightsail over Fargate](documents/readme/lightsail-over-fargate.md) | Hosting architecture decision |
| [Security Considerations](documents/readme/security-considerations.md) | Trust boundaries and security decisions |
| [Runtime Security](documents/readme/runtime-security.md) | Kubernetes, Kyverno, kube-bench and Falco |
| [Security Improvement Register](documents/readme/security-improvements.md) | Prioritized technical development |

### Security framework

The project evaluates its security practices against NIST SP 800-218, Secure Software Development Framework Version 1.1.

- [NIST SSDF Overview](documents/readme/NIST-SSDF/NIST-SSDF.md)
- [Gap Assessment](documents/readme/NIST-SSDF/nist-ssdf-gap-assessment.md)
- [Security Requirements and Traceability](documents/readme/NIST-SSDF/security-requirements.md)
- [Security Strategy](documents/readme/NIST-SSDF/security-strategy.md)
- [Vulnerability Response](documents/readme/NIST-SSDF/vulnerability-response.md)

This represents a qualitative assessment of project-specific evidence rather than formal compliance certification.

## Repository Organization

```
.
├── .github/
│   ├── workflows/
│   └── dependabot.yml
├── .semgrep/
├── dast/
├── documents/
│   ├── images/
│   ├── readme/
│   └── workflows/
├── falco/
├── infrastructure/
├── integration/
├── k8s/
├── scripts/
│   └── neon-trigger/
├── tests/
├── app.py
├── models.py
├── security_events.py
├── Dockerfile
├── requirements.txt
├── requirements-dev.txt
└── requirements-integration.txt
```

## Known Limitations

SecureNotes intentionally retains documented residual risks and opportunities for improvement.

These include:

- Incomplete dependency and build reproducibility.
- Passive rather than fully authenticated automated DAST.
- Limited production integration coverage.
- No continuous production runtime threat detection.
- Application-only rollback without database restoration.
- Limited release evidence retention.
- Incomplete automated verification of security control effectiveness.

A passing security gate is evidence of satisfying configured security criteria, not proof of the absence of vulnerabilities.

## Future Development

The December 2026 implementation establishes a baseline for continued development beyond the original academic project.

Future experiments will focus on:

1. Regression testing of security scanners and policy enforcement.
2. Reproducible builds and production image SBOMs.
3. AWS identity, networking, infrastructure management and observability.
4. Automated Kubernetes admission and runtime security testing.
5. Deployment resilience and controlled failure experiments.
6. Security evidence ingestion, historical analytics and remediation tracking.

Detailed activities are maintained in the [Security Improvement Register](documents/readme/security-improvements.md).

The long-term objective is to develop SecureNotes into a continuously evolving laboratory for secure software engineering.

---

**Security is not simply a property of the application. It is a property of the processes used to construct, evaluate, distribute, operate, and recover it.**

SecureNotes is an experiment in making those processes observable.