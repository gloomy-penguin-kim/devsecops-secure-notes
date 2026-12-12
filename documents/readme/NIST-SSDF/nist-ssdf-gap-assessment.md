# **SecureNotes NIST SSDF v1.1 Gap Assessment**

**Original assessment:** December 4, 2026\
**Revised assessment:** December 11, 2026\
**Framework:** NIST SP 800-218, Secure Software Development Framework v1.1\
**Scope:** SecureNotes application, CI/CD pipeline, production deployment, infrastructure security, and supporting laboratory exercises.

**Framework reference:** [NIST Secure Software Development Framework](https://csrc.nist.gov/projects/SSDF).
### **Assessment classifications**

| Status       | Definition                                                                |
| ------------ | ------------------------------------------------------------------------- |
| Demonstrated | Repository implementation or recorded evidence supports the practice      |
| Partial      | Relevant controls exist, but material verification or process gaps remain |
| Lab only     | Capability demonstrated outside the production environment                |
| Planned      | Proposed improvement without completed implementation                     |

A demonstrated practice does not imply that every associated SSDF task has been fully satisfied.

## **1.1 Prepare the Organization (PO)**

| Practice                             | Status       | SecureNotes evidence                                                                                          | Remaining gap                                                             |
| ------------------------------------ | ------------ | ------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| PO.1 Security requirements           | Partial      | Security requirements register, STRIDE assessment, dedicated security requirements tests, OpenAPI constraints | Complete requirements-to-test traceability                                |
| PO.2 Roles and responsibilities      | Partial      | Defined maintainer responsibilities and proposed vulnerability response procedure                             | Formal review and documented risk acceptance                              |
| PO.3 Supporting toolchains           | Demonstrated | GitHub Actions, automated security assessments, artifact retention, scheduled workflows                       | Scanner pinning and security control regression tests                     |
| PO.4 Security criteria               | Demonstrated | Explicit vulnerability thresholds, aggregate security gate, production integration and recovery gates         | Verify repository ruleset enforcement and test gate failure conditions    |
| PO.5 Secure development environments | Partial      | Disposable SQLite environments, restricted permissions, OIDC, temporary file protections                      | Access reviews, staging environment, stronger production secret isolation |

## **1.2 Protect the Software (PS)**

| Practice                             | Status       | SecureNotes evidence                                                                  | Remaining gap                                                                 |
| ------------------------------------ | ------------ | ------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| PS.1 Protect source and artifacts    | Partial      | SHA-pinned Actions, restricted job permissions, Git history, ECR publication controls | Periodic access review and independent verification of repository protections |
| PS.2 Release integrity verification  | Demonstrated | Cosign signing, provenance attestations, digest verification before ECR publication   | End-to-end artifact identity verification through production deployment       |
| PS.3 Release archival and provenance | Partial      | GHCR/ECR artifacts, attestations, retained scan reports, JUnit XML results            | Production image SBOM, release manifest, long-term evidence retention         |

## **1.3 Produce Well-Secured Software (PW)**

| Practice                           | Status       | SecureNotes evidence                                                                                 | Remaining gap                                                                            |
| ---------------------------------- | ------------ | ---------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| PW\.1 Secure software design       | Demonstrated | STRIDE threat modeling, API authorization architecture, deployment trust boundaries                  | Maintain threat model following architectural changes                                    |
| PW\.2 Design review                | Partial      | Documented architecture decisions and security considerations                                        | Independent architecture review                                                          |
| PW\.4 Secure software components   | Partial      | Dependabot, Trivy, SBOM generation, pinned integration dependencies                                  | Production dependency locking and release-specific SBOM                                  |
| PW\.5 Secure coding practices      | Demonstrated | Input validation, password hashing, JWT revocation, ownership enforcement, sanitized errors          | Expanded boundary-value tests and coding standards                                       |
| PW\.6 Secure build configuration   | Demonstrated | Hardened Dockerfile, non-root execution, Hadolint, image vulnerability gates                         | Immutable build inputs and improved reproducibility                                      |
| PW\.7 Source code analysis         | Demonstrated | Automated Semgrep analysis and custom sensitive-logging rule                                         | Custom rule regression tests and structured findings retention                           |
| PW\.8 Executable security testing  | Demonstrated | Pytest, container smoke tests, OpenAPI-driven DAST, production integration and recovery verification | Authenticated CI DAST, PostgreSQL-specific tests, security control verification          |
| PW\.9 Secure default configuration | Partial      | Required JWT signing secret, request size restrictions, security headers, rate limiting              | Distributed rate limiting, runtime secret management and production configuration review |

## **1.4 Respond to Vulnerabilities (RV)**

| Practice                          | Status       | SecureNotes evidence                                                                 | Remaining gap                                                               |
| --------------------------------- | ------------ | ------------------------------------------------------------------------------------ | --------------------------------------------------------------------------- |
| RV.1 Vulnerability identification | Partial      | Dependabot, recurring security workflows, Trivy, Semgrep and ZAP                     | Continuous assessment of deployed artifacts and formal vulnerability intake |
| RV.2 Vulnerability remediation    | Demonstrated | OpenSSL remediation, rescanning, automated recovery and proposed response procedures | Formal issue tracking, response targets and exception review                |
| RV.3 Root-cause analysis          | Partial      | OpenSSL investigation, rollback experiment and Falco incident postmortem             | Systematic root-cause tracking and recurring weakness analysis              |

## **2. Assessment summary**

| Practice group | Assessed | Demonstrated | Partial |
| -------------- | -------- | ------------ | ------- |
| PO             | 5        | 2            | 3       |
| PS             | 3        | 1            | 2       |
| PW             | 8        | 6            | 2       |
| RV             | 3        | 1            | 2       |
| **Total**      | **19**   | **10**       | **9**   |

The assessment indicates that SecureNotes has established security controls throughout the software development lifecycle, with particularly substantial implementation evidence in automated security assessment, secure coding, software construction, artifact verification, and executable security testing.

The remaining gaps primarily concern sustained operational assurance, reproducibility, formalized governance, and verification of the security controls themselves.

## **3. Improvements since the original assessment**

| Area                        | December 4 baseline            | December 11 implementation                          |
| --------------------------- | ------------------------------ | --------------------------------------------------- |
| Production delivery         | Container publication          | Automated Lightsail deployment                      |
| Recovery                    | Proposed recovery procedure    | Automated rollback and recovery verification        |
| Production security testing | Limited production evidence    | Dedicated integration suite                         |
| DAST                        | Automated baseline scanning    | OpenAPI-driven passive assessment                   |
| Test identities             | Temporary account creation     | Persistent dedicated accounts                       |
| Test data management        | Test-level cleanup             | Fixture-based cleanup and verification              |
| Test evidence               | Workflow logs                  | Structured JUnit XML artifacts                      |
| Infrastructure assessment   | Speculative Terraform planning | Separate authenticated planning workflow            |
| Dependency governance       | Dependabot configuration       | Documented recurring dependency maintenance         |
| Security documentation      | Individual laboratory reports  | Consolidated technical and workflow documentation   |
| Runtime security            | Individual exercises           | Integrated Kubernetes and Falco security assessment |
| Future remediation          | Distributed recommendations    | Consolidated improvement register                   |

## **4. Laboratory security capabilities**

The following controls contribute supporting evidence toward the SSDF but are not continuously enforced in the current Lightsail environment.

| Capability                          | Relevant practices | Status   |
| ----------------------------------- | ------------------ | -------- |
| Kubernetes Pod Security Standards   | PO.4, PW\.9        | Lab only |
| Kyverno admission control           | PO.4, PW\.9        | Lab only |
| CIS Kubernetes Benchmark assessment | PO.5, RV.1, RV.2   | Lab only |
| Kubernetes audit logging            | PO.5, PS.1         | Lab only |
| Falco runtime detection             | RV.1               | Lab only |
| Runtime security postmortem         | RV.2, RV.3         | Lab only |

The distinction between laboratory demonstration and production implementation is necessary to avoid overstating operational security coverage.

## **5. Security improvement priorities**

| Development objective                             | Relevant practices       | Improvement register |
| ------------------------------------------------- | ------------------------ | -------------------- |
| Test security controls themselves                 | PO.3, PO.4, PW\.7, PW\.8 | Section 6            |
| Improve artifact traceability and reproducibility | PS.2, PS.3, PW\.4, PW\.6 | Section 7            |
| Strengthen AWS infrastructure security            | PO.5, PS.1, PW\.9        | Section 8            |
| Expand orchestration and runtime security         | PO.4, PW\.9, RV.1        | Section 9            |
| Improve deployment resilience                     | PW\.8, RV.2              | Section 10           |
| Establish security analytics                      | PO.3, RV.1, RV.2, RV.3   | Section 11           |

Detailed remediation activities, priorities, estimated effort, and proposed development milestones are maintained in the Security Improvement Register.

## **6. Evidence inventory**

| Evidence                                | Location                 |
| --------------------------------------- | ------------------------ |
| Security validation workflow            | security.yml             |
| Production release workflow             | container.yml            |
| Authenticated infrastructure assessment | terraform-plan.yml       |
| Application regression tests            | tests/                   |
| Production integration tests            | integration/             |
| API specification                       | openapi.yaml             |
| Security workflow documentation         | 01-security.md           |
| Container workflow documentation        | 02-container.md          |
| Runtime security assessment             | runtime-security.md      |
| Security improvements                   | security-improvements.md |

## **7. Conclusion**

The SecureNotes project demonstrates the application of secure software development practices across application design, implementation, automated assessment, artifact verification, deployment, recovery, and vulnerability response.

The project has progressed from individual security exercises toward an integrated software delivery architecture with measurable security outcomes.

Future development will emphasize improved assurance through automated security control testing, infrastructure security, runtime visibility, reproducible builds, and structured evidence collection.

This assessment is a qualitative evaluation of project-specific evidence. It does not constitute formal NIST compliance verification or certification.
