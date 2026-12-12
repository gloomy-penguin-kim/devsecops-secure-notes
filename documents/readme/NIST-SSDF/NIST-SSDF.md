# NIST Secure Software Development Framework

## SecureNotes Security Assessment

SecureNotes applies selected practices from NIST SP 800-218, Secure Software Development Framework (SSDF) Version 1.1.

The project incorporates automated security validation, secure software construction, artifact integrity verification, cloud deployment, operational recovery, and vulnerability response.

| Practice group | SecureNotes implementation |
|---|---|
| PO: Prepare the Organization | Security requirements, automated toolchains, security gates, recurring assessments |
| PS: Protect the Software | Restricted workflow permissions, OIDC, image signing, provenance attestations, registry publication controls |
| PW: Produce Well-Secured Software | Threat modeling, secure coding, SAST, SCA, DAST, infrastructure policy, production integration tests |
| RV: Respond to Vulnerabilities | Dependabot, vulnerability assessments, remediation, automated recovery and incident postmortems |

## Supporting Documentation

| Document | Purpose |
|---|---|
| [SSDF Gap Assessment](nist-ssdf-gap-assessment.md) | Current implementation evidence and remaining gaps |
| [Security Requirements](security-requirements.md) | Requirements and verification traceability |
| [Security Strategy](security-strategy.md) | Security policies and release acceptance criteria |
| [Vulnerability Response](vulnerability-response.md) | Vulnerability identification, remediation and root-cause analysis |
| [Security Improvement Register](../security-improvements.md) | Prioritized future development and remediation |

## Assessment Scope

This documentation evaluates project-specific security evidence and distinguishes production controls from laboratory demonstrations and proposed future capabilities.

It does not constitute formal NIST compliance certification.

**Reference:** [NIST SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final)