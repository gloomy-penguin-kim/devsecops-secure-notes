# **SecureNotes: Security Improvement and Future Development Register**

## **1. Objective**

This document consolidates identified security limitations, accepted residual risks, proposed architectural improvements, and opportunities for continued technical development.

The current SecureNotes implementation establishes a baseline for further experimentation rather than representing a completed or fully secured software system.

Future development will emphasize:

- Security control effectiveness.
- Automated verification of security policies.
- Software supply-chain integrity.
- AWS infrastructure security.
- Kubernetes orchestration and runtime security.
- Operational resilience and recovery.
- Security evidence collection and analysis.

## **2. Prioritization methodology**

| Priority | Definition                                             |
| -------- | ------------------------------------------------------ |
| P1       | Material security weakness or important assurance gap  |
| P2       | Improvement to an existing security control            |
| P3       | Expanded security coverage or architectural capability |
| P4       | Experimental development and technical exploration     |

| Effort   | Estimated development time                             |
| -------- | ------------------------------------------------------ |
| Small    | Less than two hours                                    |
| Medium   | Several hours to one day                               |
| Large    | Multiple development sessions                          |
| Research | Requires technical investigation before implementation |

These classifications are qualitative planning estimates, not formal risk scores or delivery commitments.

## **3. Completed security improvements**

Several weaknesses identified during the initial implementation have already been addressed.

| ID   | Improvement                                                   | Status       |
| ---- | ------------------------------------------------------------- | ------------ |
| C-01 | Remove permanent AWS credentials from deployment automation   | Implemented  |
| C-02 | Pin numerous GitHub Actions to commit SHAs                    | Implemented  |
| C-03 | Introduce artifact signing and provenance verification        | Implemented  |
| C-04 | Introduce unique container build identifiers                  | Implemented  |
| C-05 | Prevent conflicting ECR image publication                     | Implemented  |
| C-06 | Implement automated application image rollback                | Demonstrated |
| C-07 | Verify application behavior following recovery                | Demonstrated |
| C-08 | Separate authenticated and speculative Terraform planning     | Implemented  |
| C-09 | Introduce explicit OPA violation counting                     | Implemented  |
| C-10 | Consume OpenAPI specification during automated DAST           | Implemented  |
| C-11 | Explicitly clean up temporary DAST infrastructure             | Implemented  |
| C-12 | Introduce persistent integration test identities              | Implemented  |
| C-13 | Introduce Pytest fixture-based note cleanup                   | Implemented  |
| C-14 | Retain integration and recovery results as JUnit XML          | Implemented  |
| C-15 | Fail integration tests when required configuration is missing | Implemented  |
| C-16 | Pin direct integration testing dependencies                   | Implemented  |
| C-17 | Add cache-control security regression assertions              | Implemented  |
| C-18 | Preserve Neon cleanup function source in the repository       | Implemented  |

These improvements establish the baseline from which future development will proceed.

## **4. Application security improvements**

| ID     | Proposed improvement                                           | Priority | Effort |
| ------ | -------------------------------------------------------------- | -------- | ------ |
| APP-01 | Add comprehensive boundary-value input tests                   | P2       | Medium |
| APP-02 | Implement distributed rate limiting                            | P1       | Medium |
| APP-03 | Introduce PostgreSQL-specific integration tests                | P2       | Medium |
| APP-04 | Expand HTTP security header regression tests                   | P2       | Small  |
| APP-05 | Introduce database migration management with Alembic           | P1       | Large  |
| APP-06 | Implement database backup and restoration exercises            | P1       | Large  |
| APP-07 | Add structured application security event logging              | P2       | Medium |
| APP-08 | Implement production test account password rotation            | P2       | Medium |
| APP-09 | Introduce a non-sensitive release identity endpoint            | P2       | Small  |
| APP-10 | Test the Neon JWT cleanup function                             | P2       | Medium |
| APP-11 | Introduce restricted database roles for maintenance operations | P2       | Medium |

### **4.1 Application testing opportunities**

Future regression testing should investigate:

| Security requirement   | Proposed test                                             |
| ---------------------- | --------------------------------------------------------- |
| Input validation       | Test minimum, maximum, and out-of-range input lengths     |
| Authentication         | Concurrent sessions, malformed tokens and expiration      |
| Authorization          | Multiple users accessing overlapping resource identifiers |
| Rate limiting          | Concurrent requests across multiple application workers   |
| Database integrity     | Failed transactions and concurrent updates                |
| Token revocation       | Cleanup must never remove an unexpired token              |
| Database migrations    | Upgrade and downgrade compatibility                       |
| Availability           | Database connection failure and recovery                  |
| Configuration security | Missing, malformed, or prohibited environment settings    |

## **5. Security assessment improvements**

| ID      | Proposed improvement                                 | Priority | Effort |
| ------- | ---------------------------------------------------- | -------- | ------ |
| SAST-01 | Add automated custom Semgrep rule tests              | P2       | Small  |
| SAST-02 | Detect sensitive data passed to logging functions    | P2       | Medium |
| SAST-03 | Introduce Semgrep taint-based analysis               | P3       | Medium |
| SAST-04 | Retain machine-readable Semgrep reports              | P2       | Small  |
| SCA-01  | Lock production Python dependencies                  | P1       | Medium |
| SCA-02  | Generate an SBOM for each production container image | P1       | Small  |
| SCA-03  | Periodically reassess the currently deployed image   | P1       | Medium |
| DAST-01 | Validate OpenAPI definitions during CI               | P2       | Small  |
| DAST-02 | Compare Flask routes against OpenAPI operations      | P2       | Medium |
| DAST-03 | Configure automated JWT-authenticated ZAP sessions   | P1       | Large  |
| DAST-04 | Introduce controlled active API security assessments | P2       | Medium |
| DAST-05 | Strengthen ZAP JSON report validation                | P2       | Small  |
| DAST-06 | Measure actual API operation coverage                | P2       | Medium |
| DAST-07 | Restrict DAST report directory permissions           | P2       | Small  |
| TOOL-01 | Pin security scanner images and executable versions  | P1       | Medium |

## **6. Testing the security controls themselves**

This is a particularly important direction for future SecureNotes development.

Passing a security assessment establishes only that the configured assessment did not produce a blocking result. Additional testing is required to establish that the assessment mechanism correctly detects the conditions it was designed to identify.

### **6.1 Security control regression matrix**

| Security control       | Positive test                       | Negative test                                          |
| ---------------------- | ----------------------------------- | ------------------------------------------------------ |
| Semgrep                | Accept safe logging                 | Detect raw request body logging                        |
| OPA                    | Accept valid S3 Project tag         | Reject missing or whitespace-only tag                  |
| Checkov                | Accept compliant infrastructure     | Detect intentionally misconfigured infrastructure      |
| Hadolint               | Accept compliant Dockerfile         | Detect prohibited Dockerfile patterns                  |
| Trivy                  | Accept image satisfying policy      | Reject controlled vulnerable image fixture             |
| ZAP security gate      | Accept valid zero-HIGH report       | Reject report containing HIGH findings                 |
| Report validation      | Accept expected JSON structure      | Reject empty or malformed reports                      |
| Cosign                 | Verify expected signer and artifact | Reject incorrect signer or modified artifact           |
| ECR publication        | Accept matching existing image      | Reject mismatched image                                |
| Kyverno                | Accept Pod with resource limits     | Reject Pod missing required limits                     |
| Pod Security Admission | Accept compliant Pod                | Reject prohibited privileged configuration             |
| Falco                  | Observe ordinary runtime behavior   | Detect controlled suspicious behavior                  |
| Integration testing    | Verify healthy application          | Detect intentionally introduced regression             |
| Rollback               | Recover previous application image  | Refuse recovery when deployment identity is unexpected |
| JWT cleanup            | Delete eligible expired records     | Preserve active and recently expired records           |

### **6.2 Testing assessment infrastructure**

<img src="../images/improvements-testing-assessment-infrastructure.png" alt="Testing Assessment Infrastructure" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  

The objective is to distinguish between testing application security and testing whether the security assessment mechanism functions correctly.

### **6.3 Proposed repository structure**

```
security-tests/
├── semgrep/
│   └── request_logging.py
├── opa/
│   └── policy_test.rego
├── checkov/
│   ├── compliant/
│   └── noncompliant/
├── zap/
│   ├── passing-report.json
│   ├── high-risk-report.json
│   └── malformed-report.json
├── kubernetes/
│   ├── compliant-pod.yaml
│   └── noncompliant-pod.yaml
└── falco/
    └── detection-scenarios.md
```

A future `security-control-tests.yml` workflow could execute these verification suites separately from ordinary application security assessment.

Intentionally insecure test fixtures must remain isolated from production artifacts and normal assessment scope where appropriate.

## **7. Software supply-chain improvements**

| ID     | Proposed improvement                                          | Priority | Effort |
| ------ | ------------------------------------------------------------- | -------- | ------ |
| SUP-01 | Pin Docker base images by digest                              | P1       | Small  |
| SUP-02 | Improve reproducibility of application builds                 | P1       | Large  |
| SUP-03 | Promote a single assessed artifact rather than rebuilding     | P1       | Large  |
| SUP-04 | Verify newly published ECR image identity                     | P1       | Small  |
| SUP-05 | Transfer or recreate cryptographic evidence for ECR artifacts | P1       | Large  |
| SUP-06 | Strengthen provenance verification requirements               | P2       | Medium |
| SUP-07 | Generate consolidated release manifests                       | P2       | Medium |
| SUP-08 | Define historical image retention requirements                | P2       | Medium |
| SUP-09 | Reassess historical images before recovery                    | P1       | Medium |

### **7.1 Proposed release manifest**

A machine-readable release manifest could consolidate information currently distributed across GitHub Actions, GHCR, ECR, and Lightsail.

```json
{
  "source": {
    "commit": "<git-sha>",
    "workflow_run": "<run-id>",
    "run_attempt": 1
  },
  "artifact": {
    "ghcr_digest": "<sha256>",
    "ecr_digest": "<sha256>"
  },
  "security": {
    "vulnerability_gate": "pass",
    "signature_verified": true,
    "provenance_verified": true
  },
  "deployment": {
    "version": 12,
    "health": "pass",
    "integration_tests": "pass"
  }
}
```

This is an illustrative proposed schema, not an existing release artifact.

## **8. AWS infrastructure security improvements**

This could become an entire second phase of the project.

| ID     | Proposed improvement                                        | Priority | Effort   |
| ------ | ----------------------------------------------------------- | -------- | -------- |
| AWS-01 | Assert expected AWS account and assumed role                | P2       | Small    |
| AWS-02 | Separate ECR publication, deployment and recovery IAM roles | P1       | Medium   |
| AWS-03 | Bound deployment role session duration                      | P2       | Small    |
| AWS-04 | Analyze IAM permissions using Access Analyzer               | P2       | Medium   |
| AWS-05 | Establish protected remote Terraform state                  | P2       | Large    |
| AWS-06 | Manage selected AWS resources through Terraform             | P3       | Large    |
| AWS-07 | Introduce authenticated infrastructure drift detection      | P3       | Large    |
| AWS-08 | Configure CloudTrail event monitoring                       | P2       | Medium   |
| AWS-09 | Configure centralized operational logging                   | P2       | Medium   |
| AWS-10 | Evaluate runtime retrieval of production secrets            | P1       | Research |
| AWS-11 | Introduce automated cloud resource inventory                | P3       | Medium   |
| AWS-12 | Establish cloud cost monitoring and resource cleanup        | P1       | Small    |
| AWS-13 | Investigate ECS and Fargate deployment architecture         | P4       | Research |

### **8.1 AWS technical learning progression**
 
|Subject|Technology|
|--|--|
|**Identity and authorization**|IAM · STS · OIDC · Access Analyzer
|**Infrastructure management**|Terraform · S3 state · Infrastructure lifecycle
|**Cloud networking**|VPC · Subnets · Security groups · Endpoints
|**Monitoring and auditing**|CloudTrail · CloudWatch · EventBridge
|**Container infrastructure**|ECR · ECS · Fargate · Load balancing
|**Operational resilience**|Backup · Recovery · Drift detection · Cost management

Rather than immediately migrating SecureNotes to another hosting platform, individual AWS capabilities can be explored through small, disposable infrastructure experiments.

## **9. Kubernetes and runtime security improvements**

| ID     | Proposed improvement                                    | Priority | Effort   |
| ------ | ------------------------------------------------------- | -------- | -------- |
| K8S-01 | Automate disposable kind cluster creation               | P2       | Medium   |
| K8S-02 | Automate Pod Security Standard enforcement tests        | P2       | Small    |
| K8S-03 | Add Kyverno policy regression tests                     | P2       | Medium   |
| K8S-04 | Extend resource policies to init containers             | P2       | Small    |
| K8S-05 | Introduce read-only root filesystem configuration       | P2       | Small    |
| K8S-06 | Implement Kubernetes NetworkPolicies                    | P2       | Medium   |
| K8S-07 | Introduce workload-specific RBAC                        | P2       | Medium   |
| K8S-08 | Configure application readiness and liveness probes     | P2       | Small    |
| K8S-09 | Introduce multiple replicas and availability testing    | P3       | Medium   |
| K8S-10 | Implement container signature verification at admission | P3       | Large    |
| K8S-11 | Automate CIS Kubernetes Benchmark assessments           | P2       | Medium   |
| K8S-12 | Investigate remaining CIS findings and warnings         | P2       | Large    |
| RUN-01 | Add automated Falco detection tests                     | P2       | Medium   |
| RUN-02 | Expand custom Falco detection rules                     | P3       | Medium   |
| RUN-03 | Configure automated Falco alert routing                 | P2       | Medium   |
| RUN-04 | Develop incident response runbooks                      | P2       | Medium   |
| RUN-05 | Implement scheduled runtime security assessment         | P3       | Large    |
| RUN-06 | Experiment with controlled automated workload isolation | P4       | Research |

### **9.1 Future Kubernetes architecture**

<img src="../images/improvements-future-architecture.png" alt="Future Architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  


This is a proposed experimental architecture. The existing Lightsail deployment does not implement these Kubernetes capabilities.

## **10. Deployment resilience and recovery**

| ID     | Proposed improvement                                             | Priority | Effort   |
| ------ | ---------------------------------------------------------------- | -------- | -------- |
| OPS-01 | Validate rollback container identity before modification         | P1       | Small    |
| OPS-02 | Confirm historical image availability before rollback            | P1       | Small    |
| OPS-03 | Test rollback across database schema changes                     | P1       | Large    |
| OPS-04 | Establish a production-like staging environment                  | P2       | Large    |
| OPS-05 | Introduce controlled fault-injection tests                       | P2       | Medium   |
| OPS-06 | Distinguish application failure from test infrastructure failure | P2       | Medium   |
| OPS-07 | Add recovery compatibility testing                               | P2       | Medium   |
| OPS-08 | Generate deployment and recovery summaries on failure            | P2       | Small    |
| OPS-09 | Measure recovery duration and service availability               | P3       | Medium   |
| OPS-10 | Investigate blue-green and canary deployments                    | P4       | Research |

### **10.1 Proposed resilience experiments**

| Experiment                        | Expected investigation                              |
| --------------------------------- | --------------------------------------------------- |
| Application startup failure       | Whether deployment activation fails safely          |
| Database connectivity failure     | Whether health checks detect dependency failure     |
| Invalid application configuration | Whether deployment is prevented or recovered        |
| Failed integration assertion      | Whether rollback restores the expected image        |
| Historical image unavailable      | Whether rollback refuses unsafe recovery            |
| Unexpected concurrent deployment  | Whether recovery avoids overwriting another release |
| Temporary service outage          | Whether retry behavior is appropriate               |
| Database schema incompatibility   | Whether application-only rollback is sufficient     |

Experiments involving disruptive behavior should execute in disposable or explicitly designated staging environments.

## **11. Security evidence and analytics**

This is another direction I particularly like for your project because it connects security engineering with data engineering.

| ID     | Proposed improvement                                       | Priority | Effort |
| ------ | ---------------------------------------------------------- | -------- | ------ |
| EVD-01 | Require essential assessment artifacts                     | P2       | Small  |
| EVD-02 | Retain machine-readable cryptographic verification results | P2       | Small  |
| EVD-03 | Consolidate assessment evidence into release records       | P2       | Medium |
| EVD-04 | Establish longer-term security evidence archival           | P3       | Medium |
| EVD-05 | Monitor scheduled workflow failures                        | P2       | Medium |
| EVD-06 | Build a security assessment data ingestion pipeline        | P3       | Large  |
| EVD-07 | Develop historical security metrics and dashboards         | P3       | Large  |
| EVD-08 | Track remediation decisions and exception expiration       | P2       | Medium |

### **11.1 Security analytics architecture**

<img src="../images/improvements-security-analytics-architecture.png" alt="Dast Execution Architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  

Potential security metrics include:

- Vulnerability counts by severity over time.
- Mean vulnerability remediation time.
- Security gate failure frequency.
- Dependency update acceptance rates.
- Deployment success and recovery rates.
- Integration test execution duration.
- Assessment evidence availability.
- Runtime alert frequency.
- Security policy regression results.

This could eventually connect SecureNotes to your separate `devsecops-analytics` repository.

## **12. Accepted residual risks**

| Residual risk                            | Current disposition                                       |
| ---------------------------------------- | --------------------------------------------------------- |
| Vulnerabilities without available fixes  | Reported but permitted by the current container gate      |
| Passive automated DAST                   | Accepted pending authenticated and active scan automation |
| Limited production integration coverage  | Accepted for current application scope                    |
| Incomplete build reproducibility         | Deferred to future supply-chain improvements              |
| No production Kubernetes environment     | Architectural scope limitation                            |
| No production Falco monitoring           | Deferred runtime security capability                      |
| Remaining etcd ownership finding         | Accepted within disposable laboratory environment         |
| Remaining CIS warnings                   | Require additional manual assessment                      |
| Application-only rollback                | Accepted pending database recovery development            |
| Limited evidence retention               | Accepted for semester project scope                       |
| No continuous production drift detection | Deferred infrastructure management capability             |

Risk acceptance for the current educational project should not automatically be carried forward if SecureNotes acquires actual users, sensitive production data, or increased availability requirements.

## **13. Proposed 2027 development roadmap**

### **SecureNotes development roadmap**

Tentative
- DECEMBER 2026

    - **Phase 0: Preserve the semester baseline**

        - Final documentation, project submission, release tag and evidence preservation.

- JANUARY 2027

    - **Phase 1: Test the security tests**

        - Semgrep rule tests, OPA unit tests, ZAP report validation, OpenAPI validation and policy regression fixtures.

    - **Phase 2: Strengthen the supply chain**

        - Dependency locking, production image SBOM, artifact identity verification and release manifests.

- FEBRUARY 2027

    - **Phase 3: AWS infrastructure engineering**

        - IAM separation, Terraform state, cloud networking, logging, monitoring and infrastructure drift.

    - **Phase 4: Kubernetes security engineering**

        - Automated kind clusters, admission testing, network policies, Falco detection tests and runtime assessments.

- FUTURE DEVELOPMENT

    - **Phase 5: Security observability platform**

        - Security evidence ingestion, historical analytics, dashboards, incident response and controlled resilience experiments.

The roadmap is intentionally flexible and prioritizes technical learning over arbitrary completion deadlines.

## **14. Definition of completion**

An improvement should not be considered complete solely because its configuration or implementation exists.

Each completed improvement should include:

1. A defined security requirement.
2. A documented implementation.
3. Positive verification evidence.
4. Negative verification evidence where applicable.
5. Identified limitations and residual risks.
6. Updated technical documentation.
7. Relevant retained assessment evidence.

## **15. Conclusion**

SecureNotes provides a continuing experimental environment for studying secure software development, cloud infrastructure, application security, software supply-chain integrity, runtime security, and operational resilience.

Future development will emphasize demonstrable security outcomes rather than simply increasing the number of tools incorporated into the project.
