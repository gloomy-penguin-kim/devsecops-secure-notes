## README.md

###### Developed SecureNotes, a Python Flask REST API backed by PostgreSQL, with JWT authentication, password hashing, and user-specific data access controls. Designed and implemented an automated DevSecOps pipeline using GitHub Actions, Semgrep, Trivy, Docker, Terraform, AWS, and OPA to enforce security throughout the software development lifecycle. Implemented Kubernetes security hardening, Kyverno admission policies, Falco runtime monitoring, and cryptographic container signing and build provenance verification using Cosign and SLSA. Evaluated security effectiveness through automated testing, vulnerability remediation, CIS benchmarks, and an OWASP SAMM maturity assessment, reducing failed Kubernetes security benchmark checks from 12 to 1. 



##### Lab 3 - Baseline CI/CD Pipeline - [summary](documents/lab3_baseline_ci_cd.md) - [coursework](documents/labs/devsecops%20lab3%20-%20Baseline%20CI_CD%20Pipeline.pdf) 
##### Lab 4 - Static Analysis (SAST) - [summary](documents/lab4_sast.md) - [coursework](documents/labs/devsecops%20lab4%20-Static%20Analysis%20(SAST).pdf)
##### Lab 5 - Software Composition Analysis and SBOM - [summary](documents/lab5_sca_sbom.md) - [coursework](documents/labs/devsecops%20lab5%20-%20%20Software%20Composition%20Analysis%20and%20SBOM.pdf)
##### Lab 6 - Container Security - [summary](documents/lab6_container_security.md) - [coursework](/documents/labs/devsecops%20lab6%20-%20Container%20Security.pdf) 
##### Lab 7 - Infrastructure as Code and Policy as Code - [summary](documents/lab7_ica.md) - [coursework](documents/labs/devsecops%20lab7%20-%20Infrastructure%20as%20Code%20and%20Policy%20as%20Code.pdf)
##### Lab 8 - Kubernetes and Cloud Native Security - [summary](documents/lab8_kubernetes.md) - [coursework](documents/labs/devsecops%20lab8%20-%20Kubernetes%20and%20Cloud%20Native%20Security%20(1).pdf)
##### Lab 10 - Supply Chain Provenance & Build Integrity - [summary](documents/lab10_supply_chain_provenance.md) - [coursework](documents/labs/devsecops%20lab10%20-%20Supply%20Chain%20Provenance%20and%20Build%20Integrity.pdf) - [SolarWinds](documents/lab10_solarwinds_response.txt) - [Notes](documents/lab10_supply_chain_provenance_notes.md) 
##### Lab 11 - Runtime Security and Incident Response - [summary](documents/lab11_runtime_sec_incident_response.md) - [coursework](documents/labs/devsecops%20lab11%20-%20Runtime%20Security%20and%20Incident%20Response%20(1).pdf)
##### Lab 12 - Compliance Self-Assessment (OWASP SAMM) - [evaluation.pdf](documents/labs/devsecops%20lab12%20-%20Compliance%20Self-Assessment%20(OWASP%20SAMM)%20%20.pdf) - [evaluation.md](documents/owasp_samm.md)
##### Other Documents - [STRIDE Analysis](documents/midterm/devsecops%20-%20STRIDE%20Threat%20Modelling.pdf) - [Pipeline Diagram](documents/midterm/midterm_diagram.png) - [Checkpoint](documents/midterm/response.txt) - [Commit SHA's Explained](documents/github_commit_sha.md)

#### Complete security architecture scope
|Lab|Security control|Tools|
|--|--|--|
|1|	Threat modeling|STRIDE, Threat Dragon
|2|	Secrets security|Gitleaks, AWS Secrets Manager
|3|	CI/CD and cloud authentication|GitHub Actions, pytest, AWS OIDC
|4|	SAST	|Semgrep
|5|	SCA and SBOM|Trivy, CycloneDX, Dependabot
|6|	Container security and signing|Docker, Hadolint, Trivy, Cosign
|7|	Infrastructure and policy as code|Terraform, Checkov, OPA
|8|	Kubernetes security|Kubernetes, Kyverno, kube-bench
|9|	DAST|OWASP ZAP
|10|	Supply chain provenance|SLSA, Cosign, GitHub Attestations
|11|	Runtime security|Falco

## DevSecOps Security Pipeline

| Workflow | Tools | Security Responsibility |
|---|---|---|
| `ci.yml` | Python, pytest, STS, GitHub OIDC, AWS IAM | Automated application testing, branch protection and secure cloud authentication |
| `sast.yml` | Semgrep, Custom YAML rules | Static analysis, insecure configuration detection and application-specific security enforcement |
| `sca.yml` | Trivy, CycloneDX | Dependency vulnerability scanning, S]BOM generation and critical vulnerability enforcement |
| `container.yml` | Docker, Hadolint, Trivy, Cosign, GHCR, SLSA, GitHub CLI | Container hardening, vulnerability scanning, artifact signing, build provenance, independent verification and deployment gating |
| `iac.yml` | Terraform, Checkov, OPA, Rego | Infrastructure validation, misconfiguration detection and policy enforcement |

## Supporting Security Automation

| Configuration | Tools | Security Responsibility |
|---|---|---|
| `.github/dependabot.yml` | Dependabot | Automated dependency updates for Python, Docker and GitHub Actions |
| `infrastructure/policy.rego` | OPA, Rego | Custom infrastructure governance requirements |
| `.semgrep/custom-rules.yml` | Semgrep | Project-specific source code security policies |
| `infastructure/.terraform.lock.hcl` | Terraform | Provider version locking and checksum verification | 
|`k8s/deployment.yaml`|Kubernetes, PSS|Workload hardening and privilege restrictions|
|`k8s/policy.yaml`|Kyverno, CEL|Admission control and resource limit enforcement|
|`k8s/kube-bench-*.txt`|kube-bench, CIS|Cluster security assessment and remediation evidence
|Kubernetes audit policy|Kubernetes API Server|Security event logging and auditability|
|Kubelet TLS configuration|ubernetes PKI, OpenSS|Authenticated control plane communication|
|`falco/falco-values.yaml`|Falco, Helm, eBPF|Runtime threat detection and custom behavioral rules|
|`falco/falco-alerts.txt`|Falco|Security event logging and incident investigation evidence|
|Incident postmortem|Incident Response|Detection analysis, contributing factors and remediation planning|


#### GitHub Action full commit SHA's

`git ls-remote https://github.com/actions/checkout.git refs/tags/v4` \
`git ls-remote https://github.com/actions/checkout.git "refs/tags/v4.2.2*"` \
[Custom function to retrieve SHA's](documents/github_commit_sha.md)


|Action	|Commit SHA
|-------|--------
|actions/checkout |`11bd71901bbe5b1630ceea73d27597364c9af683`
|sigstore/cosign-installer |`6f9f17788090df1f26f669e9d70d6ae9567deba6`
|actions/attest-build-provenance |`4d101475d8b20a2381f78447822ac1eab6504dd8`
|actions/upload-artifact|`ea165f8d65b6e75b540449e92b4886f43607fa02`


#### CI.yml: 
- **build-test:** checksout the repository, sets up python, installs dependencies, checks python syntax with compileall and then runs the application tests 
- **deploy:** after a successful build-test, it authenticates with AWS via OIDC credentials and uses the github-actions-deploy2 IAM role. 
	- permissions re restricted to contents: read and requring an id-token to write 
- Modifications made to the file:      
    - Lab 6: 
        - This may read the contents of the app (Secure Notes) source coude, public the image and signature to GHCR (write packages), and obtain a GitHub OIDC token for keyless signing 
        - "Cosign cryptographically signs that immutable reference" - signed by digest rather than signinig by tag (which is more secure).
        - Hadolint (Haskell Dockerfile Linter) is an open-source linter that checks Dockerfiles for errors and best practices by parsing them into an abstract syntax tree (AST) and using ShellCheck to lint shell commands inside RUN instructions
        - Trivy is the most popular open source security scanner for Vulnerability &, IaC, SBOM discovery, cloud scanning and Kubernetes security.
    - Lab 10: 
        - Added attestations: write permission to the build job.
        - Exported the image repository and digest as job outputs.
        - Generated SLSA build provenance.
        - Moved Cosign verification into a separate verify job.
        - Added a deploy job that depends on successful verification.

#### SAST.yml
- Examines code and configuration for insecure programming practices.
- This introduces Semgrep to perform Static Application Security Testing (SAST) automatically in Github Actions.  
- Without actually running the application, SAST examines source code and configurationf iles to look for security weaknesses 
- It is pointed at .smegrep/custom-rules.yml 

#### SCA.yml 
- Examines third-party dependencies for known vulnerabilities.
- Trivy is used to scan application dependencies for known vulnerabilities and generate a CycloneDX Software Bill of Materials (SBOM).  This is uploaded as a Github Actions artifact.  
- This security gate fails when vulnerabilities are found.  
- Trivy was tested when the Python package PyYAML 5.3.1 was introduced to `requirements.txt` because it was effected by CVE-2020-14343 and would therefore be detected and cause the workflow to fail.  

#### Dependabot.yml 
- Configured to check weelky for dependency updates. 
 
 ---

- inistall with development requirements.txt 
 `python -m pip install -r requirements-dev.txt`

`python -c "import secrets; print(secrets.token_hex(32))"`

`flask --app app init-db`
`flask --app app run`


- build the ap 
`docker build -t secure-notes .`

- test out the database connection
`docker run --rm --env-file .env secure-notes flask --app app init-db`

- run the app 
`docker run --rm -p 127.0.0.1:5000:5000 --env-file .env secure-notes`

- run the app..... 
```bash
docker run --rm -d `
    --name secure-notes-lab10 `
    --read-only `
    --cap-drop=ALL `
    --tmpfs /tmp `
    --env-file .env `
    -p 127.0.0.1:5001:5000 `
    secure-notes:main
```
- run semgrep witin docker locally 
`docker run --rm -v "${PWD}:/src" -w /src semgrep/semgrep semgrep --config auto --config .semgrep/custom-rules.yml --error .`

- run trivy within docker locally 
`docker run --rm -v "${PWD}:/src" aquasec/trivy:0.76.2 fs --scanners vuln --severity CRITICAL --exit-code 1 /src` 

- test an api point 
`Invoke-RestMethod http://localhost:5000/health`

- get main updated and make a new feature branch 

```bash 
git switch main
git pull --ff-only origin main
git switch -c descriptive-new-branch
```

- make a test user 
```powershell 
Invoke-RestMethod `
    -Uri http://localhost:5000/register `
    -Method Post `
    -ContentType "application/json" `
    -Body (@{
        username = "alice"
        password = "local-test-password"
    } | ConvertTo-Json)
```

- test login of the user
```powershell 
$result = Invoke-RestMethod `
    -Uri http://localhost:5000/login `
    -Method Post `
    -ContentType "application/json" `
    -Body (@{
        username = "alice"
        password = "local-test-password"
    } | ConvertTo-Json)

$token = $result.access_token

$headers = @{
    Authorization = "Bearer $token"
}
```

- verify the tables are correct
```sql
SELECT table_name,
       column_name,
       data_type,
       is_nullable,
       column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name IN ('users', 'notes')
ORDER BY table_name, ordinal_position;
```

- view the users 
```sql
SELECT u.id AS user_id,
       u.username,
       n.id AS note_id,
       n.content,
       n.created_at
FROM users u
LEFT JOIN notes n
    ON u.id = n.user_id
ORDER BY u.id, n.created_at;
```

- verify your indexes 
```sql 
SELECT tablename,
       indexname,
       indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename IN ('users', 'notes');
```

- to reset the data during testing
```sql
TRUNCATE TABLE notes, users RESTART IDENTITY;
```

|Priority|Improvement|Why it matters|Difficulty
|--|--|--|--|
|1|Rate-limit registration|Prevent automated account creation and excessive password-hashing work|Easy
|2|Limit HTTP request sizes|Prevent clients from sending enormous JSON payloads|Easy
|3|Audit rate-limit violations|Record blocked requests in CloudWatch without exposing credentials|Easy
|4|Production configuration validation|Refuse to start with unsafe or missing production settings|Easy–Medium
|5|JWT revocation / logout|Allow tokens to be invalidated before their 30-minute expiration|Medium
|6|Consistent API error handling|Return controlled JSON errors instead of leaking internal details|Medium
|7|Authenticated ZAP testing|Test the actual running application for security weaknesses|Medium
|8|Shared rate-limit storage|Make throttling reliable across multiple Gunicorn workers or containers|Medium



