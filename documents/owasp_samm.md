## OWASP SAMM Self-Assessment

| Function | Practice | Level (0–3) | Justification |
|---|---|:---:|---|
| Governance | Strategy & Metrics | 0 | No  documented security strategy or recurring metrics review. |
| Governance | Policy & Compliance | 1 | Lab 7 implemented Checkov and OPA security policies, but formal security policies and compliance requirements remain undocumented. |
| Governance | Education & Guidance | 1 | The labs themselves are guidance, although no formal continuing education program exists. |
| Design | Threat Assessment | 1 | STRIDE modeling and Lab 10's supply chain threat scenario identified security risks, but threat assessments are not performed regularly. |
| Design | Security Requirements | 0 | Security controls have been implemented, but explicit, testable application security requirements have not been formally documented. |
| Design | Secure Architecture | 1 | Labs 6 and 8 implemented container isolation, non-root execution, and privilege restrictions, but reusable architecture standards are absent. |
| Implementation | Secure Build | 2 | Automated testing, SAST, SCA, SBOM generation, container scanning, signing, and provenance verification are integrated into the CI/CD pipeline. |
| Implementation | Secure Deployment | 1 | AWS OIDC authentication and artifact verification provide secure deployment foundations, but actual production deployment and credential procedures are absent. |
| Implementation | Defect Management | 1 | Lab 4 documented security findings, classifications, and remediation actions, but centralized defect tracking and remediation deadlines are not established. |
| Verification | Architecture Assessment | 0 | Infrastructure configurations have been assessed, but SecureNotes has not undergone a systematic security architecture review. |
| Verification | Requirements-driven Testing | 1 | Automated application and policy enforcement tests exist, but they are not formally mapped to documented security requirements. |
| Verification | Security Testing | 1 | Multiple automated security scanners are integrated into the project, but DAST and manual penetration testing targeted Juice Shop rather than SecureNotes. |
| Operations | Incident Management | 1 | Lab 11 demonstrated Falco runtime detection and blameless postmortem analysis, but automated alert routing and response runbooks are absent. |
| Operations | Environment Management | 2 | Lab 8 implemented Kubernetes security controls and CIS benchmark remediation, reducing failed checks from twelve to one. |
| Operations | Operational Management | 1 | Lab 7 implemented storage encryption, versioning, and lifecycle management, but application data retention and database recovery procedures remain undocumented. |

**Overall estimated maturity: 0.93 / 3.0**

## Security Improvement Plan

Remedies for Three of the Lowest Scoring Categories: 
1.  Strategy & Metrics: I will add `security-strategy.md`, stating that my priority is protecting accounts and private notes and that no known Critical vulnerability may be released. Monthly, I will record open High/Critical findings, median days to remediate and security-gate failure rate, then choose one corrective action.
2.  Security Requirements: I will add `security-requirements.md` with numbered, testable requirements, including note ownership, password hashing and 30-minute token expiration. I will link each to a pytest test, including two-user tests proving one user cannot create, read, update or delete another's notes. The required build-test check will run them on every pull request.
3.  Operational Management: I would document a data and service lifecycle procedure for the SecureNotes Neon PostgreSQL database, defining access permissions, backup frequency, retention periods, recovery requirements, and secure retirement procedures. I would test database restoration using a separate nonproduction environment and document the results. Obsolete environments would be decommissioned and their credentials revoked. This would establish foundational data protection and system lifecycle management practices.