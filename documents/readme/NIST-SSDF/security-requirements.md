# SecureNotes Security Requirements and Traceability

**Status:** Proposed project policy, prepared December 4, 2026.  
**Applies to:** SecureNotes application and GitHub Actions CI/CD pipeline.  
**Reference:** NIST SP 800-218 SSDF v1.1, primarily PO.1.2, PW.1.2, PW.5.1, PW.8.1–PW.8.2.  
**Review:** After material changes to authentication, note authorization, deployment, or threat model.

Security requirements are written as observable outcomes. A linked test demonstrates only the behavior it actually asserts. Where no test is identified, the requirement is *implemented but verification incomplete* or *planned*, as noted.

| ID | Security requirement | Current evidence | Verification status |
|---|---|---|---|
| SR-01 | User passwords must be stored as hashes, not plaintext. | `app.py` uses Werkzeug `generate_password_hash`; `tests/test_app.py::test_register` verifies hashes.  | Tested for selected invalid lengths and data types; complete boundary coverage remains pending |
| SR-02 | Registration must validate username and password types and lengths (username 3–80; password 12–128). | `app.py` `/register` input checks. | Implemented; Tested across protected endpoints, including missing, malformed, expired and revoked tokens |
| SR-03 | Login must issue signed, time-limited JWTs that represent the authenticated user (configured 30 minutes). | `app.py` JWT configuration; `test_login`, `test_expired_jwt`. | Partially tested: not the exact lifetime |
| SR-04 | Missing, altered, expired, and revoked tokens must not authorize requests to protected endpoints. | `@jwt_required()`; `test_read_notes_with_jwt_422`, `test_expired_jwt`, `test_using_revoked_jwt`, `test_logout_without_jwt`. | Tested for selected cases; add missing-token `/notes` test |
| SR-05 | Logout must revoke only the current token; an independently issued token must remain valid. | `RevokedToken`, `@jwt.token_in_blocklist_loader`; `test_logout_revokes_only_current_token`, `test_login_after_logout`. | Tested |
| SR-06 | Users must access, update, and delete only notes belonging to their authenticated identity. | Owner-scoped SQLAlchemy queries in `/notes` and `/notes/<id>`; `test_users_cannot_access_each_others_notes`. | Tested |
| SR-07 | Note creation and modification must reject invalid or empty content and limit content to 5,000 characters. | Input validation in `app.py`. | Implemented; Tested for null, empty, whitespace-only, numeric and oversized content during creation and modification. |
| SR-08 | Registration and login must be rate-limited to control automated abuse (currently 20/hour and 5/minute). | `Flask-Limiter`; `test_rate_limits_register`, `test_rate_login`. | Tested for single-process in-memory storage; multi-worker enforcement not demonstrated |
| SR-09 | Oversized HTTP request bodies must be rejected (currently 64 KiB). | Flask `MAX_CONTENT_LENGTH`; `test_oversized_registration`. | Tested |
| SR-10 | Authentication failures must be logged in structured form without passwords or submitted usernames. | `security_events.py`; `test_failed_login_emits_safe_json_event`, `test_malformed_login_emits_safe_json_event`. | Tested for selected failure paths |
| SR-11 | Server errors must return sanitized responses that do not leak stack traces or DB connection details. | Flask error handlers in `app.py`. | Implemented; Tested through simulated database and unexpected application failures |
| SR-12 | Responses must include the approved defensive headers (`X-Content-Type-Options: nosniff`; `Cross-Origin-Resource-Policy: same-origin`). | `app.py` `after_request`. | Implemented; Tested locally and through production integration testing |
| SR-13 | PRs targeting `main` must pass pytest, SAST, SCA, IaC policy, container security, DAST, and an aggregate result gate. | `.github/workflows/security.yml`, `security-gate`; repository ruleset must be checked for enforcement. | Configured; branch protection is separate evidence |
| SR-14 | Container images published to ECR must be scanned, signed, attested, and verified by digest before publication. | `.github/workflows/container.yml` chain `build-scan-publish → sign-attest → verify → publish-ecr`. | 	Configured through signing and digest verification; production artifact identity remains an assurance gap|
| SR-15 | Production database secrets and JWT signing secrets must not be committed, embedded in images, or made available to untrusted PR jobs. | `.gitignore`, `.dockerignore`, read-only PR workflow permissions. | Externalized from source; deployment automation temporarily accesses existing production configuration |
| SR-16 | Responses must include `Cache-Control: no-store`                                                      | Local and production security header tests | Tested                                            |
| SR-17 | Production deployment must undergo functional and security verification                               | `integration-tests` job                    | Implemented                                       |
| SR-18 | Failed post-deployment verification must initiate recovery when rollback conditions are satisfied     | `rollback-lightsail` job                   | Demonstrated                                      |
| SR-19 | Restored application images must undergo health and integration verification                          | `rollback-verification` job                | Demonstrated                                      |
| SR-20 | Missing integration configuration must cause test failure                                             | `base_url` and authentication fixtures     | Implemented                                       |
| SR-21 | Routine integration tests must use dedicated test identities and attempt cleanup of temporary records | `integration/conftest.py`                  | Implemented                                       |
| SR-22 | Automated DAST must evaluate the documented API and reject HIGH-risk findings                         | OpenAPI specification and ZAP gate         | Implemented                                       |
| SR-23 | Security assessments must retain designated supporting evidence                                       | Workflow artifact configurations           | Implemented                                       |
| SR-24 | JWT maintenance must preserve unexpired revocation records                                            | Neon cleanup function                      | Implemented; dedicated regression testing pending |
| SR-25 | Production deployment automation must use temporary federated AWS credentials                         | GitHub Actions OIDC                        | Implemented                                       |

## Requirements-to-risk examples

- **BOLA / elevation of privilege:** SR-06, supported by `tests/test_authorization.py`.
- **Token theft/replay and spoofing:** SR-03 through SR-05, supported by JWT and logout tests.
- **Denial of service / password guessing:** SR-08 and SR-09, supported by rate-limit and request-size tests.
- **Sensitive data disclosure / repudiation:** SR-10 through SR-12, logging and response hardening.
- **Supply-chain tampering:** SR-13 through SR-15, protected PRs and verified release artifacts.

## Verification gaps to schedule

- Complete positive and negative boundary-value testing.
- Verify exact JWT lifetime requirements.
- Verify rate limiting across multiple workers.
- Automate OpenAPI specification conformance testing.
- Add PostgreSQL-specific regression testing.
- Test JWT cleanup eligibility and preservation.
- Verify security gate behavior using controlled failure fixtures.
- Verify branch protection and production artifact identity.


**Interpretation:** The requirements above are project-specific controls aligned with the SSDF. This table is not a NIST certification claim.
