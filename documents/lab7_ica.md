## Lab 7: Infrastructure as Code & Policy as Code

Terraform, Checkov, and Open Policy Agent (OPA) provide automated infrastructure security validation within the DevSecOps pipeline.

### Security Controls

- S3 public access protection
- KMS and AES256 encryption at rest
- Object versioning and lifecycle management
- Server access logging
- Least-privilege bucket policies
- EventBridge notifications
- Custom Rego policy requiring a nonempty `Project` tag

### Security Assessment

| Checkov Scan | Passed | Failed | Skipped |
|---|---:|---:|---:|
| Initial | 5 | 7 | 0 |
| Final | 32 | 0 | 3 |

The three skipped checks are documented exceptions for cross-region replication and logging bucket encryption compatibility.

### CI/CD Integration

The `iac.yml` GitHub Actions workflow automatically performs:

1. Terraform initialization and validation
2. Checkov security scanning
3. Speculative Terraform plan generation
4. OPA policy validation and enforcement

An intentional policy violation successfully triggered a CI failure. Restoring the required tag returned the pipeline to a passing state.

### Infrastructure Provisioning

All 14 planned Terraform resources were successfully provisioned in AWS. The CI workflow performs security validation without real AWS credentials or automatic infrastructure deployment.

### Technologies

Terraform, AWS S3, Checkov, OPA, Rego, EventBridge, GitHub Actions.