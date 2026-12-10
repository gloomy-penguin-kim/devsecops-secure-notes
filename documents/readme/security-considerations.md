## Security Considerations

### 5.1 Elimination of Long-Lived AWS Access Keys

Two independent federated authentication mechanisms are used to eliminate the need for permanent AWS access keys in the deployment process.

#### Developer authentication: 

AWS IAM Identity Center provides single sign-on (SSO) for administrative access from the developer's workstation.

```powershell
aws sso login --profile securenotes-admin
```

The developer authenticates through a browser, completes MFA, and receives temporary AWS credentials. When these credentials expire, the developer must refresh or reestablish the authenticated session.  

#### Automated pipeline authentication:

GitHub Actions uses OpenID Connect (OIDC) to establish trust with AWS IAM. The workflow requests an identity token from GitHub, which AWS Security Token Service (STS) exchanges for temporary credentials associated with the github-actions-deploy role. 

This is implemented in container.yml through:

```yaml
permissions:
  contents: read
  id-token: write
```
and

```yaml 
- name: Configure AWS credentials using OIDC
  uses: aws-actions/configure-aws-credentials@a7f813323b74cca5ad725a7438839cc3654d731d
  with:
    role-to-assume: arn:aws:iam::973750561741:role/github-actions-deploy
    aws-region: us-east-1
```

The IAM role determines which AWS resources and operations the workflow is authorized to access.

**Security benefits**:
- Eliminates the need to store permanent AWS access keys in GitHub Secrets.
- Limits the useful lifetime of compromised AWS credentials.
- Separates human administrative identities from automated workload identities.
- Supports least-privilege authorization through IAM policies.
- Reduces credential rotation and management requirements.

**Residual risk**: Temporary credentials can still be exploited during their validity period. The IAM role's trust policy must restrict which repositories and branches can assume the role.

Also, this implementation establishes that the deployment process does not require permanent keys. It does not establish that no older access keys exist elsewhere in the AWS account.

### 5.2 Separation of Production Secrets from Source Control
Production application secrets are maintained outside the GitHub repository and are supplied to SecureNotes through the AWS Lightsail container deployment's environment configuration.

These include:
|Environment variable|Classification|Purpose
|--|--|--|
|APP_ENV|Configuration|Selects production behavior
|DATABASE_URL|Secret|Authenticates SecureNotes to Neon PostgreSQL
|JWT_SECRET_KEY|Secret|Signs and verifies authentication tokens

During automated deployment, the existing container configuration is retrieved from Lightsail using an authenticated AWS API request.  The deployment script modifies only the container image reference, preserving the existing environment variables, open ports, startup configuration, and public endpoint settings.

```powershell
aws lightsail get-container-services \
  --service-name "$SERVICE_NAME" \
  --query 'containerServices[0]' \
  --output json > "$WORK_DIR/service.json"
```

**Security benefits**: This prevents production secrets from being committed to version control, reduces accidental disclosure through repository access, and separates application releases from credential management.

**Residual risk**: The GitHub Actions runner temporarily receives the production environment variables when retrieving the Lightsail configuration. The values are not permanently stored in GitHub, but they do cross the AWS-to-GitHub trust boundary.

This is an important distinction. The current implementation preserves secrets securely during deployment, but it does not completely isolate the CI/CD environment from production secrets.

### 5.3 Secure Handling of Temporary Deployment Files

The deployment process requires temporary JSON files containing the current Lightsail container configuration.

Because these files may contain sensitive environment variables, the script restricts filesystem permissions before creating them.
```powerhsell 
umask 077
WORK_DIR=$(mktemp -d)
trap 'rm -rf "$WORK_DIR"' EXIT
```

Each command serves a distinct security purpose.
|Command|Purpose|
|--|--|
|`umask 077`|Prevents newly created files and directories from granting group or other-user permissions
|`mktemp -d`|Creates a unique temporary working directory
|`trap ... EXIT`|Registers automatic cleanup when the shell exits
|`rm -rf "$WORK_DIR"`|Removes the temporary directory and its contents

Under normal file creation behavior, `umask 077` results in these permissions:

**Temporary file permissions**
|Owner|User|Group
|--|--|--|
|6|0|0
|rw-|---|---|

0600: Owner read/write only 

**Temporary directory permissions**
|Owner|User|Group
|--|--|--|
|7|0|0
|rwx|---|---|

0700: Owner access only 

The temporary directory contents: 

```powershell
WORK_DIR/
├── service.json
├── containers.json
├── endpoint.json
└── deployment-error.log
```

The cleanup handler executes during normal shell termination, including termination caused by many command failures.

**Security benefits**: Restricting file permissions reduces unauthorized local access, while automatic cleanup reduces the persistence of sensitive deployment information.

**Residual risk**: Filesystem permissions do not protect against processes running under the same user account or privileged processes. Additionally, abrupt runner termination may prevent the cleanup handler from executing, and file deletion is not equivalent to secure data erasure.

### 5.4 Prevention of Sensitive Information Disclosure Through Logs
CI/CD execution logs represent a potential information disclosure channel because they may be retained after workflow execution and accessed by repository collaborators.

The deployment script avoids printing complete AWS API responses and redirects potentially sensitive error output into the restricted temporary directory.

```powershell
2>"$WORK_DIR/deployment-error.log"
```

If deployment submission fails, the workflow instead displays a generic error message:

```powershell
echo "::error::Lightsail deployment submission failed"
exit 1
```

The workflow selectively extracts and displays non-secret operational information.

|Information|Logged?|
|--|--|
|Lightsail service name|Yes
|AWS region|Yes
|Deployment version|Yes
|Container image reference|Yes
|Deployment state|Yes
|Health check result|Yes
|Database connection string|No, intentionally
|JWT signing secret|No, intentionally
|Complete deployment configuration|No

**Security benefits**: This reduces accidental credential disclosure through workflow logs, deployment summaries, error responses, and retained pipeline execution history.

This follows the same principle we implemented in the Flask application's global exception handlers: provide meaningful operational information without exposing unnecessary internal details.

**Residual risk**: Suppressing detailed errors makes troubleshooting more difficult. Furthermore, secrets retrieved dynamically from AWS are not necessarily automatically masked by GitHub Actions.

We must avoid enabling verbose AWS CLI debugging or shell command tracing (set -x) during sensitive operations.

### 5.5 Enforcement of Software Supply Chain Security Gates
Production deployment is dependent on the successful completion of upstream security validation, image signing, provenance verification, and ECR publication.

GitHub Actions enforces these dependencies using the needs keyword.

```yaml
deploy-lightsail:
  needs: publish-ecr
  if: github.ref == 'refs/heads/main'
```

The publish-ecr job itself requires:

```yaml
publish-ecr:
  needs: [build-scan-publish, sign-attest, verify]
```

This establishes a chain of dependent security controls.

![container.yml security considerations with respect to lightsail](images/lightsail/securitty-considerations.png)

Each stage must succeed before the dependent deployment stage can execute.

The pipeline also uses commit-specific image tags and resolves immutable image digests, providing traceability between the source code, verified build artifact, and deployed release.

**Security benefits**: This reduces the likelihood of deploying vulnerable, unauthorized, tampered, or unverified container images into production.

**Residual risk**: Passing security scans does not establish that an application is free of vulnerabilities. The Trivy gate intentionally permits vulnerabilities without available fixes, and signature verification establishes artifact authenticity and integrity rather than application correctness.

Additionally, the Lightsail deployment currently uses a commit-specific tag rather than a digest. Enforcing ECR tag immutability would provide an additional safeguard against image substitution.


### 5.6 Rollback Implementation 

Automated application recovery following failed post-deployment verificationis being implemented. This supports the broader vulnerability response and operational resilience objectives of our secure development process.

Within `container.yml` there are several checks that cause pass/fail conditions for the rollback to place instead of a complete deployment.  The following are these desired checkpoints and their considerations: 

|Scenario|Rollback behavior
|--|--|
|Trivy security gate fails|Skipped
|Signature verification fails|Skipped
|ECR publication fails|Skipped
|Deployment fails and Lightsail retains previous release|Verify retained release, if version outputs are available
|New deployment activates but health check fails|Restore previous image
|Integration tests fail|Restore previous image
|All tests pass|Skipped
|Unexpected deployment is active|Refuse rollback
|Workflow is cancelled|Skipped

During the jobs `depoly-lightsail` and `integration-tests` there are several conditions which might trigger the `rollback-lightsail` job to execute and rollback the delopment to a previous version in AWS Lightsail. Instead of a verfied release, the rollback will also need to ensure that the current deployment is still healthy and the release of a new deployment is still (successfullY) failed.   

|Control|Rationale|
|--|--|
|Explicit previous version|Prevents accidental selection of an unrelated historical release
|Active version validation|Prevents overwriting an unrelated newer deployment
|Pending deployment validation|Prevents interference with an ongoing deployment
|Image-only rollback|Preserves current production credentials and configuration
|Restricted temporary files|Protects sensitive environment configuration
|OIDC authentication|Avoids permanent AWS access keys
|Recovery health verification|Detects unsuccessful application recovery
|Original failure retained|Prevents a recovered deployment from concealing a failed release

Following restoration of the previous application image, the pipeline automatically executes functional and security integration tests against the recovered production environment, as found in `rollback-verification`.  These tests verify that essential application functionality and security controls remain operational following recovery.  

The recovery verification job operates independently of the infrastructure deployment job and uses dedicated, unprivileged application identities. It does not receive AWS credentials, database credentials, or JWT signing secrets.  This uses GitHub Secrets to authenticate with with the live version of SecureNotes.

Successful recovery does not override the failure status of the original release. If recovery verification fails, automated remediation terminates and manual investigation is required.

**Residual risks**:
- Recovery tests could fail because of external service outages or rate limiting rather than application defects.
- Integration tests from the new commit may eventually become incompatible with an older application version.
- Database changes are not reversed by container rollback.
- The rollback and recovery verification jobs still require controlled operational testing.
 
#### Automated Rollback and Recovery Verification

A controlled fault-injection experiment was conducted to evaluate the pipeline's automated recovery capabilities. Following successful container vulnerability scanning, signing, provenance verification, registry publication, deployment, and production integration testing, an intentional verification failure was introduced.

The pipeline automatically initiated its rollback procedure, restored the previous application image, verified deployment activation, and confirmed application health. A separate recovery verification job successfully executed the production integration test suite.

The original workflow retained its failed status despite successful recovery, preserving the distinction between release success and operational recovery.

The experiment demonstrated automated application-level recovery without manual intervention, intentional application defects, or database restoration.

This has been temporarily ammended to `container.yml` under `integration-tests` to simulate a failed job that triggers the rollback procedure(s) to be invoked.  

```yaml
      - name: Simulate failed release verification
        if: >-
          ${{
            github.event_name == 'push' &&
            github.ref == 'refs/heads/main' &&
            contains(github.event.head_commit.message, '[rollback-drill]')
          }}
        run: |
          echo "::error::Intentional failure for controlled rollback drill"
          exit 1
```

Added to the top of the `container.yml` document to manually initiate the failure step: 

```yaml
on:
  push:
    branches: [main]

  workflow_dispatch:
    inputs:
      rollback_drill:
        description: "Simulate failed release verification"
        required: false
        type: boolean
        default: false
```

The workflow can be triggered from its main page on GitHub by selecting the appropriate branch.  

![GitHub rub manual workflow - failure test](images/integration/github-run-manual-workflow.png)

A successful failure:   

![Github Rollback Simulated Failure job page](images/integration/rollback-test-test.png)

Select end summaries from the Rollback clean-up jobs: 

![Github Rollback Simulated Failure main page](images/integration/githb-rollback-test-failure-success.png)



### 5.7 Relationship to STRIDE

These deployment controls also connect directly to the threat modeling work from the project.

|Control|STRIDE threats mitigated
|--|--|
|Federated authentication|Spoofing, Elevation of Privilege
|Least-privilege IAM policies|Elevation of Privilege
|Externalized production secrets|Information Disclosure
|Restricted temporary files|Information Disclosure, Tampering
|Controlled logging	Information|Disclosure
|Image signing and verification|Spoofing, Tampering
|Build provenance attestation|Tampering, Repudiation
|Deployment security gates|Tampering
|Deployment version and health verification|Denial of Service, operational failure detection


### 5.8 Accepted and Remaining Risks

Limitations and future work to do: 

- The CI/CD runner temporarily handles production secrets.
- Temporary AWS credentials remain usable until expiration or effective revocation.
- Lightsail deployment uses commit-specific image tags.
- Vulnerabilities without available fixes may pass the container security gate.
- Automated rollback has not yet been implemented.
- Production integration tests have passed manually but are not yet integrated into the deployment workflow.
