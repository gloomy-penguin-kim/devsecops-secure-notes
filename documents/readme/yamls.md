The security-gate is configured to check that all six jobs completed successfully:

|Job|Security responsibility
|--|--|
|pytest|Automated Python and security regression tests
|semgrep|Static application security testing
|sca|Dependency scanning and SBOM
|iac-policy|Terraform, Checkov, and OPA
|container-check|Hadolint, Docker smoke test, and Trivy
|dast|OWASP ZAP baseline scan

#### GitHub Workflow Pipeline 

|Check|Feature branch push|PR into main|After Merge
|--|--|--|--|
|pytest + Python syntax|x|x| | 
|Semgrep (SAST)|x|x| |
|Trivy dependencies + SBOM| |x| |
|Terraform/Checkov/OPA| |x| | 
|Hadolint+Docker+Trivy image| |x|Revalidate|
|ZAP (DAST)| |x| | 
|Security gate| |x| | 
|Publish/sign/verify/ECR| | |x| 


```yaml
on:
  push:
    branches-ignore:
      - main
      - 'dependabot/**'

  pull_request:
    branches: [main]

  workflow_dispatch:
```