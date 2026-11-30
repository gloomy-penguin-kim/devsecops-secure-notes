## Lab 3: Baseline CI/CD Pipeline

A baseline CI/CD pipeline was implemented for SecureNotes using GitHub Actions, establishing automated application testing, protected development workflows, and secure cloud authentication.

### Security Controls

- Automated Python syntax validation
- Automated application testing using pytest
- Least-privilege workflow permissions
- Protected `main` branch
- Required pull requests and passing CI checks
- AWS authentication using OIDC federation
- Temporary AWS credentials instead of long-lived access keys
- Repository-specific IAM role trust policy

### CI/CD Integration

The `ci.yml` workflow runs on pushes to `main` and pull requests targeting `main`.

| Job | Responsibility |
|---|---|
| `build-test` | Install Python dependencies, validate syntax and execute automated tests |
| `deploy` | Authenticate to AWS using OIDC and verify the assumed IAM identity |

The build and test job uses read-only repository permissions. The deployment job receives additional OIDC token permissions for AWS authentication.

### Branch Protection

Branch protection requires changes to pass automated CI checks before merging into `main`. A test pull request successfully demonstrated the required `build-test` status check.

### AWS OIDC Federation

GitHub Actions authenticates to AWS through an IAM identity provider and dedicated IAM role. Temporary credentials are issued through AWS Security Token Service (STS), eliminating the need to store permanent AWS access keys in GitHub.

Successful authentication was verified using `aws sts get-caller-identity`.

### Configuration Files

| File | Purpose |
|---|---|
| `.github/workflows/ci.yml` | Baseline CI/CD pipeline |
| `requirements.txt` | Python application dependencies |
| AWS IAM trust policy | Federated identity and repository access restrictions |

### Technologies

GitHub Actions, Python, pytest, AWS IAM, AWS STS, OIDC, YAML.