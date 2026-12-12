## Lab 9: Dynamic Application Security Testing (DAST) & API Security

Dynamic application security testing was performed against OWASP Juice Shop to investigate observable application vulnerabilities, authentication weaknesses, and Broken Object Level Authorization (BOLA). The testing methodologies were subsequently applied to SecureNotes and incorporated into its automated security validation pipeline.

### Security Controls and Assessment Techniques

- OWASP ZAP baseline scanning
- OpenAPI-driven API security assessment
- Vulnerability severity classification and triage
- Manual authentication and authorization testing
- Cross-user resource access verification
- HTTP security header assessment
- JWT lifecycle and revocation testing
- Automated API security regression testing
- CI/CD security gate enforcement
- Security assessment artifact retention

### OWASP Juice Shop Assessment

OWASP Juice Shop was deployed locally using Docker and assessed using the ZAP baseline scanner. Identified findings were classified by severity, investigated, and documented with proposed remediation strategies.

| Severity | Recorded alert categories |
|---|---:|
| High | 0 |
| Medium | 2 |
| Low | 4 |
| Informational | 3 |

The baseline scan identified 95 URLs.

### Vulnerability Identification and Triage

| Finding | Proposed remediation |
|---|---|
| Missing Content Security Policy | Configure an appropriate CSP |
| Cross-domain misconfiguration | Restrict CORS origins |
| Missing cross-origin security headers | Configure appropriate browser isolation policies |
| Dangerous JavaScript functions | Review and replace unsafe functions |
| Deprecated Feature-Policy header | Migrate to Permissions-Policy |
| Cache-related observations | Prevent inappropriate storage of sensitive responses |

Juice Shop served as an intentionally vulnerable practice application. Remediation recommendations were documented rather than applied directly to the practice target.

### Broken Object Level Authorization

Two independent Juice Shop accounts were created to investigate whether authenticated users could access resources belonging to other accounts.

Manual testing demonstrated unauthorized cross-account basket retrieval despite successful authentication. Additional authorization concerns involving saved addresses and payment card functionality were investigated.

These exercises established the distinction between authentication and resource-level authorization.

### Application to SecureNotes

The laboratory findings informed the development and verification of SecureNotes security controls.

| Security test | SecureNotes result |
|---|---|
| Access protected endpoint without JWT | Rejected with HTTP 401 |
| Access using an invalid JWT | Rejected with HTTP 422 |
| Access using an expired JWT | Rejected with HTTP 401 |
| Reuse a revoked JWT | Rejected with HTTP 401 |
| Retrieve another user's notes | Unauthorized notes excluded |
| Modify another user's note | Rejected with HTTP 404 |
| Delete another user's note | Rejected with HTTP 404 |
| Verify original note following unauthorized requests | Content remains unchanged |

Automated regression tests verify both unauthorized request rejection and preservation of application state.

### SecureNotes Vulnerability Remediation

| Identified issue | Implemented improvement |
|---|---|
| Unexpected HTTP response content types | Standardized selected error responses as JSON |
| Missing X-Content-Type-Options | Added `nosniff` |
| Cross-origin resource exposure concerns | Added `Cross-Origin-Resource-Policy: same-origin` |
| Cache-related security observations | Added `Cache-Control: no-store` |
| Potential cross-user resource access | Server-side ownership validation |
| JWT reuse following logout | Persistent token revocation |

### CI/CD Integration

The SecureNotes security validation workflow was extended to incorporate automated OpenAPI-driven passive assessment using OWASP ZAP.

The assessment executes against a disposable Docker environment with isolated SQLite data and temporary authentication credentials.

HIGH-risk findings cause the DAST security gate to fail. HTML and JSON assessment reports are retained as GitHub Actions artifacts for 14 days.

Automated authenticated ZAP scanning remains a future improvement.

### Configuration Files and Supporting Evidence

| File | Purpose |
|---|---|
| [`dast/openapi.yaml`](../dast/openapi.yaml) | API specification and scanner input |
| [`dast/zap-report-before.json`](../dast/zap-report-before.json) | Initial API security assessment |
| [`dast/zap-report-after.json`](../dast/zap-report-after.json) | Post-remediation assessment |
| [`dast/zap-report-auth.json`](../dast/zap-report-auth.json) | Authenticated assessment evidence |
| [`tests/test_authorization.py`](../tests/test_authorization.py) | Cross-user authorization regression tests |
| [`tests/test_logout.py`](../tests/test_logout.py) | JWT lifecycle and revocation tests |
| [`tests/test_security_requirements.py`](../tests/test_security_requirements.py) | Application security requirements tests |
| [OWASP ZAP and API Security](readme/owasp-zap.md) | Detailed assessment, findings and remediation |
| [Security Validation Workflow](workflows/01-security.md) | Automated DAST execution and enforcement |

### Technologies

OWASP ZAP, OWASP Juice Shop, Docker, OpenAPI 3.0.3, Postman, browser developer tools, Flask, JWT, Pytest, GitHub Actions, JSON, YAML.