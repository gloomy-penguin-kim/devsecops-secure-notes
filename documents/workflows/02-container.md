# `container.yml`: Software Supply Chain Security and Continuous Deployment
## 1. Workflow Architecture

The container workflow is responsible for constructing, evaluating, publishing, cryptographically signing, verifying, and deploying SecureNotes container images to the production hosting environment.

It also incorporates post-deployment integration testing, automated rollback, and recovery verification.

The workflow establishes a chain of trust between the accepted application source code, the published container artifact, and the deployed production application.

### 1.1 Normal execution path

<img src="../images/container-execution-path.svg" alt="Container.yml workflow - normal execution path" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

Simplified normal execution path. Several jobs also declare dependencies on earlier jobs to access their outputs.

### 1.2 Conditional recovery path

<img src="../images/container-recovery-path.svg" alt="Container.yml workflow - conditional recovery path" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

Rollback is conditional and includes safeguards against restoring an inappropriate deployment version.
A successful rollback does not erase the original deployment failure. The workflow retains the failed release status while separately demonstrating successful application recovery.

### 1.3 Separation of workflow responsibilities

|Responsibility|`security.yml`|`container.yml`|
|--|--|--|
|Python unit testing|Yes|No|
|Static application security testing|Yes|No
|Source dependency assessment|Yes|No
|IaC and PaC assessment|Yes|No
|Container security validation|Yes|Yes
|OWASP ZAP baseline assessment|Yes|No
|Container publication|No|Yes
|Artifact signing|No|Yes
|Build provenance|No|Yes
|Cryptographic verification|No|Yes
|Production deployment|No|Yes
|Production integration testing|No|Yes
|Automated recovery|No|Yes

Container security assessment is intentionally repeated in the deployment workflow because the production image is constructed independently from the pre-merge candidate image.

This ensures that the actual release artifact undergoes vulnerability assessment before publication.

## 2. Workflow Triggers

```yaml
name: Build. Scan, Sign, Attest, Verify, Publish to ECR

on:
  push:
    branches: [main]
```

The container deployment workflow executes whenever changes are pushed to the main branch, including successfully merged pull requests.

Unlike `security.yml`, it does not execute automatically on feature branch pushes or pull request events.

|Event|Security validation|Production deployment
|--|--|--|
|Feature branch push|✓| |
|Dependabot branch push| | |		
|Pull request to main|✓| |
|Push to main| |✓|
|Manual dispatch|✓| |

The current version of `container.yml` no longer contains workflow_dispatch. Manual dispatch was previously used during the controlled rollback experiment.

### 2.1 Security rationale

Restricting deployment to the production branch establishes a boundary between development activity and production infrastructure.

Combined with branch protection and required security checks, this supports controlled promotion of application changes into production.

### 2.2 Limitations and residual risk

|Limitation|Implication|
|--|--|
|No path filtering|Documentation-only changes can trigger production deployments
|Reliance on branch protection|Direct or privileged pushes could bypass pre-merge validation
|No deployment approval environment|Accepted changes automatically progress toward production
|No manual dispatch|Independent manual deployment requires workflow modification or rerunning an existing execution

The documentation-only deployment issue is a particularly easy improvement to consider during the hardening pass.

## 3. Deployment Concurrency Control

```yaml
concurrency:
  group: securenotes-production
  cancel-in-progress: false
```

### 3.1 Objective

Prevent simultaneous production deployment workflows from modifying the same infrastructure.

Without concurrency control, multiple workflow executions could interfere with one another during deployment, integration testing, or rollback.

### 3.2 Configuration analysis

|Configuration|Purpose
|--|--|
|`concurrency`|Establishes workflow execution restrictions
|`group`|Assigns executions to a shared concurrency group
|`securenotes-production`|Identifies the production deployment group
|`cancel-in-progress: false`|Prevents newer executions from automatically canceling the currently running execution

### 3.3 Concurrency behavior

**Production deployment timeline**

<img src="../images/container-concurrency-behavior.svg" alt="Security.yml workflow - container-check job" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

A subsequent deployment waits while the current deployment workflow completes.

This is particularly important because the concurrency restriction covers the entire workflow, including production integration testing and conditional recovery.

A new execution cannot begin deploying another image while the previous workflow is still performing its rollback procedure.

### 3.4 Security considerations

Concurrency control supports several operational security objectives:

|Objective|Benefit|
|--|--|
|Deployment integrity|Reduces conflicting production modifications
|Availability|Prevents newer runs from automatically interrupting active deployments
|Recovery consistency|Allows rollback procedures to complete
|Version traceability|Simplifies association between workflow runs and deployment versions
|Race condition reduction|Reduces conflicting access to shared production resources

### 3.5 Limitations and residual risk

[GitHub's default concurrency behavior](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency?apiVersion=2022-11-28) allows one running execution and one pending execution within a concurrency group. A newer pending execution can replace an existing pending execution. This is not an unlimited deployment queue. 


|Limitation|Implication|
|--|--|
|Limited pending queue|Intermediate commits may not receive individual deployments|
|Repository-scoped concurrency|Does not prevent external AWS console changes|
|Manual cancellation|An authorized user can still interrupt an execution|
|No distributed infrastructure lock|External processes may modify the Lightsail service independently|

The later deployment-version validation logic provides an additional safeguard against unexpected infrastructure changes.

### 3.6 NIST SSDF alignment
|Practice|Application|
|--|--|
|PO.3|Maintain controlled deployment toolchains
|PO.4|Establish deployment execution requirements
|PS.1|Protect software against unauthorized or conflicting modifications


## 4. Workflow Permissions and Authorization

### 4.1 Workflow-level permissions

```yaml
permissions:
  contents: read
  packages: write
  id-token: write
  attestations: write
```

Unlike `security.yml`, the deployment workflow requires permissions beyond read-only repository access.

|Permission|Purpose|
|--|--|
|`contents: read`|Retrieve application source code
|`packages: write`|Publish container images and associated artifacts to GHCR
|`id-token: write`|Request OIDC identity tokens
|`attestations: write`|Generate build provenance attestations

These [GitHub permissions](https://docs.github.com/en/enterprise-cloud%40latest/actions/reference/workflows-and-actions/workflow-syntax) establish the default capabilities of the workflow. Individual job permissions override the workflow-level configuration.  

### 4.2 Job-level permission matrix

This table reflects the actual permissions declared in the current YAML.

|Job|Contents|Packages|OIDC|Attestations
|--|--|--|--|--|
|`build-scan-publish`|Read|Write|Write|Write
|`sign-attest`|Read|Write|Write|Write
|`verify`|Read|Read|None|Read
|`publish-ecr`|Read|Read|Write|None
|`deploy-lightsail`|Read|None|Write|None
|`integration-tests`|Read|None|None|None
|`rollback-lightsail`|Read|None|Write|None
|`rollback-verification`|Read|None|None|None

**Permission distribution**

Each row represents one job in the current deployment workflow.Job	

|Contents|Packages|OIDC|Attest.|
|--|--|--|--|
|Build|R|W|W|W
|Sign & attest|R|W|W|W
|Verify|R|R|–|R
|Publish ECR|R|R|W|–|
|Deploy|R|–|W|–|
|Integration|R|–|–|–|
|Rollback|R|–|W|–|
|Recovery tests|R|–|–|–|


### 4.3 Authentication versus authorization

The workflow employs two distinct authorization systems.

|Authorization system|Responsibility
|--|--|
|GitHub Actions permissions|Control repository, package, attestation and identity token access
|AWS IAM permissions|Control permitted operations against AWS infrastructure

The `id-token: write` permission does not directly grant permission to modify AWS resources.

It permits the workflow to request an OIDC identity token, which can then be exchanged for temporary AWS credentials if the AWS IAM trust policy accepts the identity.

- **GitHub Actions job**: `id-token: write`

- **GitHub OIDC identity token**: Repository and branch identity claims

- **AWS IAM trust policy**: Verify the supplied federated identity

- **AWS Security Token Service**: Issue temporary AWS credentials

- **IAM permissions policy**: Authorize specific AWS operations

- **AWS infrastructure**: ECR publication and Lightsail deployment

### 4.4 Separation of duties
The workflow separates artifact construction, signing, verification, deployment, and recovery into independent jobs with distinct permission requirements.

For example, the verification job requires read access to packages and attestations but does not require permission to generate new signatures, publish images, or authenticate to AWS.

Similarly, production integration tests require application-level authentication credentials rather than AWS infrastructure credentials.

### 4.5 Limitations and residual risk
Here are a few opportunities for improvement while constructing the permission matrix.

|Limitation|Potential remediation
|--|--|
|Broad workflow-level permissions|Establish contents: read as the default and elevate permissions only at job level
|Build job has attestation permissions|Remove permissions unnecessary for image construction and publication
|Build job has OIDC permissions|Remove if confirmed unnecessary for that job
Shared AWS deployment role|Consider separate roles for ECR publication and Lightsail deployment
|Checkout credential persistence|Disable where subsequent Git authentication is unnecessary

The first three are promising candidates for the hardening pass. The `build-scan-publish` job constructs and publishes images, whereas the actual signing and attestation operations occur in `sign-attest`.

We should verify those requirements before removing permissions.
### 4.6 NIST SSDF alignment
|Practice|Application|
|--|--|
|PO.2|Establish security responsibilities
|PO.3|Secure supporting development and deployment toolchains
|PS.1|Protect software and release artifacts from unauthorized access
|PS.2|Support release integrity verification


## 5. Job-Level Implementation

|Section|Job|Primary responsibility
|--|--|--|
|5.1|`build-scan-publish`|Build, assess and publish container image
|5.2|`sign-attest`|Establish cryptographic identity and provenance
|5.3|`verify`|Verify artifact authenticity and provenance
|5.4|`publish-ecr`|Transfer verified artifact to AWS
|5.5|`deploy-lightsail`|Controlled production deployment
|5.6|`integration-tests`|Production application validation
|5.7|`rollback-lightsail`|Automated recovery
|5.8|`rollback-verification`|Validate recovered application
 
## **5.1 Build, Scan and Publish (**`build-scan-publish`**)**

#### **Objective**

Construct the production candidate container image, evaluate its security posture, publish the successfully assessed image to GitHub Container Registry (GHCR), and establish an immutable artifact reference for subsequent signing, verification, and deployment.

This job represents the transition from source code to a distributable software artifact.

### **5.1.1 Execution architecture**

Normal successful execution path. Credential cleanup is attempted even when an earlier step fails.

### **5.1.2 Job configuration**

```yaml
  build-scan-publish:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest

    permissions:
      contents: read
      packages: write
      id-token: write
      attestations: write

    outputs:
      image-repo: ${{ steps.image.outputs.image-repo }}
      digest: ${{ steps.image.outputs.digest }}
      build-tag: ${{ steps.image.outputs.build-tag }}

    env:
      IMAGE: ghcr.io/${{ github.repository }}:${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}
```

| Configuration | Purpose                                                        |
| ------------- | -------------------------------------------------------------- |
| `if`          | Restricts execution to the production branch                   |
| `runs-on`     | Establishes the GitHub-hosted build environment                |
| `permissions` | Defines job-specific authorization                             |
| `outputs`     | Exposes artifact identification information to downstream jobs |
| `IMAGE`       | Constructs a unique container image tag with job run                       |

The image reference is particularly important because it establishes traceability throughout the remainder of the deployment pipeline.

### **5.1.3 Unique build identifiers**

The container image tags are constructed from three GitHub Actions context values:

```yaml
IMAGE: ghcr.io/${{ github.repository }}:${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}
```

| Identifier           | Represents                                 |
| -------------------- | ------------------------------------------ |
| `github.repository`  | Repository owner and name                  |
| `github.sha`         | Source commit identifier                   |
| `github.run_id`      | Unique workflow run identifier             |
| `github.run_attempt` | Execution attempt within that workflow run |
 

#### **Architectural rationale**

Originally, container image tags were based exclusively on the Git commit SHA.

```yaml
repository:commit-sha
```

However, rebuilding the same commit does not necessarily produce an identical container image.

Differences can originate from mutable base images, independently resolved package versions, build metadata, and other environmental factors.

During the controlled rollback experiment, rebuilding an existing commit produced a different image ID while attempting to publish under an existing immutable ECR tag.

The pipeline correctly rejected the conflicting image publication.

The tagging strategy was subsequently modified:

```yaml
repository:commit-sha-run-id-run-attempt
```

This allows independently constructed artifacts to receive distinct identifiers even when their source commit is identical.

#### **Supporting evidence**

| Event                            | Evidence                                                                                                                                 |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Original publication conflict    | [Workflow run 48493200448](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/actions/runs/48493200448?utm_source=chatgpt.com) |
| Unique image tag implementation  | [Pull request #43](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/pull/43?utm_source=chatgpt.com)                          |
| Successful subsequent deployment | [Workflow run 48501356966](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/actions/runs/48501356966?utm_source=chatgpt.com) |
| Successful recovery experiment   | [Workflow run 48502382416](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/actions/runs/48502382416?utm_source=chatgpt.com) |

Initial Failure pointing out different image tags:  

![Container.yml failed step to Publish to ECR](../images/build-scan-publish-execution-failed-step.png)

A successful run after update to `container.yml`: 

![Container.yml success step to Publish to ECR](../images/build-scan-publish-execution-success-step.png)


### **5.1.4 Source code retrieval and container security assessment**

```yaml
      - name: Checkout repository
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1

      - name: Lint Dockerfile with Hadolint
        run: |
          docker run --rm -i hadolint/hadolint < Dockerfile

      - name: Build image
        run: docker build -t "$IMAGE" .
```

The workflow repeats the container security controls implemented in `security.yml`.

Detailed explanations of these controls are provided in [01-security.md, section 4.5.](./01-security.md#45-container-security-validation-container-check)

| Step                | Security responsibility                                      |
| ------------------- | ------------------------------------------------------------ |
| Checkout repository | Retrieve accepted source code                                |
| Hadolint            | Evaluate Dockerfile construction practices                   |
| Docker build        | Construct the production candidate artifact                  |
| Hardened smoke test | Verify application startup under restrictive conditions      |
| Trivy reporting     | Identify and retain HIGH and CRITICAL vulnerability findings |
| Vulnerability gate  | Reject fixable HIGH and CRITICAL vulnerabilities             |

The important distinction is that these assessments now evaluate the **actual image intended for publication**, rather than an independently constructed pre-merge candidate.

### **5.1.5 Publication security boundary**

Container publication occurs only after the preceding security assessment steps have completed successfully.
 

<img src="../images/build-scan-publish-pubication-security-boundary.svg" alt="Container.yml - build, scan, publish - security bounrdary" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width: 600px"> 

This establishes a security boundary between locally constructed software and distributed software artifacts.

### **5.1.6 GitHub Container Registry authentication**

```yaml
      - name: Log in to GitHub Container Registry
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: |
          printf '%s' "$GH_TOKEN" | docker login ghcr.io \
            -u "${GITHUB_ACTOR}" \
            --password-stdin
```

The workflow authenticates to GitHub Container Registry using the automatically provided GitHub Actions token.

| Configuration          | Purpose                                                           |
| ---------------------- | ----------------------------------------------------------------- |
| `secrets.GITHUB_TOKEN` | Provides the workflow's temporary GitHub authentication token     |
| `GH_TOKEN`             | Exposes the token within the individual step                      |
| `printf '%s'`          | Writes the token to standard output without an additional newline |
| `GITHUB_ACTOR`         | Identifies the account associated with workflow execution         |
| `--password-stdin`     | Supplies authentication credentials through standard input        |
| `ghcr.io`              | Identifies GitHub Container Registry                              |

Using `--password-stdin` avoids placing the token directly in the Docker command-line arguments.

This reduces unnecessary credential exposure through command histories and process arguments.

#### **Authentication considerations**

The workflow does not require a separately maintained personal access token for GHCR publication.

The `GITHUB_TOKEN` is temporary and its capabilities are governed by the workflow's permission configuration.

The relevant permission for publishing container images is:

```yaml
packages: write
```

The authentication credentials used for GHCR are distinct from the AWS credentials obtained through OIDC during subsequent jobs.

### **5.1.7 Container image publication**

```yaml
      - name: Push image
        run: docker push "$IMAGE"
```

The successfully assessed image is published to GHCR using its unique build identifier.

At this stage, the artifact has been constructed and vulnerability-scanned, but it has not yet undergone the subsequent signing, attestation, or cryptographic verification stages.

| Artifact property              | Status after publication |
| ------------------------------ | ------------------------ |
| Container successfully built   | Yes                      |
| Hardened smoke test passed     | Yes                      |
| Vulnerability policy satisfied | Yes                      |
| Published to GHCR              | Yes                      |
| Cryptographically signed       | Not yet                  |
| Build provenance generated     | Not yet                  |
| Verified for AWS publication   | Not yet                  |
| Deployed to production         | No                       |

Publishing an image to GHCR does not automatically establish that the artifact is trusted for production deployment.

That determination is made through the subsequent signing and verification jobs.

### **5.1.8 Immutable image digest resolution**

This is one of the most important sections of the entire pipeline.

```yaml
      - name: Resolve immutable image digest
        id: image
        shell: bash
        run: |
          set -euo pipefail

          IMAGE_REF=$(docker inspect \
            --format='{{index .RepoDigests 0}}' "$IMAGE")

          IMAGE_REPO="${IMAGE_REF%@*}"

          DIGEST="${IMAGE_REF##*@}"

          test -n "$IMAGE_REPO"
          [[ "$DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]]

          echo "image-repo=$IMAGE_REPO" >> "$GITHUB_OUTPUT"
          echo "digest=$DIGEST" >> "$GITHUB_OUTPUT"

          echo "IMAGE_REF=$IMAGE_REF" >> "$GITHUB_ENV"

          echo "Image reference: $IMAGE_REF"

          echo "build-tag=${IMAGE##*:}" >> "$GITHUB_OUTPUT"
```

After publication, Docker provides repository digest information associated with the image.

The workflow retrieves this information and separates it into independently reusable identifiers.

#### **Image tags versus image digests**

| Identifier        | Function                                                            |
| ----------------- | ------------------------------------------------------------------- |
| Image tag         | Human-readable reference assigned to an image                       |
| Repository digest | Content-addressed identifier for a registry manifest or image index |
| Docker image ID   | Identifier derived from the image configuration                     |
| Git commit SHA    | Identifier for the application source revision                      |

### **Understanding artifact identity** 

**A name assigned to an artifact**

|Description|Label|Reference|
|--|--|--|
|**Tag-based reference**|ghcr.io/owner/securenotes|:commit123-run456-1


**Identifies specific manifest content**

|Description|Label|Reference|
|--|--|--|
**Digest-based reference**|ghcr.io/owner/securenotes|@sha256:a8f4c92b… 

A tag provides a convenient method of identifying an artifact, but a tag can generally be reassigned unless registry-level immutability controls prevent it.

A digest identifies particular content. Modifying the referenced manifest produces a different digest.

Consequently, signing and verification are performed against digest-based references rather than relying exclusively on image tags.

#### **Bash parameter expansion**

The digest resolution step uses Bash parameter expansion to extract values from the complete reference.

### **Bash parameter expansion demonstration**

Illustrative parameter expansion. The abbreviated digest is not a valid complete SHA-256 digest.

- `IMAGE_REF=ghcr.io/owner/securenotes@sha256:abcdef123456`

- `${IMAGE_REF%@*}` 
    - Repository: remove the shortest trailing @ suffix
    - `ghcr.io/owner/securenotes`

- `${IMAGE_REF##*@}` 
    - Digest: remove the longest prefix ending in @
    - `sha256:abcdef123456`

- `IMAGE=ghcr.io/owner/securenotes:commit123-run456-1`
 
- `${IMAGE##*:}`
    - Build tag: remove the longest prefix ending in a colon
    - `commit123-run456-1`



| Expression                 | Purpose                            |
| -------------------------- | ---------------------------------- |
| `docker inspect`           | Retrieve image metadata            |
| `{{index .RepoDigests 0}}` | Select the first repository digest |
| `${IMAGE_REF%@*}`         | Extract the repository name        |
| `${IMAGE_REF##*@}`        | Extract the digest                 |
| `${IMAGE##*:}`            | Extract the unique build tag       |

#### **Digest validation**

```shell
test -n "$IMAGE_REPO"
[[ "$DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]]
```

These commands establish that:

- The repository identifier is not empty.
- The digest begins with `sha256:`.
- The digest contains exactly 64 lowercase hexadecimal characters.

Failure of either validation command causes the step to fail under the configured Bash error-handling behavior.

This prevents malformed artifact references from being propagated to subsequent jobs.

Format validation alone does not establish artifact authenticity. Cryptographic verification is performed later.

### **5.1.9 Job outputs and artifact traceability**

The digest resolution step publishes three outputs through `$GITHUB_OUTPUT`.

```shell
echo "image-repo=$IMAGE_REPO" >> "$GITHUB_OUTPUT"
echo "digest=$DIGEST" >> "$GITHUB_OUTPUT"
echo "build-tag=${IMAGE##*:}" >> "$GITHUB_OUTPUT"
```

These step outputs are mapped to job outputs:

```shell
    outputs:
      image-repo: ${{ steps.image.outputs.image-repo }}
      digest: ${{ steps.image.outputs.digest }}
      build-tag: ${{ steps.image.outputs.build-tag }}
```

This allows subsequent jobs to reference the exact artifact produced by the initial build. 

<img src="../images/build-scan-publish-job-outputs.svg" alt="Container.yml - build, scan, publish - job outputs"  style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">

#### **GitHub Actions output mechanisms**

| Mechanism        | Scope                                                                     |
| ---------------- | ------------------------------------------------------------------------- |
| `$GITHUB_ENV`    | Makes environment variables available to subsequent steps in the same job |
| `$GITHUB_OUTPUT` | Defines outputs associated with the current step                          |
| Job `outputs`    | Exposes selected values to dependent jobs                                 |
| `needs` context  | Retrieves outputs from prerequisite jobs                                  |

This establishes a traceable artifact identity across independently executed jobs without requiring shared local filesystem state.

### **5.1.10 Registry credential cleanup**

```yaml
      - name: Remove GHCR credentials
        if: always()
        run: docker logout ghcr.io
```

Docker authentication can result in credentials being stored in the Docker configuration file during workflow execution.

Although GitHub-hosted runners are temporary environments, explicitly removing credentials reduces the period during which those credentials remain available.

The `always()` condition ensures that cleanup is attempted even when an earlier workflow step fails.

#### **Security improvement history**

This cleanup mechanism was introduced after reviewing Docker's warning regarding registry credential storage.

| Evidence                                            | Reference                                                                                                                                |
| --------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Explicit registry credential cleanup implementation | [Pull request #45](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/pull/45?utm_source=chatgpt.com)                          |
| Successful deployment with cleanup enabled          | [Workflow run 48515998756](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/actions/runs/48515998756?utm_source=chatgpt.com) |

<img src="../images/build-scan-publish-remove-ghcr-credentials.png" alt="Container.yml - build, scan, publish - remove GHCR credentials"  style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">

Credential cleanup is a defense-in-depth measure. It does not eliminate the temporary presence of credentials during authenticated operations, nor does it guarantee cleanup following abrupt runner termination.

### **5.1.11 Security considerations**

| Security mechanism                | Implementation                                     |
| --------------------------------- | -------------------------------------------------- |
| Controlled source selection       | Production branch restriction                      |
| Container construction validation | Hadolint                                           |
| Runtime security verification     | Hardened smoke test                                |
| Vulnerability transparency        | Trivy JSON report and GitHub summary               |
| Vulnerability enforcement         | Blocking fixable HIGH and CRITICAL vulnerabilities |
| Temporary registry authentication | GitHub Actions token                               |
| Artifact traceability             | Commit SHA, run ID and run attempt                 |
| Immutable artifact identification | SHA-256 repository digest                          |
| Credential exposure reduction     | Standard input authentication and explicit logout  |

### **5.1.12 Limitations and residual risk**

| Limitation                            | Implication                                                                     |
| ------------------------------------- | ------------------------------------------------------------------------------- |
| Mutable base image tag                | Rebuilding identical source may produce different images                        |
| Unpinned application dependencies     | Dependency versions may differ between executions                               |
| Unpinned Hadolint image               | Static analysis behavior may change                                             |
| Unfixed vulnerabilities               | Certain HIGH and CRITICAL findings remain nonblocking                           |
| Temporary registry credential storage | Credentials remain available during authenticated operations                    |
| Excess build-job permissions          | OIDC and attestation permissions are declared but not directly used by this job |
| First repository digest selection     | Assumes the first recorded digest corresponds to the intended registry artifact |
| No production container SBOM          | Complete software component inventory is not yet retained for each release      |
| Publication before signing            | An unsigned candidate temporarily exists in GHCR                                |

The final limitation is mitigated by requiring successful signing and verification before the image is transferred to AWS and deployed.

### **5.1.13 NIST SSDF alignment**

| Practice | Application                                                              |
| -------- | ------------------------------------------------------------------------ |
| PO.3     | Maintain secure build and publication toolchains                         |
| PO.4     | Enforce defined security assessment criteria                             |
| PS.1     | Protect software artifacts and publication credentials                   |
| PS.2     | Establish digest-based release identification for integrity verification |
| PS.3     | Preserve release-related artifacts and security evidence                 |
| PW\.6    | Configure secure software construction processes                         |
| PW\.8    | Validate executable container behavior                                   |
| RV.1     | Identify container vulnerabilities                                       |
| RV.2     | Prioritize vulnerabilities and enforce remediation criteria              |
 
## **5.2 Container Signing and Build Provenance (**`sign-attest`**)**

#### **Objective**

Establish the cryptographic identity and build provenance of the published SecureNotes container image before permitting its promotion into the AWS production environment.

The job implements two complementary software supply chain security mechanisms:

| Mechanism          | Technology                   | Purpose                                                                  |
| ------------------ | ---------------------------- | ------------------------------------------------------------------------ |
| Digital signature  | Cosign and Sigstore          | Establish artifact authenticity and integrity                            |
| Build provenance   | GitHub Artifact Attestations | Establish information about the artifact's build origin                  |
| Federated identity | GitHub OIDC                  | Establish workflow identity without maintaining a persistent signing key |

A digital signature and a provenance attestation are related but distinct security mechanisms.

### **5.2.1 Execution architecture**

Both signing and attestation target the same container artifact identified by its repository digest. 

<img src="../images/5.2.1-execution-path.svg" alt="Container.yml - verify - execution path"  style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">

### **5.2.2 Job configuration**

```yaml
  sign-attest:
    needs: build-scan-publish
    runs-on: ubuntu-latest

    permissions:
      contents: read
      packages: write
      id-token: write
      attestations: write

    env:
      IMAGE_REF: ${{ needs.build-scan-publish.outputs.image-repo }}@${{ needs.build-scan-publish.outputs.digest }}
```

| Configuration               | Purpose                                                           |
| --------------------------- | ----------------------------------------------------------------- |
| `needs: build-scan-publish` | Requires successful artifact construction and security assessment |
| `contents: read`            | Permits repository read access                                    |
| `packages: write`           | Permits publication of associated registry artifacts              |
| `id-token: write`           | Permits requests for OIDC identity tokens                         |
| `attestations: write`       | Permits creation of artifact attestations                         |
| `IMAGE_REF`                 | Identifies the exact artifact to sign and attest                  |

The image is not rebuilt in this job. Instead, the workflow consumes the immutable artifact reference established by the preceding build job.

### **5.2.3 Registry authentication and Cosign installation**

```yaml
      - name: Authenticate to GHCR
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          printf '%s' "${GH_TOKEN}" | docker login ghcr.io \
            -u "${GITHUB_ACTOR}" \
            --password-stdin

      - name: Install Cosign
        uses: sigstore/cosign-installer@881c63bd87e38389154debd8331404ce7ca8a3ab
```

Registry authentication permits Cosign and the attestation action to publish cryptographic evidence associated with the existing container image.

Cosign is part of the Sigstore project, which provides software signing and verification capabilities without requiring developers to maintain persistent signing keys.

| Sigstore component | Responsibility                                                |
| ------------------ | ------------------------------------------------------------- |
| Cosign             | Signs and verifies software artifacts                         |
| Fulcio             | Issues short-lived code-signing certificates                  |
| Rekor              | Maintains a cryptographically verifiable transparency log     |
| OIDC provider      | Establishes the identity of the signing entity                |
| TUF                | Supports secure distribution of trusted verification material |

Together, these components support identity-based software signing and independently verifiable evidence of [signing activity.](https://docs.sigstore.dev/cosign/signing/overview/)  

### **5.2.4 GitHub OIDC availability validation**

```yaml
      - name: Check GitHub OIDC availability
        shell: bash
        run: |
          if [[ -z "${ACTIONS_ID_TOKEN_REQUEST_URL:-}" ||
                -z "${ACTIONS_ID_TOKEN_REQUEST_TOKEN:-}" ]]; then
            echo "::error::GitHub Actions OIDC is unavailable"
            exit 1
          fi
          echo "GitHub OIDC is available"
```

Before attempting to sign the artifact, the workflow checks whether the necessary GitHub OIDC request mechanisms are available.

| Environment variable             | Responsibility                                              |
| -------------------------------- | ----------------------------------------------------------- |
| `ACTIONS_ID_TOKEN_REQUEST_URL`   | Endpoint used to request an OIDC identity token             |
| `ACTIONS_ID_TOKEN_REQUEST_TOKEN` | Authorization credential used to request the identity token |

The Bash expression:

```shell
"${ACTIONS_ID_TOKEN_REQUEST_URL:-}"
```

provides an empty string when the variable is unset or empty.

The `-z` operator evaluates whether the resulting string has zero length.

If either required environment variable is unavailable, the workflow terminates the step with exit code 1.

This provides an early diagnostic check rather than allowing signing to fail later with a potentially less informative error.

**Security consideration:** The workflow checks the presence of the credentials without printing their values. This check does not independently validate the identity token or establish successful authentication.

### **5.2.5 Keyless signing architecture**

Traditional software signing requires an organization to generate, distribute, protect, rotate, and potentially revoke persistent cryptographic keys.

SecureNotes instead uses identity-based signing through GitHub Actions and Sigstore.

<img src="../images/5.2.5-keyless-signing-arch.svg" alt="Container.yml - verify - keyless signing"  style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">

Conceptual representation of Sigstore keyless signing. Registry evidence and transparency information support subsequent independent verification.

The ephemeral private key is used during signing without requiring a persistent private signing key to be stored in GitHub Secrets.

Fulcio associates the temporary public key with the authenticated identity through a short-lived certificate. [Rekor provides independently verifiable transparency evidence.](https://docs.sigstore.dev/about/security/)  


#### **Traditional signing versus keyless signing**

| Characteristic            | Traditional signing                     | Keyless signing               |
| ------------------------- | --------------------------------------- | ----------------------------- |
| Private key lifetime      | Typically persistent                    | Ephemeral                     |
| Key storage               | Requires protected storage              | Temporary                     |
| Identity association      | Managed through key ownership and trust | OIDC identity and certificate |
| Signing key rotation      | Requires management                     | Fresh ephemeral key           |
| Transparency logging      | Depends on implementation               | Integrated through Sigstore   |
| Persistent signing secret | Often required                          | Not required                  |

The term *keyless* does not mean that cryptographic keys are absent. It means that developers do not need to maintain long-lived signing keys.

### **5.2.6 Container signing by digest**

```yaml
      - name: Sign image by digest
        run: cosign sign --yes "$IMAGE_REF"
```

| Argument      | Purpose                                                           |
| ------------- | ----------------------------------------------------------------- |
| `cosign sign` | Generate a cryptographic artifact signature                       |
| `--yes`       | Automatically confirm interactive prompts                         |
| `$IMAGE_REF`  | Identify the exact container artifact using its repository digest |

Using a digest-based reference binds the signature to specific artifact content rather than a potentially mutable image tag.

The signed artifact can subsequently be evaluated against an expected signing identity and trusted certificate issuer.

#### **Security guarantees and boundaries**

| Question                                                 | Does signing establish this? |
| -------------------------------------------------------- | ---------------------------- |
| Does the artifact match the signed digest?               | Yes, when verified           |
| Can the signature be associated with a signing identity? | Yes, when verified           |
| Has the artifact been modified since signing?            | Modification can be detected |
| Is the application free of vulnerabilities?              | No                           |
| Was the application correctly designed?                  | No                           |
| Did every security assessment execute correctly?         | Not independently            |

Digital signing establishes authenticity and integrity relative to the trusted signing identity. It does not establish that the signed software is inherently secure.

### **5.2.7 Build provenance attestation**

```yaml
      - name: Attest build provenance
        uses: actions/attest-build-provenance@4d101475d8b20a2381f78447822ac1eab6504dd8
        with:
          subject-name: ${{ needs.build-scan-publish.outputs.image-repo }}
          subject-digest: ${{ needs.build-scan-publish.outputs.digest }}
          push-to-registry: true
```

A provenance attestation is a cryptographically signed statement describing the origin of a software artifact.

The [GitHub attestation mechanism](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) associates workflow and source information with the artifact's digest. This information can include repository identity, commit SHA, workflow identity, and the triggering event.


| Configuration                         | Purpose                                                             |
| ------------------------------------- | ------------------------------------------------------------------- |
| `actions/attest-build-provenance@SHA` | Executes a commit-pinned provenance generation action               |
| `subject-name`                        | Identifies the container repository                                 |
| `subject-digest`                      | Identifies the exact artifact being attested                        |
| `push-to-registry: true`              | Publishes associated attestation evidence to the container registry |

The signature and provenance attestation both reference the same artifact digest, maintaining a consistent chain of artifact identity.

#### **Conceptual attestation structure**

The following is a simplified illustration of an in-toto statement containing a SLSA build provenance predicate.

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "ghcr.io/gloomy-penguin-kim/devsecops-secure-notes",
      "digest": {
        "sha256": "<artifact-digest>"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "...": "Build definition and source information"
    },
    "runDetails": {
      "...": "Workflow execution information"
    }
  }
}
```

This example is conceptual rather than an extracted attestation from a particular SecureNotes release.

### **5.2.8 Signature, provenance and SBOM relationships**

![Signature vs Provenance vs SBOM](../images/5.2.8%20-%20signature,%20provenance,%20and%20SBOM.png)


| Security artifact        | Question addressed                                               |
| ------------------------ | ---------------------------------------------------------------- |
| Digital signature        | Who signed the artifact, and does its content match?             |
| Build provenance         | Which source and build process are associated with the artifact? |
| SBOM                     | Which software components are included?                          |
| Vulnerability report     | Which known vulnerabilities were detected?                       |
| Integration test results | Does the deployed application behave as expected?                |

These mechanisms are complementary rather than interchangeable.

A mature software supply chain security process combines artifact identity, integrity, provenance, component visibility, vulnerability analysis, and functional verification.

### **5.2.9 Registry credential cleanup**

```yaml
      - name: Remove GHCR credentials
        if: always()
        run: docker logout ghcr.io
```

As in the preceding build job, registry credentials are explicitly removed after authenticated operations.

The cleanup step reduces unnecessary credential persistence within the execution environment and is attempted regardless of preceding step outcomes.

### **5.2.10 Security considerations**

| Security mechanism                | Implementation                            |
| --------------------------------- | ----------------------------------------- |
| Immutable artifact identification | Digest-based image reference              |
| Federated identity                | GitHub OIDC                               |
| Signing key exposure reduction    | Ephemeral signing keys                    |
| Certificate-based identity        | Sigstore Fulcio                           |
| Signing transparency              | Sigstore Rekor                            |
| Artifact authenticity             | Cosign signature                          |
| Build traceability                | GitHub build provenance attestation       |
| Third-party action integrity      | Commit-pinned GitHub Actions              |
| Credential cleanup                | Explicit Docker logout                    |
| Separation of duties              | Independent signing and verification jobs |

The workflow does not directly deploy an artifact simply because signing has completed successfully.

The subsequent `verify` job independently evaluates the generated cryptographic evidence before permitting publication to Amazon ECR.

### **5.2.11 Limitations and residual risk**

| Limitation                            | Implication                                                                                     |
| ------------------------------------- | ----------------------------------------------------------------------------------------------- |
| OIDC identity compromise              | A compromised authorized workflow could potentially sign malicious artifacts                    |
| External trust dependencies           | Signing depends on GitHub and Sigstore infrastructure                                           |
| Authorized malicious builds           | Authenticity does not guarantee benign software                                                 |
| Installer versus tool version pinning | Pinning the Cosign installer action does not explicitly document the installed Cosign version   |
| Separate build and attestation jobs   | Attestation relies on the artifact digest provided by the preceding build job                   |
| No release SBOM attestation           | Build provenance does not establish a complete component inventory                              |
| No explicit signature evidence export | Cryptographic evidence is not separately archived as workflow report artifacts                  |
| Workflow-level enforcement            | The production hosting environment does not independently enforce Cosign signature verification |

The final limitation is particularly important. Signature verification is enforced by the deployment pipeline, rather than by a native admission policy within Lightsail.

Consequently, an authorized deployment outside the pipeline could potentially bypass this verification mechanism.
 
#### External Signing Infrastructure Incident

On December 11, 2026, the Sigstore Rekor transparency log experienced intermittent service failures resulting in HTTP 500 responses during artifact signing.

The SecureNotes deployment workflow correctly failed closed, preventing cryptographic verification, AWS publication, and production deployment from proceeding.

This incident demonstrates both the operational dependency on external signing infrastructure and the effectiveness of the pipeline's security enforcement mechanisms.

Reference: https://status.sigstore.dev/

<img src="../images/error-sign-image-by-digest.png" alt="Container.yml workflow - sign-attest - Rekor service down" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

The [SigStore Status](https://status.sigstore.dev/) page for Rekor provides information: 

<img src="../images/error-sign-image-by-digtest-rekor-error-message.png" alt="Container.yml workflow - sign-attest - Rekor service down" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">


### **5.2.12 NIST SSDF alignment**

| Practice | Application                                                          |
| -------- | -------------------------------------------------------------------- |
| PO.3     | Maintain supporting software supply chain security tools             |
| PO.4     | Establish artifact authenticity and integrity requirements           |
| PS.1     | Protect release artifacts and signing credentials                    |
| PS.2     | Provide mechanisms for verifying software release integrity          |
| PS.3     | Preserve and associate provenance information with software releases |

These controls contribute to NIST SSDF practices without independently establishing complete SSDF or SLSA compliance.

### **5.2.13 Supporting evidence**

**Successful `Check GitHub OIDC availability` step**: 

![Container.yml - sign-attest - github OIDC avail](../images/5.2.13-check-github-oidc-availability.png)

**Successful `Sign image by digest` step**:

![Container.yml - sign-attest - sign image by digest](../images/5.2.13-sign-iimage-by-digest.png)

**Successful `Attest build provenance` step**: 

![Container.yml - sign-attest - attest, build, provenance](../images/5.2.13-attest-build-provenance.png)

**GitHub artifact attestation details**: 

![Container.yml - sign-attest - summary heading](../images/5.2.13-attest-details-summary.png)

![Container.yml -sign-attest - details](../images/5.2.13-attest-details.png)

#### **Technical references**

- [Sigstore: Keyless signing overview](https://docs.sigstore.dev/cosign/signing/overview/?utm_source=chatgpt.com)
- [Sigstore: Signing containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/?utm_source=chatgpt.com)
- [GitHub: Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations?utm_source=chatgpt.com)


## **5.3 Cryptographic Verification (**`verify`**)**

#### **Objective**

Independently verify the authenticity, integrity, and build provenance of the published container image before permitting its transfer to Amazon Elastic Container Registry (ECR).

The verification job establishes that generating a signature or attestation is not sufficient by itself. The generated cryptographic evidence must also satisfy explicitly defined trust requirements.

### **5.3.1 Execution architecture**

Simplified verification architecture. Both verification mechanisms must succeed, and registry credential cleanup is attempted before the job completes.

<img src="../images/5.3.1-execution-arch.svg" alt="Containier.yml workflow - verify - execution arch" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

### **5.3.2 Job configuration**

```yaml
  verify:
    needs: [build-scan-publish, sign-attest]

    runs-on: ubuntu-latest

    permissions:
      contents: read
      packages: read
      attestations: read

    env:
      IMAGE_REF: ${{ needs.build-scan-publish.outputs.image-repo }}@${{ needs.build-scan-publish.outputs.digest }}

      GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

| Configuration               | Purpose                                                                   |
| --------------------------- | ------------------------------------------------------------------------- |
| `needs: build-scan-publish` | Provides access to the original artifact identification outputs           |
| `needs: sign-attest`        | Requires successful signing and provenance generation                     |
| `contents: read`            | Permits repository read access                                            |
| `packages: read`            | Permits retrieval of container artifacts and associated registry evidence |
| `attestations: read`        | Permits retrieval of GitHub artifact attestations                         |
| `IMAGE_REF`                 | Identifies the original artifact by its immutable digest                  |
| `GH_TOKEN`                  | Provides authentication for GitHub-related verification operations        |

Unlike the signing job, the verification job receives no package write, attestation write, or OIDC token generation permissions.

This implements separation of duties between the creation of cryptographic evidence and its subsequent verification.

### **5.3.3 Registry authentication**

```yaml
      - name: Log in to GitHub Container Registry
        run: |
          printf '%s' "${GH_TOKEN}" | docker login ghcr.io \
            -u "${GITHUB_ACTOR}" \
            --password-stdin
```

The verification job authenticates to GHCR to retrieve the published container image and its associated cryptographic evidence.

Unlike the preceding build and signing jobs, registry access is restricted to read operations.

This reduces the risk of the verification process modifying the artifact or replacing its associated security evidence.

### **5.3.4 Build provenance verification**

```yaml
      - name: Verify build provenance
        run: |
          gh attestation verify "oci://${IMAGE_REF}" \
            --repo "${GITHUB_REPOSITORY}" \
            --signer-workflow "${GITHUB_REPOSITORY}/.github/workflows/container.yml"
```

GitHub CLI provides functionality for verifying cryptographically signed artifact attestations.

| Argument                | Purpose                                           |
| ----------------------- | ------------------------------------------------- |
| `gh attestation verify` | [Verify artifact attestation evidence](https://cli.github.com/manual/gh_help_reference)  |
| `oci://`                | Identifies an OCI container artifact              |
| `$IMAGE_REF`            | Specifies the exact artifact by repository digest |
| `--repo`                | Establishes the expected source repository        |
| `--signer-workflow`     | Establishes the expected signing workflow         |

The verification policy requires provenance associated with the SecureNotes repository and its designated container deployment workflow.



#### **Expected provenance identity**

| Property         | Expected value                          |
| ---------------- | --------------------------------------- |
| Repository owner | `gloomy-penguin-kim`                    |
| Repository       | `devsecops-secure-notes`                |
| Signing workflow | `.github/workflows/container.yml`       |
| Predicate type   | SLSA build provenance v1 (CLI default)  |
| Subject digest   | Digest produced by `build-scan-publish` |

This prevents the workflow from simply accepting an arbitrary valid attestation associated with an artifact.

The attestation must satisfy the configured provenance verification policy.

### **5.3.5 Cosign signature verification**

```yaml
      - name: Install Cosign
        uses: sigstore/cosign-installer@881c63bd87e38389154debd8331404ce7ca8a3ab

      - name: Verify Cosign signature
        run: |
          cosign verify "$IMAGE_REF" \
            --certificate-identity "https://github.com/${GITHUB_REPOSITORY}/.github/workflows/container.yml@${GITHUB_REF}" \
            --certificate-oidc-issuer "https://token.actions.githubusercontent.com"
```

Cosign independently verifies the container signature and evaluates the certificate against the expected identity and OIDC issuer.

| Argument                    | Purpose                                           |
| --------------------------- | ------------------------------------------------- |
| `cosign verify`             | Perform cryptographic signature verification      |
| `$IMAGE_REF`                | Identify the exact signed artifact                |
| `--certificate-identity`    | Require the expected signing certificate identity |
| `--certificate-oidc-issuer` | Require the expected identity provider            |

[Identity-based verification](https://docs.sigstore.dev/cosign/verifying/verify/) allows the workflow to establish trust without distributing or maintaining a persistent public signing key specific to SecureNotes.

### **5.3.6 Certificate identity construction**

The expected certificate identity is constructed dynamically using GitHub Actions environment variables.

```yaml
"https://github.com/${GITHUB_REPOSITORY}/.github/workflows/container.yml@${GITHUB_REF}"
```

For the current production workflow, this resolves to:

```yaml
https://github.com/gloomy-penguin-kim/devsecops-secure-notes/.github/workflows/container.yml@refs/heads/main
```

**Components of the trusted signing identity**
|Description|Purpose|Section|
|--|--|--|
|**Base URL**|[https://github.com/](https://github.com)
|**Repository identity**|Which repository is trusted?|gloomy-penguin-kim/devsecops-secure-notes
|**Workflow identity**|Which workflow is authorized to sign?|/.github/workflows/container.yml
|**Git reference**|Which branch is authorized?|@refs/heads/main
 
The expected OIDC issuer is independently established as:

```text
https://token.actions.githubusercontent.com
```

The certificate identity and issuer requirements work together to establish the expected signing context.

### **5.3.7 Trust policy enforcement**

A cryptographically valid signature is not necessarily a trusted signature.

For example, an unrelated GitHub repository could generate a valid Sigstore signature. However, that signature would not satisfy the expected SecureNotes certificate identity.

The verification process establishes artifact trust through a combination of cryptographic validation, identity verification, and provenance assessment.

All required verification conditions must be satisfied before the artifact becomes eligible for publication to Amazon ECR.

| Verification condition | Expected result               | Security objective         | Failure consequence |
| ---------------------- | ----------------------------- | -------------------------- | ------------------- |
| Artifact digest        | Matches signed subject        | Integrity                  | Reject artifact     |
| Digital signature      | Cryptographically valid       | Authenticity               | Reject artifact     |
| Certificate identity   | Expected SecureNotes workflow | Identity verification      | Reject artifact     |
| Signing branch         | `refs/heads/main`             | Source authorization       | Reject artifact     |
| OIDC issuer            | GitHub Actions                | Identity provider trust    | Reject artifact     |
| Provenance repository  | SecureNotes repository        | Source traceability        | Reject artifact     |
| Provenance workflow    | `container.yml`               | Build process traceability | Reject artifact     |

The combined verification policy can be represented using Boolean logic:

$$
T = D \land S \land I \land B \land O \land P
$$

| Variable | Meaning                                |
| -------- | -------------------------------------- |
| \(T\)  | Artifact satisfies the trust policy    |
| \(D\)  | Artifact digest matches                |
| \(S\)  | Cryptographic signature is valid       |
| \(I\)  | Signing identity matches               |
| \(B\)  | Signing branch matches                 |
| \(O\)  | OIDC issuer matches                    |
| \(P\)  | Build provenance verification succeeds |

If any required condition evaluates to false, the artifact fails the combined verification policy.

This implements a conjunctive trust model in which no individual successful verification can compensate for another failed verification.

**A valid signature is necessary, but not sufficient, to establish artifact trust.**


| Scenario                                              | Verification decision                             |
| ----------------------------------------------------- | ------------------------------------------------- |
| Valid signature from the expected workflow and branch | Accepted if all other checks pass                 |
| Valid signature from another repository               | Rejected                                          |
| Valid signature from another workflow                 | Rejected                                          |
| Valid signature from another branch                   | Rejected                                          |
| Unexpected certificate issuer                         | Rejected                                          |
| Modified artifact content                             | Rejected if presented with the original signature |
| Failed provenance verification                        | Rejected                                          |

### **5.3.8 Complementary verification mechanisms**

Although GitHub artifact attestation verification and Cosign signature verification overlap in their cryptographic responsibilities, they evaluate distinct evidence.

| Verification property                          | GitHub attestation | Cosign signature |
| ---------------------------------------------- | ------------------ | ---------------- |
| Artifact digest binding                        | ✓                  | ✓                |
| Cryptographic verification                     | ✓                  | ✓                |
| Expected repository identity                   | ✓                  | ✓                |
| Expected workflow identity                     | ✓                  | ✓                |
| Explicit branch restriction in current command |                    | ✓                |
| Build provenance predicate                     | ✓                  |                  |
| Explicit certificate OIDC issuer argument      |                    | ✓                |

Using both verification mechanisms establishes complementary software supply chain security controls.

Neither mechanism independently establishes that the application is free of vulnerabilities or that every preceding security assessment was implemented correctly.

### **5.3.9 Downstream enforcement**

The subsequent `publish-ecr` job declares the verification job as a required dependency:

```yaml
  publish-ecr:
    needs: [build-scan-publish, sign-attest, verify]
    if: github.ref == 'refs/heads/main'
```

Consequently, unsuccessful verification prevents the normal publication and deployment sequence from proceeding.  Below is failure propagation through the deployment pipeline.

|Step|Pass/Fail|
|--|--|
|**Container construction and scanning**|Success|
|**Signing and attestation**|Successs|
|**Cryptographic verification**|**Failure**|
|Amazon ECR publication|Skipped|
|Lightsail deployment|Skipped|
|Production integration testing|Skipped| 

Cryptographic verification therefore functions as an enforceable software supply chain security gate rather than simply providing informational evidence.

### **5.3.10 Registry credential cleanup**

```yaml
      - name: Remove GHCR credentials
        if: always()
        run: docker logout ghcr.io
```

Registry authentication credentials are explicitly removed following verification.

Cleanup is attempted even if provenance or signature verification fails.

This maintains consistency with the credential-handling controls implemented in the preceding build and signing jobs.

### **5.3.11 Security considerations**

| Security mechanism               | Implementation                                            |
| -------------------------------- | --------------------------------------------------------- |
| Independent verification         | Separate GitHub Actions job                               |
| Least privilege                  | Read-only repository, package and attestation permissions |
| Immutable artifact identity      | SHA-256 repository digest                                 |
| Build provenance validation      | GitHub CLI                                                |
| Repository trust restriction     | `--repo`                                                  |
| Workflow trust restriction       | `--signer-workflow`                                       |
| Certificate identity restriction | `--certificate-identity`                                  |
| Identity provider restriction    | `--certificate-oidc-issuer`                               |
| Production branch restriction    | Certificate identity containing `refs/heads/main`         |
| Deployment enforcement           | Required downstream job dependency                        |
| Credential cleanup               | Explicit Docker logout                                    |

### **5.3.12 Limitations and residual risk**

| Limitation                                    | Implication                                                                                            |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| GitHub CLI version not explicitly pinned      | Verification behavior may change with runner updates                                                   |
| Cosign version not explicitly specified       | Installer defaults determine the installed version                                                     |
| External trust infrastructure                 | Verification depends on trusted GitHub and Sigstore infrastructure                                     |
| No explicit provenance source-ref argument    | Branch identity is enforced through Cosign rather than independently by the provenance command         |
| No explicit provenance source-digest argument | Provenance verification does not independently require the current source commit                       |
| No dedicated verification report artifact     | Verification results are primarily retained through execution logs                                     |
| No automated negative verification tests      | Rejection of intentionally invalid signatures is not demonstrated by this workflow                     |
| Trusted workflow compromise                   | Malicious artifacts produced by an authorized compromised workflow could satisfy identity requirements |
| No production admission controller            | External deployments may bypass pipeline verification                                                  |

### **An interesting discovery for our hardening pass**

While checking the GitHub CLI documentation for this section, I also found a security advisory published on September 30, 2026.

GitHub CLI versions 2.51.0 through 2.101.0 could incorrectly accept workflow identities that began with the expected workflow path. [The issue was patched in version 2.102.0.](https://github.com/cli/cli/security/advisories/GHSA-wjmr-j3rp-mh2g?)

This directly relates to our use of `--signer-workflow`.

We should add the following to our remediation backlog:

| Proposed improvement                                                  | Effort    |
| --------------------------------------------------------------------- | --------- |
| Verify the installed GitHub CLI version and require a patched release | Very easy |
| Explicitly specify the provenance source branch                       | Very easy |
| Explicitly require the provenance source commit                       | Very easy |
| Pin the Cosign executable version                                     | Easy      |
| Retain JSON verification evidence                                     | Easy      |

For example, we could strengthen our existing provenance verification command:

```yaml
      - name: Verify build provenance
        run: |
          gh attestation verify "oci://${IMAGE_REF}" \
            --repo "${GITHUB_REPOSITORY}" \
            --signer-workflow "${GITHUB_REPOSITORY}/.github/workflows/container.yml" \
            --source-ref "${GITHUB_REF}" \
            --source-digest "${GITHUB_SHA}" \
            --deny-self-hosted-runners
```

These additional arguments are supported by the [GitHub CLI](https://cli.github.com/manual/gh_help_reference?utm_source=chatgpt.com).


**This is a proposed modification, not the current implementation.** We haven't established that our runner uses an affected GitHub CLI version, and we haven't tested the expanded verification command yet.

### **5.3.13 NIST SSDF alignment**

| Practice | Application                                               |
| -------- | --------------------------------------------------------- |
| PO.3     | Maintain supporting artifact verification tools           |
| PO.4     | Define and enforce artifact trust requirements            |
| PS.1     | Protect software artifacts from unauthorized modification |
| PS.2     | Provide mechanisms for verifying release integrity        |
| PS.3     | Associate release artifacts with provenance evidence      |

These mappings demonstrate contributions toward SSDF practices rather than complete compliance.

### **5.3.14 Supporting evidence**

![Container.yml - verify - build provernance, verify cosign sig](../images/5.3.14-verify-build-provernance-verify-cosign-sig.png)

#### **Technical references**

- [GitHub CLI: Attestation verification](https://cli.github.com/manual/gh_attestation_verify?utm_source=chatgpt.com)
- [Sigstore: Verifying signatures](https://docs.sigstore.dev/cosign/verifying/verify/?utm_source=chatgpt.com)
- [Sigstore: OIDC verification cheat sheet](https://docs.sigstore.dev/quickstart/verification-cheat-sheet/?utm_source=chatgpt.com)
- [GitHub CLI security advisory GHSA-wjmr-j3rp-mh2g](https://github.com/cli/cli/security/advisories/GHSA-wjmr-j3rp-mh2g?utm_source=chatgpt.com)
 

Welcome back! Let's pick up where we left off. I've retrieved the current `publish-ecr` job from GitHub.

This section is particularly interesting because it connects our GitHub software supply chain to AWS infrastructure. It also contains the image identity protection mechanism that we developed during the rollback experiment.

## **5.4 Amazon ECR Publication (**`publish-ecr`**)**

#### **Objective**

Transfer the successfully verified SecureNotes container image from GitHub Container Registry (GHCR) to Amazon Elastic Container Registry (ECR) without rebuilding or intentionally modifying the application image.

The job establishes authenticated access to AWS, prevents conflicting image publication, and generates the artifact references required for production deployment.

### **5.4.1 Execution architecture**

Successful ECR publication paths. Unexpected lookup errors and image identity mismatches terminate the job.

<img src="../images/5.4.1-execution-path.svg" alt="Container.yml workflow - publish-ecr - normal execution path" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:500px"> 

### **5.4.2 Job configuration**

```yaml
  publish-ecr:
    needs: [build-scan-publish, sign-attest, verify]
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest

    outputs:
      image-ref: ${{ steps.publish-ecr.outputs.image-ref }}
      image-tag: ${{ steps.publish-ecr.outputs.image-tag }}

    permissions:
      contents: read
      packages: read
      id-token: write

    env:
      AWS_REGION: us-east-1
      ECR_REPOSITORY: securenotes
      GHCR_IMAGE: ${{ needs.build-scan-publish.outputs.image-repo }}@${{ needs.build-scan-publish.outputs.digest }}
      BUILD_TAG: ${{ needs.build-scan-publish.outputs.build-tag }}
```

| Configuration     | Purpose                                                         |
| ----------------- | --------------------------------------------------------------- |
| `needs`           | Requires successful construction, signing and verification      |
| `if`              | Restricts publication to the production branch                  |
| `contents: read`  | Provides repository read access                                 |
| `packages: read`  | Permits retrieval of the verified GHCR image                    |
| `id-token: write` | Permits OIDC authentication to AWS                              |
| `AWS_REGION`      | Identifies the target AWS region                                |
| `ECR_REPOSITORY`  | Identifies the destination container repository                 |
| `GHCR_IMAGE`      | Identifies the verified source image by digest                  |
| `BUILD_TAG`       | Preserves the unique identifier established during construction |
| `outputs`         | Exposes ECR artifact references to subsequent jobs              |

Unlike the signing job, this job does not require permission to modify GHCR packages or create artifact attestations.

Its responsibility is the controlled transfer of an existing, verified software artifact.

### **5.4.3 Retrieve the verified container image**

```yaml
      - name: Authenticate to GHCR
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          printf '%s' "$GH_TOKEN" |
            docker login ghcr.io \
              -u "$GITHUB_ACTOR" \
              --password-stdin

      - name: Pull verified GHCR image
        run: docker pull "${GHCR_IMAGE}"
```

The source image is retrieved using the immutable digest established during `build-scan-publish` and evaluated during `verify`.

The job does not execute another `docker build` command.

This is an important software supply chain security decision. Rebuilding the application after cryptographic verification would produce an artifact that had not necessarily undergone the preceding assessments.

The existing image is instead downloaded for transfer into the AWS container registry.

### **5.4.4 AWS authentication using OpenID Connect**

```yaml
      - name: Configure AWS credentials using OIDC
        uses: aws-actions/configure-aws-credentials@a7f813323b74cca5ad725a7438839cc3654d731d
        with:
          role-to-assume: arn:aws:iam::973750561741:role/github-actions-deploy
          aws-region: us-east-1
```

The workflow uses federated authentication to obtain temporary AWS credentials rather than storing persistent AWS access keys in GitHub Secrets.

[GitHub Actions provides an OIDC identity token, which AWS Security Token Service (STS) evaluates against the configured IAM role trust policy.](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws?)  Successful authentication produces temporary AWS session credentials. 

Federated authentication across the GitHub and AWS trust boundaries.

<img src="../images/5.4.4-aws-auth-with-openid-connect.svg" alt="Container.yml workflow - publish-ecr - AWS Auth with OpenID Connect" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 


#### **IAM trust policy versus permissions policy**

| Policy                 | Responsibility                                               |
| ---------------------- | ------------------------------------------------------------ |
| IAM trust policy       | Determines which identities may assume the role              |
| IAM permissions policy | Determines which AWS operations the assumed role may perform |

The deployment workflow uses the `github-actions-deploy` role, rather than the restricted `github-actions-terraform-plan` role introduced for authenticated infrastructure assessment.

This distinction separates infrastructure planning from production modification.

### **5.4.5 Amazon ECR authentication**

```yaml
      - name: Authenticate to Amazon ECR
        id: ecr-login
        uses: aws-actions/amazon-ecr-login@7290e214a610b32bc0eef81748948b6d466a8783
```

After obtaining AWS credentials, the workflow authenticates the local Docker client to Amazon ECR.

AWS authentication and container registry authentication are separate operations.

| Authentication mechanism | Purpose                               |
| ------------------------ | ------------------------------------- |
| GitHub OIDC              | Establish workflow identity           |
| AWS STS credentials      | Authorize AWS API operations          |
| ECR authorization token  | Authenticate the Docker client to ECR |

[ECR authorization tokens](https://docs.aws.amazon.com/AmazonECR/latest/APIReference/API_GetAuthorizationToken.html) are valid for 12 hours and their access scope is governed by the associated IAM principal's permissions.

The action exposes the authenticated registry address through its step output:

```yaml
ECR_REGISTRY: ${{ steps.ecr-login.outputs.registry }}
```

This allows the workflow to construct the destination image reference dynamically.

### **5.4.6 Destination image identification**

The publication step begins by validating the build tag and constructing the destination image reference.

```yaml
      - name: Publish image to ECR
        id: publish-ecr
        shell: bash
        env:
          ECR_REGISTRY: ${{ steps.ecr-login.outputs.registry }}
        run: |
          set -euo pipefail

          test -n "$BUILD_TAG"

          ECR_IMAGE="${ECR_REGISTRY}/${ECR_REPOSITORY}:${BUILD_TAG}"
```

The unique build tag is preserved during the transfer between registries.

<img src="../images/5.4.6-unique-build-tag.png" alt="Container.yml workflow - normal execution path" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

No application source compilation, dependency resolution, or container reconstruction occurs during this transfer.

### **5.4.7 Existing artifact detection and conditional publication**

This is the most interesting portion of the job.

Rather than unconditionally pushing an image, the workflow first determines whether the destination image tag already exists.

```shell
if aws ecr describe-images \
  --repository-name "$ECR_REPOSITORY" \
  --image-ids "imageTag=${BUILD_TAG}" \
  --region "$AWS_REGION" \
  >/dev/null 2>ecr-error.log; then

  echo "Existing ECR image found. Checking contents..."

  docker pull "$ECR_IMAGE"

  EXPECTED_ID=$(docker image inspect \
    --format '{{.Id}}' "$GHCR_IMAGE")

  ACTUAL_ID=$(docker image inspect \
    --format '{{.Id}}' "$ECR_IMAGE")

  if [[ "$EXPECTED_ID" != "$ACTUAL_ID" ]]; then
    echo "::error::ECR image does not match verified GHCR image"
    exit 1
  fi

  echo "Existing image verified. Skipping push."

elif grep -q 'ImageNotFoundException' ecr-error.log; then
  echo "Image not found. Publishing to ECR..."
  docker tag "$GHCR_IMAGE" "$ECR_IMAGE"
  docker push "$ECR_IMAGE"

else
  echo "::error::ECR lookup failed"
  cat ecr-error.log >&2
  exit 1
fi
```

#### **Publication decision matrix**

| ECR lookup result        | Image comparison | Workflow decision      |
| ------------------------ | ---------------- | ---------------------- |
| Image exists             | Image IDs match  | Reuse existing image   |
| Image exists             | Image IDs differ | Fail the job           |
| Image does not exist     | Not applicable   | Publish verified image |
| Access denied            | Not applicable   | Fail the job           |
| Unexpected AWS API error | Not applicable   | Fail the job           |

The distinction between an absent image and an unsuccessful API request is important.

An authorization failure or AWS service error must not be interpreted as evidence that an image does not exist.

#### **Publication decision architecture** 

<img src="../images/5.4.7-publication-decision-arch.png" alt="Container.yml workflow - publish-ecr - Publication decision architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

This implementation supports conditional, repeatable publication while preventing an existing artifact with conflicting content from being silently accepted.

### **5.4.8 Image identity comparison**

```shell
EXPECTED_ID=$(docker image inspect \
  --format '{{.Id}}' "$GHCR_IMAGE")

ACTUAL_ID=$(docker image inspect \
  --format '{{.Id}}' "$ECR_IMAGE")
```

The workflow compares the Docker image configuration IDs of the verified source image and the existing destination image.

```shell
if [[ "$EXPECTED_ID" != "$ACTUAL_ID" ]]; then
  echo "::error::ECR image does not match verified GHCR image"
  exit 1
fi
```

#### **Image identity decision matrix**

| Property               | Source image                      | Destination image |
| ---------------------- | --------------------------------- | ----------------- |
| Registry               | GHCR                              | Amazon ECR        |
| Retrieval method       | Digest                            | Unique build tag  |
| Image configuration ID | Expected identity                 | Observed identity |
| Acceptance requirement | Both configuration IDs must match |                   |

Docker image IDs and registry manifest digests are distinct identifiers.

Matching image configuration IDs provides evidence that the image configurations and referenced filesystem layer identities correspond. It does not necessarily establish byte-for-byte equality of registry manifests or associated signatures and attestations.

This distinction should be preserved when describing the security guarantees of the cross-registry transfer.

### **5.4.9 ECR image tag immutability**

Amazon ECR was previously configured to use immutable image tags.

With [tag immutability enabled](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-tag-mutability.html), attempts to overwrite an existing protected image tag are rejected by the registry. 

The SecureNotes deployment process therefore combines several complementary artifact protection mechanisms.

| Control                       | Responsibility                                  |
| ----------------------------- | ----------------------------------------------- |
| Unique build tags             | Distinguish independently constructed artifacts |
| ECR tag immutability          | Prevent existing tags from being overwritten    |
| Existing image comparison     | Reject conflicting image content                |
| Digest-based source retrieval | Retrieve the previously verified artifact       |
| Conditional publication       | Avoid unnecessary duplicate publication         |

This provides defense in depth at both the workflow and registry levels.

**Immutable tag setting in AWS ECR Console**:

<img src="../images/5.4.9-immutable.png" alt="Container.yml workflow - publish-ecr - immutable tags" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

### **5.4.10 Resolve the destination image digest**

```shell
ECR_DIGEST=$(aws ecr describe-images \
  --repository-name "${ECR_REPOSITORY}" \
  --image-ids "imageTag=${BUILD_TAG}" \
  --region "${AWS_REGION}" \
  --query 'imageDetails[0].imageDigest' \
  --output text)

if [[ ! "$ECR_DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]]; then
  echo "::error::Invalid ECR image digest: $ECR_DIGEST"
  exit 1
fi

ECR_IMAGE_REF="${ECR_REGISTRY}/${ECR_REPOSITORY}@${ECR_DIGEST}"
```

Following successful publication or reuse, the workflow retrieves the digest recorded by Amazon ECR.

| Argument            | Purpose                                        |
| ------------------- | ---------------------------------------------- |
| `describe-images`   | Retrieve image metadata from ECR               |
| `--repository-name` | Identify the destination repository            |
| `--image-ids`       | Locate the image using its unique build tag    |
| `--query`           | Extract the image digest from the AWS response |
| `--output text`     | Return the digest as plain text                |

The resulting digest is validated against the expected SHA-256 format.

The workflow then constructs an immutable destination image reference.

### **5.4.11 Deployment outputs**

```shell
echo "ECR_IMAGE_REF=${ECR_IMAGE_REF}" >> "${GITHUB_ENV}"

echo "image-ref=${ECR_IMAGE_REF}" >> "${GITHUB_OUTPUT}"

echo "Immutable ECR image: ${ECR_IMAGE_REF}"

echo "image-tag=${ECR_IMAGE}" >> "${GITHUB_OUTPUT}"
```

Two artifact references are exposed to downstream jobs.

| Output      | Reference type                 | Purpose                           |
| ----------- | ------------------------------ | --------------------------------- |
| `image-ref` | Digest-based ECR reference     | Immutable artifact identification |
| `image-tag` | Unique tag-based ECR reference | Production deployment input       |

**An important implementation distinction:** The current `deploy-lightsail` job consumes `image-tag`, rather than `image-ref`.

```shell
ECR_IMAGE: ${{ needs.publish-ecr.outputs.image-tag }}
```

The use of unique tags and ECR tag immutability protects this reference against ordinary tag replacement. However, it would be inaccurate to describe the current Lightsail deployment as directly digest-addressed.

The digest-based reference is generated and retained for artifact traceability.

### **5.4.12 Publication evidence and GitHub Actions summary**

```shell
{
  echo "### AWS ECR Publication"
  echo ""
  echo "Verified GHCR source: \`${GHCR_IMAGE}\`"
  echo ""
  echo "ECR image: \`${ECR_IMAGE}\`"
  echo ""
  echo "ECR digest: \`${ECR_DIGEST}\`"
  echo ""
  echo "ECR image (immutable): \`$ECR_IMAGE_REF\`"
} >> "$GITHUB_STEP_SUMMARY"
```

The workflow generates a structured publication summary associating the verified source artifact with its destination references.

## **AWS ECR Publication**

<img src="../images/5.4.12-aws-ecr-publication.png" alt="Container.yml workflow - publish-ecr - AWS ECR Publication" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

This provides evidence supporting:

- Cross-registry artifact traceability.
- Association between the original build and AWS publication.
- Deployment troubleshooting.
- Investigation of conflicting artifact identities.
- Identification of previously published release artifacts.

### **5.4.13 Credential cleanup**

```yaml
      - name: Remove GHCR credentials
        if: always()
        run: docker logout ghcr.io
```

The workflow explicitly removes GHCR authentication credentials after completing the registry transfer.

The [Amazon ECR login action](https://github.com/aws-actions/amazon-ecr-login/blob/main/action.yml) also provides registry logout through its post-job cleanup mechanism.

The workflow therefore addresses three different credential categories.

| Credential                  | Management mechanism                                  |
| --------------------------- | ----------------------------------------------------- |
| GitHub Actions token        | Temporary job authentication and explicit GHCR logout |
| AWS STS session credentials | Temporary federated credentials                       |
| ECR Docker credentials      | ECR login action and post-job cleanup                 |

These mechanisms reduce persistent credential storage without requiring long-lived AWS access keys.

### **5.4.14 Security considerations**

| Security mechanism                  | Implementation                                         |
| ----------------------------------- | ------------------------------------------------------ |
| Software supply chain enforcement   | Successful verification prerequisite                   |
| Immutable source identification     | GHCR repository digest                                 |
| Federated AWS authentication        | GitHub OIDC and AWS STS                                |
| Credential isolation                | Temporary authentication credentials                   |
| Destination artifact identification | Unique build tag                                       |
| Artifact overwrite protection       | ECR tag immutability                                   |
| Existing image validation           | Docker image ID comparison                             |
| Error classification                | Distinguish absent images from unexpected API failures |
| Repeatable publication              | Conditional publication and artifact reuse             |
| Artifact traceability               | GHCR and ECR references                                |
| Credential cleanup                  | Explicit logout and action cleanup                     |

### **5.4.15 Limitations and residual risk**

| Limitation                               | Implication                                                                                   |
| ---------------------------------------- | --------------------------------------------------------------------------------------------- |
| Shared deployment IAM role               | Registry publication and production modification permissions are not fully separated          |
| Image ID comparison                      | Does not independently establish registry manifest equality                                   |
| No post-push image ID comparison         | Newly published images are not independently pulled back and compared                         |
| No destination signature verification    | Cryptographic verification occurs against the GHCR source artifact                            |
| No signature or attestation transfer     | Ordinary Docker image transfer does not explicitly transfer associated cryptographic evidence |
| Tag-based production deployment          | Relies on unique tags and ECR immutability                                                    |
| Error-message classification             | Image absence is identified through text matching rather than structured exception handling   |
| Repository configuration dependency      | Tag immutability is not independently checked by this job                                     |
| No explicit AWS session duration         | Credential lifetime is determined by action and role configuration                            |
| No dedicated publication report artifact | Publication evidence is primarily retained in workflow logs and summaries                     |

#### **Potential hardening improvements**

I see four particularly worthwhile additions to our growing hardening backlog:

| Improvement                                                                  | Effort    |
| ---------------------------------------------------------------------------- | --------- |
| Verify ECR repository tag immutability before publication                    | Very easy |
| Pull the newly published image and compare its image ID with the GHCR source | Easy      |
| Specify an AWS session duration and workflow-specific session name           | Easy      |
| Separate ECR publication and Lightsail deployment IAM roles                  | Moderate  |

The post-push comparison would extend our existing identity protection mechanism to newly published images, rather than only images that already exist.

### **5.4.16 NIST SSDF alignment**

| Practice | Application                                                               |
| -------- | ------------------------------------------------------------------------- |
| PO.3     | Maintain secure artifact distribution toolchains                          |
| PO.4     | Establish and enforce publication requirements                            |
| PS.1     | Protect software artifacts and publication credentials                    |
| PS.2     | Preserve artifact identity and support integrity verification             |
| PS.3     | Maintain traceability between constructed and published release artifacts |

These mappings represent contributions toward the SSDF practices rather than complete compliance.

### **5.4.17 Supporting evidence**

**AWS IAM deployment role trust policy** - Federated identity restrictions     

<img src="../images/5.4.17-aws-iam-deployment-trust-policy.png" alt="Container.yml workflow - publish-ecr - AWS IAM Deploy Trust Policy" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Successful `Configure AWS credentials using OIDC` step** - Temporary AWS authentication 

<img src="../images/5.4.17-configure-aws-credentials.png" alt="Container.yml workflow - publish-ecr - configure AWS Credentials" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Successful `Publish image to ECR` step** - Controlled artifact publication

<img src="../images/5.4.17-publish-image-to-ecr.png" alt="Container.yml workflow - publish-ecr - publish to ecr" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**ECR repository immutability setting** - Artifact overwrite protection 

<img src="../images/5.4.9-immutable.png" alt="Container.yml workflow - publish-ecr - immutable setting" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**ECR repository image list** - Unique release identifiers 

<img src="../images/5.4.17-ecr-repo-image-list.png" alt="Container.yml workflow - publish-ecr - ECR Repo Image List" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**GitHub Actions publication summary** - Cross-registry artifact traceability

<img src="../images/5.4.17-github-aws-ecr-publish-summary.png" alt="Container.yml workflow - publish-ecr - publish summary in GitHub" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Original image identity mismatch failure** - Rejection of conflicting artifacts

<img src="../images/build-scan-publish-execution-failed-step.png" alt="Container.yml workflow - publish-ecr - something" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

#### **Technical references**

- [GitHub: Configuring OpenID Connect in AWS](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws?utm_source=chatgpt.com)
- [AWS: ECR private registry authentication](https://docs.aws.amazon.com/AmazonECR/latest/userguide/registry_auth.html?utm_source=chatgpt.com)
- [AWS: ECR image tag immutability](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-tag-mutability.html?utm_source=chatgpt.com)
- [AWS: Amazon ECR Login GitHub Action](https://github.com/aws-actions/amazon-ecr-login?utm_source=chatgpt.com)

## **5.6 Production Integration Testing (**`integration-tests`**)**

#### **Objective**

Validate the functionality and security behavior of the deployed SecureNotes application through automated HTTP requests against the production API.

Unlike the earlier Pytest and DAST assessments, production integration testing evaluates the application within its actual hosting environment, including its production database connectivity, authentication mechanisms, and authorization controls.

Successful deployment activation alone does not establish that the application functions correctly.

### **5.6.1 Execution architecture**

Production integration testing provides the final functional and security validation of the normal deployment path.

<img src="../images/5.6.1-integration-tests-execution-arch.svg" alt="Container.yml workflow - integration tests - execution path" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

### **5.6.2 Job configuration**

```yaml
  integration-tests:
    needs: deploy-lightsail
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    timeout-minutes: 10

    permissions:
      contents: read
```

| Configuration             | Purpose                                                           |
| ------------------------- | ----------------------------------------------------------------- |
| `needs: deploy-lightsail` | Requires successful deployment activation and health verification |
| `if`                      | Restricts production testing to the main branch                   |
| `runs-on`                 | Establishes an isolated GitHub-hosted test environment            |
| `timeout-minutes: 10`     | Limits integration test execution time                            |
| `contents: read`          | Restricts repository authorization to read access                 |

The integration testing job does not require AWS credentials, registry authentication, signing permissions, or direct database access.

It interacts with SecureNotes through the same public API exposed to application clients.

### **5.6.3 Integration test environment**

```yaml
      - name: Checkout repository
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          persist-credentials: false

      - name: Set up Python
        uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0
        with:
          python-version: '3.13'

      - name: Install integration test dependencies
        run: python -m pip install pytest requests
```

Unlike the earlier Python regression testing job, production integration testing does not install the complete SecureNotes application dependency set.

Only the external testing dependencies are required.

| Dependency | Responsibility                                  |
| ---------- | ----------------------------------------------- |
| Pytest     | Test execution, assertions and result reporting |
| Requests   | HTTP communication with the production API      |

The `persist-credentials: false` configuration prevents checkout authentication credentials from remaining in the local Git configuration.

### **5.6.4 Production test execution**

```yaml
      - name: Run production integration tests
        env:
          SECURENOTES_BASE_URL: https://securenotes-api.xb8nptj5vmv90.us-east-1.cs.amazonlightsail.com
          INTEGRATION_OWNER_PASSWORD: ${{ secrets.INTEGRATION_OWNER_PASSWORD }}
          INTEGRATION_OTHER_PASSWORD: ${{ secrets.INTEGRATION_OTHER_PASSWORD }}
        run: |
          python -m pytest integration/ -v
```

The test suite receives the production application URL through an environment variable rather than embedding the deployment address within individual test functions.

The current test suite is located in:

```text
integration/conftest.py
integration/test_life_api.py
```

### **5.6.5 Production testing architecture**

<img src="../images/5.6.5-testing-architecture.svg" alt="Container.yml workflow - integration tests - testing arch" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

The integration test client interacts only with the public application API. Database operations are mediated by SecureNotes.

This architecture provides black-box testing of the deployed application without granting the test process direct access to its underlying infrastructure.

### **5.6.6 Test fixtures and temporary account creation**

The integration suite uses Pytest fixtures to establish reusable HTTP communication and authenticated test identities.

#### **API communication fixture**

```python
@pytest.fixturedef api(base_url):    
def send(method, path, **kwargs):        
  return requests.request(            
      method,            
      f"{base_url}{path}",            
      timeout=30,            
      **kwargs
  )
  return send
```

This fixture centralizes HTTP request construction and establishes a 30-second timeout for individual requests.

#### **Fixtures for using existing and temporary test users**

Existing, permenant integration test user account information is arranged below in a dictionary.  The actual values are stored in environment variables and accessed though GitHub Secrets when testing during workflows.  

```python
INTEGRATION_ACCOUNTS = {
    "owner": (
        "integration_owner",
        "INTEGRATION_OWNER_PASSWORD"
    ),
    "other": (
        "integration_other",
        "INTEGRATION_OTHER_PASSWORD"
    )
}
```

The following function is a reusable pytest fixture from `conftest.py` which authenticates a registered user with the endpoing `POST /login` and recieves a JWT as response.  This response is then prepared as an Authorization Bearer token to be used for other requests with SecretNotes.  

```python
@pytest.fixture
def login(api):
    def authenticate(username, password):
        response = api(
            "POST", "/login",
            json={
                "username": username,
                "password": password
            }
        )

        assert response.status_code == 200

        return {
            "Authorization":
                f"Bearer {response.json()['access_token']}"
        }

    return authenticate
```

This pytest fixture creates a temporary user with a temporary password.  I have currently switched to using persistent test accounts in the integration tests, however, this useful function remains for future development.  

```python
@pytest.fixture
def make_user(api, login):
    def create():
        username = f"integration_{uuid4().hex}"
        password = secrets.token_urlsafe(24)

        response = api(
            "POST", "/register",
            json={
                "username": username,
                "password": password
            }
        )

        assert response.status_code == 201

        return login(username, password)

    return create
```

Finally, this section of code takes a user role as a parameter ("owner" or "other") to use with the global `INTEGRATION_ACCOUNTS` dictionary to retrieve the appropriate password for the requested user role.  The User is then logged in and its information (JWT in the prepared headers) is returned.  

```python
@pytest.fixture
def get_authenticated_user(login):
    def authenticate(role="owner"):
        username, password_env = INTEGRATION_ACCOUNTS[role]

        password = os.getenv(password_env)

        if not password:
            pytest.fail(f"{password_env} not configured")

        return login(username, password)

    return authenticate
```


| Mechanism                   | Security benefit                                       |
| --------------------------- | ------------------------------------------------------ |
| `os.env("INTEGRATION_OWNER_PASSWORD")`               | Owner Account Password    |
| `os.env("INTEGRATION_OTHER_PASSWORD")`               | Other Account Password    |
| `uuid4().hex`               | Reduces username collisions between test executions    |
| `secrets.token_urlsafe(24)` | Generates cryptographically strong temporary passwords |
| `/register`                 | Exercises production account registration              |
| `/login`                    | Exercises production authentication                    |
| Bearer token                | Uses the application's normal authorization mechanism  |

The temporary account creation mechanism also verifies registration and authentication as prerequisites for subsequent security testing.

### **5.6.7 Integration test inventory**

The current integration suite contains six test functions.

| Test function                       | Security or functional objective                               |
| ----------------------------------- | -------------------------------------------------------------- |
| `test_health`                       | Verify production application availability                     |
| `test_security_headers`             | Validate expected HTTP security headers                        |
| `test_missing_token`                | Reject unauthenticated requests                                |
| `test_invalid_token`                | Reject malformed authentication tokens                         |
| `test_logout_revokes_token`         | Prevent reuse of revoked authentication tokens                 |
| `test_note_lifecycle_and_ownership` | Validate CRUD functionality and resource ownership enforcement |

Although the suite contains six test functions, several functions perform multiple HTTP requests and security assertions.

#### **Expected security responses**

| Test operation                      | Expected response          |
| ----------------------------------- | -------------------------- |
| Retrieve application health         | `200 OK`                   |
| Access notes without authentication | `401 Unauthorized`         |
| Access notes using an invalid token | `422 Unprocessable Entity` |
| Create an authenticated user        | `201 Created`              |
| Authenticate a registered user      | `200 OK`                   |
| Create a note                       | `201 Created`              |
| Update an owned note                | `200 OK`                   |
| Modify another user's note          | `404 Not Found`            |
| Delete another user's note          | `404 Not Found`            |
| Delete an owned note                | `204 No Content`           |
| Reuse a revoked JWT                 | `401 Unauthorized`         |

These assertions establish the expected production API security contract.

### **5.6.8 Broken Object Level Authorization verification**

The note lifecycle test evaluates resource ownership using two independently authenticated user identities.


<img src="../images/5.6.8-BOLA.svg" alt="Container.yml workflow - integration tests - BOLA" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

Expected authorization behavior verified by the production integration test.

The test performs the following sequence:

1. Register and authenticate two independent users.
2. Create a note belonging to the first user.
3. Verify that the owner can retrieve and modify the note.
4. Verify that the second user cannot discover the note through the collection endpoint.
5. Attempt unauthorized modification and deletion.
6. Verify that the original note content remains unchanged following the unauthorized requests.
7. Delete the note using the authorized identity.
8. Verify that deletion persisted.

The test therefore evaluates both unauthorized request rejection and the resulting application state.

This distinction is important because an error response alone does not establish that an unauthorized operation had no side effects.

### **5.6.9 JWT revocation verification**

```python
def test_logout_revokes_token(api, get_authenticted_user): 
    headers = get_authenticted_user("integration_owner")

    response = api("GET", "/notes", headers=headers)
    assert response.status_code == 200

    response = api("DELETE", "/logout", headers=headers)
    assert response.status_code == 200

    response = api("GET", "/notes", headers=headers)
    assert response.status_code == 401
    assert response.json()["error"] == "token_revoked"
```

The test verifies that a previously valid JWT becomes unusable following successful logout.

<img src="../images/5.6.8-BOLA2.svg" alt="Container.yml workflow - integration tests - BOLA 2" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

This evaluates the deployed application-level token revocation mechanism rather than merely confirming that a logout endpoint exists.

### **5.6.10 Production test data management**

The note lifecycle test uses a `finally` block to attempt deletion of the temporary note even when a preceding assertion fails.

```python
finally:    
  # Clean up our test data.    
  response = api("DELETE", path, headers=owner)

assert response.status_code == 204
```

This reduces the accumulation of temporary note records within the production database.

However, the application does not currently expose a user deletion endpoint.

| Test data               | Lifecycle                                     |
| ----------------------- | --------------------------------------------- |
| Temporary user accounts | Remain in the database                        |
| Temporary passwords     | Generated during execution                    |
| Test notes              | Cleanup attempted following creation          |
| Authentication tokens   | Expire according to application configuration |
| Revoked token records   | Subject to the database cleanup mechanism     |

A normal complete integration test execution uses two persistent testing user accounts.

Because the tests operate against production, they should minimize persistent test data and avoid modifying resources belonging to actual application users.

### **5.6.11 Integration testing as a deployment gate**

Pytest communicates the overall test execution result through its process exit status.

```python
python -m pytest integration/ -v
```

| Integration test outcome                                     | Deployment workflow behavior                       |
| ------------------------------------------------------------ | -------------------------------------------------- |
| Successful execution                                         | Normal release path completes                      |
| Assertion failure                                            | Integration testing job fails                      |
| Network or execution error                                   | Integration testing job may fail                   |
| Job timeout                                                  | Integration testing does not complete successfully |
| Failed integration job with valid deployment version outputs | Conditional rollback becomes eligible              |

The integration testing job functions as a **post-deployment security gate**.

Unlike pre-merge validation, which prevents unacceptable changes from entering the production branch, integration testing evaluates an application that has already been deployed.

Consequently, recovery mechanisms are required to address failures detected at this stage.

### **5.6.12 Comparison of application testing environments**

| Characteristic                  | Pytest regression         | ZAP baseline         | Production integration |
| ------------------------------- | ------------------------- | -------------------- | ---------------------- |
| Workflow                        | `security.yml`            | `security.yml`       | `container.yml`        |
| Environment                     | Isolated test environment | Disposable container | Production             |
| Database                        | Test database             | SQLite               | Neon PostgreSQL        |
| Testing interface               | Flask test client         | HTTP scanner         | Public HTTPS API       |
| Authenticated testing           | Yes                       | No                   | Yes                    |
| Resource ownership testing      | Yes                       | Not specifically     | Yes                    |
| JWT revocation testing          | Yes                       | Not specifically     | Yes                    |
| Production connectivity         | No                        | No                   | Yes                    |
| Deployment recovery integration | No                        | No                   | Yes                    |

These testing methodologies provide complementary security coverage throughout the software development and deployment lifecycle.

### **5.6.13 Security considerations**

| Security mechanism           | Implementation                                    |
| ---------------------------- | ------------------------------------------------- |
| Least privilege              | Read-only repository permissions                  |
| Credential isolation         | No AWS or direct database credentials             |
| Secure temporary credentials | Python `secrets` module                           |
| Test identity isolation      | Randomized usernames                              |
| Authentication verification  | Missing and malformed token assertions            |
| Authorization verification   | Cross-user resource ownership testing             |
| Session invalidation         | JWT revocation testing                            |
| Data integrity verification  | Verification following unauthorized modifications |
| Production availability      | Public health endpoint assessment                 |
| Test data cleanup            | Python `finally` block                            |
| Bounded execution            | Request and job timeouts                          |
| Automated recovery           | Integration failure consumed by rollback job      |

### **5.6.14 Limitations and residual risk**

| Limitation                            | Implication                                                                                    |
| ------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Persistent temporary accounts         | Integration test users accumulate in production                                                |
| Production database modifications     | Tests create actual application records                                                        |
| Cleanup failure                       | Temporary notes may remain after interruption or unsuccessful deletion                         |
| Rate limiting                         | Repeated test executions may encounter HTTP 429 responses                                      |
| Unpinned testing dependencies         | Pytest and Requests versions may change                                                        |
| Unused password secrets               | Unnecessary credentials are exposed to the testing process                                     |
| Missing URL causes test skips         | A misconfigured test environment could return a successful exit status without executing tests |
| No dedicated test result artifact     | Results are primarily retained through workflow logs                                           |
| Limited production test coverage      | Does not evaluate every application feature or attack scenario                                 |
| No explicit release identity endpoint | Tests do not independently establish the exact image digest serving HTTP requests              |

There are several inexpensive improvements here that we should add to our hardening backlog.

#### **Proposed hardening improvements** 

Apply this to integration and recovery jobs wherever the variables are unused.
 

Prevent successful test execution without a configured target.

Pin integration testing dependencies

Improve reproducibility using tested Pytest and Requests versions.

Generate JUnit XML test reports

Retain structured integration test evidence, including failures.

Add production test account cleanup

Design a controlled cleanup mechanism that cannot remove legitimate users.

The missing URL behavior is particularly worth correcting. Our current fixture contains:

```python
if not url:    
  pytest.skip("SECURENOTES_BASE_URL not configured")
```

For a required production deployment gate, this would be more appropriate:

```python 
if not url:    
  pytest.fail("SECURENOTES_BASE_URL not configured")
```

The distinction resembles our earlier empty SBOM discovery: successful workflow execution must not be confused with successful assessment.

These changes are proposed, not yet implemented.

### **5.6.15 NIST SSDF alignment**

| Practice | Application                                                           |
| -------- | --------------------------------------------------------------------- |
| PO.3     | Maintain automated security testing toolchains                        |
| PO.4     | Define and enforce production validation criteria                     |
| PW\.8    | Test executable software to identify vulnerabilities                  |
| RV.1     | Identify and confirm observable security weaknesses                   |
| RV.2     | Support remediation and operational recovery through security testing |

These mappings represent contributions toward SSDF practices rather than complete compliance.

### **5.6.16 Supporting evidence** 

Successful production integration testing demonstrating application availability, authentication enforcement, JWT revocation, resource ownership validation, and note lifecycle functionality.

<img src="../images/5.6.16-successful-tests-cloud.png" alt="Container.yml workflow - integration tests - sucesss" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Local testing:**

![Local Integration Testing](../images/5.6.16-successful-tests.png)
 
 