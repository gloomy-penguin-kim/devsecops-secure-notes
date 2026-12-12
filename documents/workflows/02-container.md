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
 
### **5.1 Build, Scan and Publish (**`build-scan-publish`**)**

**Objective**

Construct the production candidate container image, evaluate its security posture, publish the successfully assessed image to GitHub Container Registry (GHCR), and establish an immutable artifact reference for subsequent signing, verification, and deployment.

This job represents the transition from source code to a distributable software artifact.

#### **5.1.1 Execution architecture**

Normal successful execution path. Credential cleanup is attempted even when an earlier step fails.

#### **5.1.2 Job configuration**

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

#### **5.1.3 Unique build identifiers**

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
 

**Architectural rationale**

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

##### **Supporting evidence**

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


#### **5.1.4 Source code retrieval and container security assessment**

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

#### **5.1.5 Publication security boundary**

Container publication occurs only after the preceding security assessment steps have completed successfully.
 

<img src="../images/build-scan-publish-pubication-security-boundary.svg" alt="Container.yml - build, scan, publish - security bounrdary" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width: 600px"> 

This establishes a security boundary between locally constructed software and distributed software artifacts.

#### **5.1.6 GitHub Container Registry authentication**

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

**Authentication considerations**

The workflow does not require a separately maintained personal access token for GHCR publication.

The `GITHUB_TOKEN` is temporary and its capabilities are governed by the workflow's permission configuration.

The relevant permission for publishing container images is:

```yaml
packages: write
```

The authentication credentials used for GHCR are distinct from the AWS credentials obtained through OIDC during subsequent jobs.

#### **5.1.7 Container image publication**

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

#### **5.1.8 Immutable image digest resolution**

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

##### **Image tags versus image digests**

| Identifier        | Function                                                            |
| ----------------- | ------------------------------------------------------------------- |
| Image tag         | Human-readable reference assigned to an image                       |
| Repository digest | Content-addressed identifier for a registry manifest or image index |
| Docker image ID   | Identifier derived from the image configuration                     |
| Git commit SHA    | Identifier for the application source revision                      |

##### **Understanding artifact identity**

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

##### **Bash parameter expansion**

The digest resolution step uses Bash parameter expansion to extract values from the complete reference.

##### **Bash parameter expansion demonstration**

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

##### **Digest validation**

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

#### **5.1.9 Job outputs and artifact traceability**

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

##### **GitHub Actions output mechanisms**

| Mechanism        | Scope                                                                     |
| ---------------- | ------------------------------------------------------------------------- |
| `$GITHUB_ENV`    | Makes environment variables available to subsequent steps in the same job |
| `$GITHUB_OUTPUT` | Defines outputs associated with the current step                          |
| Job `outputs`    | Exposes selected values to dependent jobs                                 |
| `needs` context  | Retrieves outputs from prerequisite jobs                                  |

This establishes a traceable artifact identity across independently executed jobs without requiring shared local filesystem state.

#### **5.1.10 Registry credential cleanup**

```yaml
      - name: Remove GHCR credentials
        if: always()
        run: docker logout ghcr.io
```

Docker authentication can result in credentials being stored in the Docker configuration file during workflow execution.

Although GitHub-hosted runners are temporary environments, explicitly removing credentials reduces the period during which those credentials remain available.

The `always()` condition ensures that cleanup is attempted even when an earlier workflow step fails.

##### **Security improvement history**

This cleanup mechanism was introduced after reviewing Docker's warning regarding registry credential storage.

| Evidence                                            | Reference                                                                                                                                |
| --------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Explicit registry credential cleanup implementation | [Pull request #45](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/pull/45?utm_source=chatgpt.com)                          |
| Successful deployment with cleanup enabled          | [Workflow run 48515998756](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/actions/runs/48515998756?utm_source=chatgpt.com) |

<img src="../images/build-scan-publish-remove-ghcr-credentials.png" alt="Container.yml - build, scan, publish - remove GHCR credentials"  style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">

Credential cleanup is a defense-in-depth measure. It does not eliminate the temporary presence of credentials during authenticated operations, nor does it guarantee cleanup following abrupt runner termination.

#### **5.1.11 Security considerations**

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

#### **5.1.12 Limitations and residual risk**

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

#### **5.1.13 NIST SSDF alignment**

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
 
### **5.2 Container Signing and Build Provenance (**`sign-attest`**)**

**Objective**

Establish the cryptographic identity and build provenance of the published SecureNotes container image before permitting its promotion into the AWS production environment.

The job implements two complementary software supply chain security mechanisms:

| Mechanism          | Technology                   | Purpose                                                                  |
| ------------------ | ---------------------------- | ------------------------------------------------------------------------ |
| Digital signature  | Cosign and Sigstore          | Establish artifact authenticity and integrity                            |
| Build provenance   | GitHub Artifact Attestations | Establish information about the artifact's build origin                  |
| Federated identity | GitHub OIDC                  | Establish workflow identity without maintaining a persistent signing key |

A digital signature and a provenance attestation are related but distinct security mechanisms.

#### **5.2.1 Execution architecture**

Both signing and attestation target the same container artifact identified by its repository digest. 

<img src="../images/5.2.1-execution-path.svg" alt="Container.yml - verify - execution path"  style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">

#### **5.2.2 Job configuration**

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

#### **5.2.3 Registry authentication and Cosign installation**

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

#### **5.2.4 GitHub OIDC availability validation**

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

#### **5.2.5 Keyless signing architecture**

Traditional software signing requires an organization to generate, distribute, protect, rotate, and potentially revoke persistent cryptographic keys.

SecureNotes instead uses identity-based signing through GitHub Actions and Sigstore.

<img src="../images/5.2.5-keyless-signing-arch.svg" alt="Container.yml - verify - keyless signing"  style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">

Conceptual representation of Sigstore keyless signing. Registry evidence and transparency information support subsequent independent verification.

The ephemeral private key is used during signing without requiring a persistent private signing key to be stored in GitHub Secrets.

Fulcio associates the temporary public key with the authenticated identity through a short-lived certificate. [Rekor provides independently verifiable transparency evidence.](https://docs.sigstore.dev/about/security/)  


##### **Traditional signing versus keyless signing**

| Characteristic            | Traditional signing                     | Keyless signing               |
| ------------------------- | --------------------------------------- | ----------------------------- |
| Private key lifetime      | Typically persistent                    | Ephemeral                     |
| Key storage               | Requires protected storage              | Temporary                     |
| Identity association      | Managed through key ownership and trust | OIDC identity and certificate |
| Signing key rotation      | Requires management                     | Fresh ephemeral key           |
| Transparency logging      | Depends on implementation               | Integrated through Sigstore   |
| Persistent signing secret | Often required                          | Not required                  |

The term *keyless* does not mean that cryptographic keys are absent. It means that developers do not need to maintain long-lived signing keys.

#### **5.2.6 Container signing by digest**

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

##### **Security guarantees and boundaries**

| Question                                                 | Does signing establish this? |
| -------------------------------------------------------- | ---------------------------- |
| Does the artifact match the signed digest?               | Yes, when verified           |
| Can the signature be associated with a signing identity? | Yes, when verified           |
| Has the artifact been modified since signing?            | Modification can be detected |
| Is the application free of vulnerabilities?              | No                           |
| Was the application correctly designed?                  | No                           |
| Did every security assessment execute correctly?         | Not independently            |

Digital signing establishes authenticity and integrity relative to the trusted signing identity. It does not establish that the signed software is inherently secure.

#### **5.2.7 Build provenance attestation**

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

##### **Conceptual attestation structure**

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

#### **5.2.8 Signature, provenance and SBOM relationships**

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

#### **5.2.9 Registry credential cleanup**

```yaml
      - name: Remove GHCR credentials
        if: always()
        run: docker logout ghcr.io
```

As in the preceding build job, registry credentials are explicitly removed after authenticated operations.

The cleanup step reduces unnecessary credential persistence within the execution environment and is attempted regardless of preceding step outcomes.

#### **5.2.10 Security considerations**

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

#### **5.2.11 Limitations and residual risk**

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
 
##### External Signing Infrastructure Incident

On December 11, 2026, the Sigstore Rekor transparency log experienced intermittent service failures resulting in HTTP 500 responses during artifact signing.

The SecureNotes deployment workflow correctly failed closed, preventing cryptographic verification, AWS publication, and production deployment from proceeding.

This incident demonstrates both the operational dependency on external signing infrastructure and the effectiveness of the pipeline's security enforcement mechanisms.

Reference: https://status.sigstore.dev/

<img src="../images/error-sign-image-by-digest.png" alt="Container.yml workflow - sign-attest - Rekor service down" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

The [SigStore Status](https://status.sigstore.dev/) page for Rekor provides information: 

<img src="../images/error-sign-image-by-digtest-rekor-error-message.png" alt="Container.yml workflow - sign-attest - Rekor service down" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">


#### **5.2.12 NIST SSDF alignment**

| Practice | Application                                                          |
| -------- | -------------------------------------------------------------------- |
| PO.3     | Maintain supporting software supply chain security tools             |
| PO.4     | Establish artifact authenticity and integrity requirements           |
| PS.1     | Protect release artifacts and signing credentials                    |
| PS.2     | Provide mechanisms for verifying software release integrity          |
| PS.3     | Preserve and associate provenance information with software releases |

These controls contribute to NIST SSDF practices without independently establishing complete SSDF or SLSA compliance.

#### **5.2.13 Supporting evidence**

**Successful `Check GitHub OIDC availability` step**: 

![Container.yml - sign-attest - github OIDC avail](../images/5.2.13-check-github-oidc-availability.png)

**Successful `Sign image by digest` step**:

![Container.yml - sign-attest - sign image by digest](../images/5.2.13-sign-iimage-by-digest.png)

**Successful `Attest build provenance` step**: 

![Container.yml - sign-attest - attest, build, provenance](../images/5.2.13-attest-build-provenance.png)

**GitHub artifact attestation details**: 

![Container.yml - sign-attest - summary heading](../images/5.2.13-attest-details-summary.png)

![Container.yml -sign-attest - details](../images/5.2.13-attest-details.png)

##### **Technical references**

- [Sigstore: Keyless signing overview](https://docs.sigstore.dev/cosign/signing/overview/?utm_source=chatgpt.com)
- [Sigstore: Signing containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/?utm_source=chatgpt.com)
- [GitHub: Artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations?utm_source=chatgpt.com)


### **5.3 Cryptographic Verification (**`verify`**)**

**Objective**

Independently verify the authenticity, integrity, and build provenance of the published container image before permitting its transfer to Amazon Elastic Container Registry (ECR).

The verification job establishes that generating a signature or attestation is not sufficient by itself. The generated cryptographic evidence must also satisfy explicitly defined trust requirements.

#### **5.3.1 Execution architecture**

Simplified verification architecture. Both verification mechanisms must succeed, and registry credential cleanup is attempted before the job completes.

<img src="../images/5.3.1-execution-arch.svg" alt="Containier.yml workflow - verify - execution arch" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

#### **5.3.2 Job configuration**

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

#### **5.3.3 Registry authentication**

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

#### **5.3.4 Build provenance verification**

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



##### **Expected provenance identity**

| Property         | Expected value                          |
| ---------------- | --------------------------------------- |
| Repository owner | `gloomy-penguin-kim`                    |
| Repository       | `devsecops-secure-notes`                |
| Signing workflow | `.github/workflows/container.yml`       |
| Predicate type   | SLSA build provenance v1 (CLI default)  |
| Subject digest   | Digest produced by `build-scan-publish` |

This prevents the workflow from simply accepting an arbitrary valid attestation associated with an artifact.

The attestation must satisfy the configured provenance verification policy.

#### **5.3.5 Cosign signature verification**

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

#### **5.3.6 Certificate identity construction**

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

#### **5.3.7 Trust policy enforcement**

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

#### **5.3.8 Complementary verification mechanisms**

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

#### **5.3.9 Downstream enforcement**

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

#### **5.3.10 Registry credential cleanup**

```yaml
      - name: Remove GHCR credentials
        if: always()
        run: docker logout ghcr.io
```

Registry authentication credentials are explicitly removed following verification.

Cleanup is attempted even if provenance or signature verification fails.

This maintains consistency with the credential-handling controls implemented in the preceding build and signing jobs.

#### **5.3.11 Security considerations**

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

#### **5.3.12 Limitations and residual risk**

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

##### **An interesting discovery for the hardening pass**

While checking the GitHub CLI documentation for this section, I also found a security advisory published on September 30, 2026.

GitHub CLI versions 2.51.0 through 2.101.0 could incorrectly accept workflow identities that began with the expected workflow path. [The issue was patched in version 2.102.0.](https://github.com/cli/cli/security/advisories/GHSA-wjmr-j3rp-mh2g?)

This directly relates to the use of `--signer-workflow`.

Remediation backlog:

| Proposed improvement                                                  | Effort    |
| --------------------------------------------------------------------- | --------- |
| Verify the installed GitHub CLI version and require a patched release | Very easy |
| Explicitly specify the provenance source branch                       | Very easy |
| Explicitly require the provenance source commit                       | Very easy |
| Pin the Cosign executable version                                     | Easy      |
| Retain JSON verification evidence                                     | Easy      |

For example, the exsiting provernance verification command could be strengthened:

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


**This is a proposed modification, not the current implementation.** We haven't established that the runner uses an affected GitHub CLI version, and we haven't tested the expanded verification command yet.

#### **5.3.13 NIST SSDF alignment**

| Practice | Application                                               |
| -------- | --------------------------------------------------------- |
| PO.3     | Maintain supporting artifact verification tools           |
| PO.4     | Define and enforce artifact trust requirements            |
| PS.1     | Protect software artifacts from unauthorized modification |
| PS.2     | Provide mechanisms for verifying release integrity        |
| PS.3     | Associate release artifacts with provenance evidence      |

These mappings demonstrate contributions toward SSDF practices rather than complete compliance.

#### **5.3.14 Supporting evidence**

![Container.yml - verify - build provernance, verify cosign sig](../images/5.3.14-verify-build-provernance-verify-cosign-sig.png)

**Technical references**

- [GitHub CLI: Attestation verification](https://cli.github.com/manual/gh_attestation_verify?utm_source=chatgpt.com)
- [Sigstore: Verifying signatures](https://docs.sigstore.dev/cosign/verifying/verify/?utm_source=chatgpt.com)
- [Sigstore: OIDC verification cheat sheet](https://docs.sigstore.dev/quickstart/verification-cheat-sheet/?utm_source=chatgpt.com)
- [GitHub CLI security advisory GHSA-wjmr-j3rp-mh2g](https://github.com/cli/cli/security/advisories/GHSA-wjmr-j3rp-mh2g?utm_source=chatgpt.com)
 

Welcome back! Let's pick up where we left off. I've retrieved the current `publish-ecr` job from GitHub.

This section is particularly interesting because it connects the GitHub software supply chain to AWS infrastructure. It also contains the image identity protection mechanism that we developed during the rollback experiment.

### **5.4 Amazon ECR Publication (**`publish-ecr`**)**

#### **Objective**

Transfer the successfully verified SecureNotes container image from GitHub Container Registry (GHCR) to Amazon Elastic Container Registry (ECR) without rebuilding or intentionally modifying the application image.

The job establishes authenticated access to AWS, prevents conflicting image publication, and generates the artifact references required for production deployment.

#### **5.4.1 Execution architecture**

Successful ECR publication paths. Unexpected lookup errors and image identity mismatches terminate the job.

<img src="../images/5.4.1-execution-path.svg" alt="Container.yml workflow - publish-ecr - normal execution path" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:500px"> 

#### **5.4.2 Job configuration**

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

#### **5.4.3 Retrieve the verified container image**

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

#### **5.4.4 AWS authentication using OpenID Connect**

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


##### **IAM trust policy versus permissions policy**

| Policy                 | Responsibility                                               |
| ---------------------- | ------------------------------------------------------------ |
| IAM trust policy       | Determines which identities may assume the role              |
| IAM permissions policy | Determines which AWS operations the assumed role may perform |

The deployment workflow uses the `github-actions-deploy` role, rather than the restricted `github-actions-terraform-plan` role introduced for authenticated infrastructure assessment.

This distinction separates infrastructure planning from production modification.

#### **5.4.5 Amazon ECR authentication**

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

#### **5.4.6 Destination image identification**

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

#### **5.4.7 Existing artifact detection and conditional publication**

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

##### **Publication decision matrix**

| ECR lookup result        | Image comparison | Workflow decision      |
| ------------------------ | ---------------- | ---------------------- |
| Image exists             | Image IDs match  | Reuse existing image   |
| Image exists             | Image IDs differ | Fail the job           |
| Image does not exist     | Not applicable   | Publish verified image |
| Access denied            | Not applicable   | Fail the job           |
| Unexpected AWS API error | Not applicable   | Fail the job           |

The distinction between an absent image and an unsuccessful API request is important.

An authorization failure or AWS service error must not be interpreted as evidence that an image does not exist.

##### **Publication decision architecture** 

<img src="../images/5.4.7-publication-decision-arch.png" alt="Container.yml workflow - publish-ecr - Publication decision architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

This implementation supports conditional, repeatable publication while preventing an existing artifact with conflicting content from being silently accepted.

#### **5.4.8 Image identity comparison**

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

##### **Image identity decision matrix**

| Property               | Source image                      | Destination image |
| ---------------------- | --------------------------------- | ----------------- |
| Registry               | GHCR                              | Amazon ECR        |
| Retrieval method       | Digest                            | Unique build tag  |
| Image configuration ID | Expected identity                 | Observed identity |
| Acceptance requirement | Both configuration IDs must match |                   |

Docker image IDs and registry manifest digests are distinct identifiers.

Matching image configuration IDs provides evidence that the image configurations and referenced filesystem layer identities correspond. It does not necessarily establish byte-for-byte equality of registry manifests or associated signatures and attestations.

This distinction should be preserved when describing the security guarantees of the cross-registry transfer.

#### **5.4.9 ECR image tag immutability**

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

#### **5.4.10 Resolve the destination image digest**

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

#### **5.4.11 Deployment outputs**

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

#### **5.4.12 Publication evidence and GitHub Actions summary**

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

##### **AWS ECR Publication**

<img src="../images/5.4.12-aws-ecr-publication.png" alt="Container.yml workflow - publish-ecr - AWS ECR Publication" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

This provides evidence supporting:

- Cross-registry artifact traceability.
- Association between the original build and AWS publication.
- Deployment troubleshooting.
- Investigation of conflicting artifact identities.
- Identification of previously published release artifacts.

#### **5.4.13 Credential cleanup**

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

#### **5.4.14 Security considerations**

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

#### **5.4.15 Limitations and residual risk**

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

##### **Potential hardening improvements**

Four particularly worthwhile additions to the growing hardening backlog:

| Improvement                                                                  | Effort    |
| ---------------------------------------------------------------------------- | --------- |
| Verify ECR repository tag immutability before publication                    | Very easy |
| Pull the newly published image and compare its image ID with the GHCR source | Easy      |
| Specify an AWS session duration and workflow-specific session name           | Easy      |
| Separate ECR publication and Lightsail deployment IAM roles                  | Moderate  |

The post-push comparison would extend the existing identity protection mechanism to newly published images, rather than only images that already exist.

#### **5.4.16 NIST SSDF alignment**

| Practice | Application                                                               |
| -------- | ------------------------------------------------------------------------- |
| PO.3     | Maintain secure artifact distribution toolchains                          |
| PO.4     | Establish and enforce publication requirements                            |
| PS.1     | Protect software artifacts and publication credentials                    |
| PS.2     | Preserve artifact identity and support integrity verification             |
| PS.3     | Maintain traceability between constructed and published release artifacts |

These mappings represent contributions toward the SSDF practices rather than complete compliance.

#### **5.4.17 Supporting evidence**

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

**Technical references**

- [GitHub: Configuring OpenID Connect in AWS](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws?utm_source=chatgpt.com)
- [AWS: ECR private registry authentication](https://docs.aws.amazon.com/AmazonECR/latest/userguide/registry_auth.html?utm_source=chatgpt.com)
- [AWS: ECR image tag immutability](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-tag-mutability.html?utm_source=chatgpt.com)
- [AWS: Amazon ECR Login GitHub Action](https://github.com/aws-actions/amazon-ecr-login?utm_source=chatgpt.com)

### **5.6 Production Integration Testing (**`integration-tests`**)**

**Objective**

Validate the functionality and security behavior of the deployed SecureNotes application through automated HTTP requests against the production API.

Unlike the earlier Pytest and DAST assessments, production integration testing evaluates the application within its actual hosting environment, including its production database connectivity, authentication mechanisms, and authorization controls.

Successful deployment activation alone does not establish that the application functions correctly.

#### **5.6.1 Execution architecture**

Production integration testing provides the final functional and security validation of the normal deployment path.

<img src="../images/5.6.1-integration-tests-execution-arch.svg" alt="Container.yml workflow - integration tests - execution path" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

#### **5.6.2 Job configuration**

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

#### **5.6.3 Integration test environment**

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
        run: python -m pip install -r requirements-integration.txt
```
The integration testing dependencies are maintained separately from the application and development dependencies.

**Source:** `requirements-integration.txt`

```
pytest==9.2.0
requests==2.34.2
```

| Dependency | Version | Responsibility                           |
| ---------- | ------- | ---------------------------------------- |
| Pytest     | 9.2.0   | Test execution, assertions and reporting |
| Requests   | 2.34.2  | HTTP communication with the deployed API |

Explicit version pinning improves the reproducibility of the integration testing environment, although transitive dependencies are not completely locked.

#### **5.6.4 Production test execution**

```yaml
- name: Run production integration tests
  env:
    SECURENOTES_BASE_URL: https://securenotes-api.xb8nptj5vmv90.us-east-1.cs.amazonlightsail.com
    INTEGRATION_OWNER_PASSWORD: ${{ secrets.INTEGRATION_OWNER_PASSWORD }}
    INTEGRATION_OTHER_PASSWORD: ${{ secrets.INTEGRATION_OTHER_PASSWORD }}
  run: |
    python -m pytest integration/ -v \
      --junitxml=integration-results.xml

- name: Upload integration test results
  if: always()
  uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
  with:
    name: production-integration-results
    path: integration-results.xml
    retention-days: 30
    if-no-files-found: warn
```

The test suite receives the production application URL through an environment variable rather than embedding the deployment address within individual test functions.

The current test suite is located in:

```text
integration/conftest.py
integration/test_life_api.py
```

##### **Structured test evidence**

| Configuration             | Purpose                                                                |
| ------------------------- | ---------------------------------------------------------------------- |
| `integration/`            | Restricts execution to integration tests                               |
| `-v`                      | Provides verbose test output                                           |
| `--junitxml`              | Generates machine-readable test results                                |
| `if: always()`            | Attempts to preserve successful and unsuccessful results               |
| `retention-days: 30`      | Establishes explicit evidence retention                                |
| `if-no-files-found: warn` | Reports missing evidence without independently failing the upload step |

JUnit XML supports automated analysis of test outcomes, execution durations, assertion failures, and test errors.

#### **5.6.5 Production testing architecture**

<img src="../images/5.6.5-testing-architecture.svg" alt="Container.yml workflow - integration tests - testing arch" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

The integration test client interacts only with the public application API. Database operations are mediated by SecureNotes.

This architecture provides black-box testing of the deployed application without granting the test process direct access to its underlying infrastructure.

#### **5.6.6 Test fixtures and persistent test identities**

The integration suite uses Pytest fixtures to establish reusable HTTP communication and authenticated test identities.

##### **API communication fixture**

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

##### **Fixtures for using existing and temporary test users**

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

This pytest fixture creates a temporary user with a temporary password.  I have currently switched to using persistent test accounts in the integration tests; however, this useful function remains for future development.  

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


##### **Required environment configuration**

```python
@pytest.fixture(scope="module")
def base_url():
    url = os.getenv("SECURENOTES_BASE_URL")

    if not url:
        pytest.fail("SECURENOTES_BASE_URL not configured")

    return url.rstrip("/")
```

The integration suite explicitly fails when its target application URL is unavailable.

This prevents a misconfigured testing environment from being incorrectly interpreted as successful application verification.

##### **Persistent test identities**

```yaml
@pytest.fixture
def owner(get_authenticated_user):
    return get_authenticated_user("owner")


@pytest.fixture
def other(get_authenticated_user):
    return get_authenticated_user("other")
```

The owner and other fixtures establish two independent application identities.

Both fixtures use Pytest's default function scope, allowing each test requiring an authenticated identity to obtain its own JWT.

This is particularly important because the logout regression test intentionally revokes its authentication token.

##### **Fixture dependency architecture**

<img src="../images/5.6.6-fixture-dependency-architecture.png" alt="Dast Execution Architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  

| Fixture                  | Responsibility                      |
| ------------------------ | ----------------------------------- |
| `base_url`               | Required application target         |
| `api`                    | Centralized HTTP communication      |
| `login`                  | JWT acquisition                     |
| `get_authenticated_user` | Persistent account selection        |
| `owner`                  | Authorized resource owner           |
| `other`                  | Independent authenticated identity  |
| `owned_note`             | Temporary note creation and cleanup |
| `make_user`              | Optional dynamic account creation   |

The `make_user` fixture remains available for future registration testing, but none of the six current integration tests invokes it.

Therefore, routine integration test execution no longer creates new persistent user accounts.

#### **5.6.7 Integration test inventory**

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

##### **Expected security responses**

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

##### **HTTP security header verification**

```python
def test_security_headers_on_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cross-Origin-Resource-Policy"] == "same-origin"
    assert "no-store" in response.headers["Cache-Control"]

```

| Header                         | Expected value      | Security objective                          |
| ------------------------------ | ------------------- | ------------------------------------------- |
| `X-Content-Type-Options`       | `nosniff`           | Prevent MIME type sniffing                  |
| `Cross-Origin-Resource-Policy` | `same-origin`       | Restrict certain cross-origin resource uses |
| `Cache-Control`                | Contains `no-store` | Instruct caches not to retain responses     |

The cache control assertion extends production regression coverage following the identification of cache-related observations during dynamic application security testing.

Also remove the registration assertion from the table of expected security responses. Registration is no longer exercised by the current production integration suite.

#### **5.6.8 Broken Object Level Authorization verification**

The note lifecycle test evaluates resource ownership using two independently authenticated user identities.


<img src="../images/5.6.8-BOLA.svg" alt="Container.yml workflow - integration tests - BOLA" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

Expected authorization behavior verified by the production integration test.

The test performs the following sequence:

1. Authenticate two dedicated integration test accounts representing the resource owner and an independent user.
2. Create a note belonging to the first user.
3. Verify that the owner can retrieve and modify the note.
4. Verify that the second user cannot discover the note through the collection endpoint.
5. Attempt unauthorized modification and deletion.
6. Verify that the original note content remains unchanged following the unauthorized requests.
7. Delete the note using the authorized identity.
8. Verify that deletion persisted.

The test therefore evaluates both unauthorized request rejection and the resulting application state.

This distinction is important because an error response alone does not establish that an unauthorized operation had no side effects.

#### **5.6.9 JWT revocation verification**

```python
def test_logout_revokes_token(api, owner):
    response = api("GET", "/notes", headers=owner)
    assert response.status_code == 200

    response = api("DELETE", "/logout", headers=owner)
    assert response.status_code == 200

    response = api("GET", "/notes", headers=owner)
    assert response.status_code == 401
    assert response.json()["error"] == "token_revoked"
```

The function-scoped owner fixture ensures that the JWT revoked during this test is not deliberately reused by subsequent integration tests.

<img src="../images/5.6.8-BOLA2.png" alt="Container.yml workflow - integration tests - BOLA 2" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

This evaluates the deployed application-level token revocation mechanism rather than merely confirming that a logout endpoint exists.

#### **5.6.10 Production test data management**

The integration suite separates temporary test data management from application behavior assertions through a dedicated Pytest fixture.

```python

@pytest.fixture
def owned_note(api, owner):
    response = api(
        "POST",
        "/notes",
        headers=owner,
        json={"content": "AWS integration test"}
    )

    assert response.status_code == 201

    note_id = response.json()["id"]

    yield note_id

    response = api(
        "DELETE",
        f"/notes/{note_id}",
        headers=owner
    )

    assert response.status_code in (204,404)

    response = api("GET", "/notes", headers=owner)

    assert response.status_code == 200
    assert all(
        note["id"] != note_id
        for note in response.json()
    )
```

This reduces the accumulation of temporary note records within the production database.

**Fixture Lifecycle**

<img src="../images/5.6.10-fixture-lifecycle.png" alt="Fixture Lifecycle" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  

The fixture uses `yield` to separate resource creation from teardown.

Once the fixture successfully reaches its `yield` statement, Pytest attempts the teardown operations even if the consuming test fails an assertion.

##### **Cleanup response interpretation**

| HTTP response  | Interpretation                      | Cleanup behavior |
| -------------- | ----------------------------------- | ---------------- |
| 204            | Note successfully deleted           | Verify absence   |
| 404            | Note already absent or inaccessible | Verify absence   |
| Other response | Unexpected cleanup result           | Fail teardown    |

HTTP 404 is acceptable because the note lifecycle test may have already deleted the resource.

The subsequent collection request verifies that the note is no longer visible to its owner.

##### **Test data lifecycle**

| Test data                       | Lifecycle                                                    |
| ------------------------------- | ------------------------------------------------------------ |
| Owner account                   | Persistent dedicated account                                 |
| Other account                   | Persistent dedicated account                                 |
| Account passwords               | Stored externally and supplied through environment variables |
| JWT access tokens               | Acquired through the normal login endpoint                   |
| Temporary notes                 | Created and cleaned up through fixtures                      |
| Revoked token records           | Removed by scheduled database maintenance once eligible      |
| Dynamically registered accounts | Optional fixture only; not used during routine testing       |

Fixture teardown cannot guarantee cleanup following abrupt runner termination, network interruption, or failure before the fixture reaches `yield`.

#### **5.6.11 Integration testing as a deployment gate**

Pytest communicates the overall test execution result through its process exit status.

```python
python -m pytest integration/ -v \
  --junitxml=integration-results.xml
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

#### **5.6.12 Comparison of application testing environments**

| Characteristic                  | Pytest regression         | ZAP OpenAPI passive assessment     | Production integration |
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

#### **5.6.13 Security considerations**

| Security mechanism                 | Implementation                                          |
| ---------------------------------- | ------------------------------------------------------- |
| Least privilege                    | Read-only repository permissions                        |
| Credential isolation               | No AWS or direct database credentials                   |
| Password management                | GitHub Actions secrets                                  |
| Test identity isolation            | Dedicated owner and other accounts                      |
| JWT lifecycle isolation            | Function-scoped authentication fixtures                 |
| Required environment configuration | Explicit failure when required configuration is missing |
| Dependency reproducibility         | Pinned direct integration dependencies                  |
| Authentication verification        | Missing and malformed JWT assertions                    |
| Authorization verification         | Cross-user resource ownership testing                   |
| Session invalidation               | JWT revocation testing                                  |
| HTTP response security             | Three security header assertions                        |
| Data integrity verification        | State verification following unauthorized requests      |
| Production availability            | Public health endpoint assessment                       |
| Test data cleanup                  | Pytest yield fixture                                    |
| Cleanup verification               | Independent note absence assertion                      |
| Bounded execution                  | Request and job timeouts                                |
| Structured evidence                | JUnit XML artifact                                      |
| Automated recovery                 | Integration failure evaluated by rollback job           |

#### **5.6.14 Limitations and residual risk**
We can remove several previous limitations because they have already been addressed.

| Limitation                               | Implication                                                                      |
| ---------------------------------------- | -------------------------------------------------------------------------------- |
| Persistent test account credentials      | Password rotation and account maintenance remain necessary                       |
| Production database modifications        | Tests operate on actual application records                                      |
| Interrupted cleanup                      | Temporary notes may remain after unexpected termination                          |
| Rate limiting                            | Repeated executions may encounter HTTP 429 responses                             |
| Unpinned transitive dependencies         | Complete testing environment reproducibility is not guaranteed                   |
| No registration regression in production | Account creation is not exercised by the current suite                           |
| Missing artifact warning                 | Evidence availability is not independently enforced                              |
| Limited integration coverage             | Does not evaluate every application feature or attack scenario                   |
| No runtime release identity              | Tests do not independently establish the image digest serving requests           |
| Historical release compatibility         | Current regression assertions may not be supported by previously deployed images |

##### **Recovery testing compatibility**

The recovery verification job executes the integration tests from the current source revision against the restored application image.

Consequently, a newly introduced test requirement may not be satisfied by an older release even when that release is functioning according to its original requirements.

For example, restoring an image constructed before the addition of `Cache-Control: no-store` could cause the current security header test to fail.

This is an important distinction between application recovery and compatibility with current security acceptance criteria.

#### **5.6.15 NIST SSDF alignment**

| Practice | Application                                                           |
| -------- | --------------------------------------------------------------------- |
| PO.3     | Maintain automated security testing toolchains                        |
| PO.4     | Define and enforce production validation criteria                     |
| PW\.8    | Test executable software to identify vulnerabilities                  |
| RV.1     | Identify and confirm observable security weaknesses                   |
| RV.2     | Support remediation and operational recovery through security testing |

These mappings represent contributions toward SSDF practices rather than complete compliance.

#### **5.6.16 Supporting evidence** 

Successful production integration testing demonstrating application availability, authentication enforcement, JWT revocation, resource ownership validation, and note lifecycle functionality.

<img src="../images/5.6.16-successful-tests-cloud.png" alt="Container.yml workflow - integration tests - sucesss" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Local testing:**
 
<img src="../images/5.6.16-successful-tests.png" alt="Container.yml workflow - integration tests - Local Integration Testing" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 
 
**GitHub Artifacts for Production Integration Results**:

<img src="../images/5.6.15-prod-integration-results.png" alt="Container.yml workflow - integration tests - Artifacts" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 
 
**Production Integration Results: formatted XML**:

<img src="../images/5.6.16-integration-results-xml.png" alt="Container.yml workflow - integration tests - Artifact Results XML" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 


### **5.7 Automated Deployment Recovery (**`rollback-lightsail`**)**

**Objective**

The `rollback-lightsail` job implements automated recovery from unsuccessful production deployments and failed post-deployment integration tests.

Unlike preventive security controls that block artifacts before publication, this job operates after the deployment process has been initiated. Its objective is to restore the previous application image while preserving the existing production configuration.

Recovery is treated as a separate operational outcome. Successfully recovering the application does not convert the original failed release into a successful release.

#### **5.7.1 Execution architecture**

 <img src="../images/5.7.1-execution-arch.png" alt="Container.yml workflow - rollbacks - execution path" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

The recovery mechanism provides two levels of validation:

| Recovery level          | Purpose                                                                            |
| ----------------------- | ---------------------------------------------------------------------------------- |
| Infrastructure recovery | Restore an active Lightsail deployment and verify its health endpoint              |
| Application recovery    | Execute functional and security regression tests against the recovered application |

These responsibilities are deliberately separated into two jobs.

#### **5.7.2 Job configuration**

```yaml
rollback-lightsail:
  needs: [deploy-lightsail, integration-tests]

  if: >-
    ${{
      !cancelled() &&
      github.ref == 'refs/heads/main' &&
      needs.deploy-lightsail.outputs.deployed-version != '' &&
      needs.deploy-lightsail.outputs.previous-version != '' &&
      (
        needs.deploy-lightsail.result == 'failure' ||
        needs.integration-tests.result == 'failure'
      )
    }}

  runs-on: ubuntu-latest
  timeout-minutes: 25

  permissions:
    contents: read
    id-token: write
```

| Configuration                  | Purpose                                                        |
| ------------------------------ | -------------------------------------------------------------- |
| `needs`                        | Evaluates both deployment and integration testing outcomes     |
| `!cancelled()`                 | Prevents recovery execution following workflow cancellation    |
| Main branch restriction        | Limits automated recovery to the production workflow           |
| Deployment output requirements | Establishes the versions involved in recovery                  |
| Failure condition              | Initiates recovery following deployment or integration failure |
| 25-minute timeout              | Bounds recovery execution                                      |
| `id-token: write`              | Permits AWS authentication through OIDC                        |
| `contents: read`               | Limits repository access                                       |

The explicit status condition allows the job to execute following dependency failure rather than inheriting GitHub Actions' default success requirement.

#### **5.7.3 Recovery decision matrix**

| Deployment result | Integration result | Versions available | Recovery                                    |
| ----------------- | ------------------ | ------------------ | ------------------------------------------- |
| Success           | Success            | Yes                | Skipped                                     |
| Success           | Failure            | Yes                | Executed                                    |
| Failure           | Skipped            | Yes                | Executed                                    |
| Failure           | Skipped            | No                 | Skipped                                     |
| Skipped           | Skipped            | No                 | Skipped                                     |
| Cancelled         | Any                | Any                | Not executed when the workflow is cancelled |

This conditional structure prevents failures occurring before production deployment, such as vulnerability scanning or artifact signing failures, from unnecessarily triggering recovery.

It also prevents the workflow from attempting rollback without sufficient deployment identity information.

#### **5.7.4 Recovery environment**

```yaml
env:
  AWS_REGION: us-east-1
  SERVICE_NAME: securenotes-api
  CONTAINER_NAME: securenotes
  BASE_URL: https://securenotes-api.xb8nptj5vmv90.us-east-1.cs.amazonlightsail.com
  FAILED_VERSION: ${{ needs.deploy-lightsail.outputs.deployed-version }}
  PREVIOUS_VERSION: ${{ needs.deploy-lightsail.outputs.previous-version }}
```

The rollback job receives deployment metadata directly from `deploy-lightsail`.

| Variable           | Purpose                                             |
| ------------------ | --------------------------------------------------- |
| `AWS_REGION`       | Identifies the AWS deployment region                |
| `SERVICE_NAME`     | Identifies the Lightsail service                    |
| `CONTAINER_NAME`   | Identifies the application container to restore     |
| `BASE_URL`         | Public application health verification target       |
| `FAILED_VERSION`   | Deployment associated with the unsuccessful release |
| `PREVIOUS_VERSION` | Deployment active before the unsuccessful release   |

Passing explicit version identifiers is preferable to selecting the most recently created inactive deployment, which may not represent the correct recovery target.

#### **5.7.5 AWS authentication**

```yaml
- name: Configure AWS credentials using OIDC
  uses: aws-actions/configure-aws-credentials@dc15517bef6b1d2dbba9c6871a971c61ecfbc08e
  with:
    role-to-assume: arn:aws:iam::973750561741:role/github-actions-deploy
    aws-region: us-east-1
```

The recovery job uses the same IAM deployment role as the production deployment job.

Authentication is performed through GitHub Actions OIDC and temporary AWS credentials rather than persistent AWS access keys.

The action reference reflects the recently merged Dependabot update.

A separate recovery-specific IAM role could further distinguish deployment and recovery responsibilities, although both operations currently require similar Lightsail permissions.

#### **5.7.6 Shell safety and temporary configuration protection**

```shell
set -euo pipefail

umask 077
WORK_DIR=$(mktemp -d)
trap 'rm -rf "$WORK_DIR"' EXIT
```

The recovery procedure uses the same defensive shell configuration introduced during production deployment.

| Control     | Purpose                                                               |
| ----------- | --------------------------------------------------------------------- |
| `set -e`    | Terminates execution following unhandled command failures             |
| `set -u`    | Rejects references to undefined variables                             |
| `pipefail`  | Propagates failures occurring within command pipelines                |
| `umask 077` | Restricts access to newly created temporary files                     |
| `mktemp -d` | Creates an isolated temporary working directory                       |
| `trap`      | Attempts to remove temporary configuration files when the shell exits |

Lightsail deployment configuration may contain sensitive application environment variables, including database connection information and JWT signing configuration.

These temporary files are not uploaded as workflow artifacts.

#### **5.7.7 Deployment version validation**

Before interacting with the production service, the rollback script validates both deployment identifiers.

```shell
[[ "$FAILED_VERSION" =~ ^[0-9]+$ ]]
[[ "$PREVIOUS_VERSION" =~ ^[0-9]+$ ]]
test "$PREVIOUS_VERSION" -lt "$FAILED_VERSION"
```

These checks enforce the following requirements:

- Both deployment versions must be numeric.
- The recovery source must precede the unsuccessful deployment.
- Recovery must stop if the supplied metadata violates these assumptions.

| Previous version | Failed version | Result   |
| ---------------- | -------------- | -------- |
| 7                | 8              | Accepted |
| 8                | 8              | Rejected |
| 9                | 8              | Rejected |
| Invalid          | 8              | Rejected |

This prevents malformed or inconsistent deployment metadata from being used to select a recovery image.

#### **5.7.8 Inspect the current production deployment**

```shell
aws lightsail get-container-services \
  --service-name "$SERVICE_NAME" \
  --query 'containerServices[0]' \
  --output json > "$WORK_DIR/service.json"

CURRENT_VERSION=$(jq -r \
  '.currentDeployment.version' \
  "$WORK_DIR/service.json")
```

The rollback process retrieves the actual state of the production service rather than assuming the unsuccessful deployment is still active.

Before continuing, it enforces an additional state requirement:

```shell
jq -e '
  .currentDeployment.state == "ACTIVE"
  and .nextDeployment == null
' "$WORK_DIR/service.json" > /dev/null
```

This ensures an active deployment exists and no subsequent deployment is currently pending.

The purpose is to avoid interfering with an in-progress activation operation.

#### **5.7.9 Active deployment identity verification**

The current implementation distinguishes three recovery scenarios.

```shell
if [[ "$CURRENT_VERSION" == "$PREVIOUS_VERSION" ]]; then
  echo "Previous deployment remains active."
  echo "version=$PREVIOUS_VERSION" >> "$GITHUB_OUTPUT"
  exit 0
fi

if [[ "$CURRENT_VERSION" != "$FAILED_VERSION" ]]; then
  echo "::error::Unexpected active deployment version"
  exit 1
fi
```

| Previous version | Failed version | Active version | Action                     |
| ---------------- | -------------- | -------------- | -------------------------- |
| 7                | 8              | 7              | Retain previous deployment |
| 7                | 8              | 8              | Restore previous image     |
| 7                | 8              | 9              | Abort recovery             |
| 7                | 8              | 6              | Abort recovery             |

If Lightsail has already retained the previous deployment, creating another deployment is unnecessary. The workflow proceeds to validate the existing active application instead.

If an unrelated deployment is active, recovery terminates rather than overwriting it.

##### **Recovery decision architecture**

<img src="../images//5.7.9-ative-deployment-identtiy-verification.png" alt="Container.yml workflow - rollbacks - recovery decision architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

This is an important protection against stale workflow state and unintended deployment overwrites.

It is not, however, an atomic locking mechanism. External deployment changes occurring after the state inspection remain a residual risk.

#### **5.7.10 Retrieve the previous container image**

```shell
PREVIOUS_IMAGE=$(aws lightsail \
  get-container-service-deployments \
  --service-name "$SERVICE_NAME" \
  --query "deployments[?version==\`$PREVIOUS_VERSION\` && state=='INACTIVE'].containers.securenotes.image | [0]" \
  --output text)

if [[ -z "$PREVIOUS_IMAGE" || "$PREVIOUS_IMAGE" == "None" ]]; then
  echo "::error::Previous deployment image unavailable"
  exit 1
fi
```

The query retrieves the image reference associated with the explicitly identified previous deployment.

It requires the historical deployment to be in the `INACTIVE` state when a replacement recovery deployment is needed.

The implementation does not rebuild the previous image, generate a new image tag, or select an arbitrary historical release.

Instead, it relies on the previously published container image remaining available in Amazon ECR.

This establishes a direct relationship between artifact retention, tag immutability, and operational recovery.

#### **5.7.11 Preserve the current production configuration**

```shell
jq \
  --arg name "$CONTAINER_NAME" \
  --arg image "$PREVIOUS_IMAGE" \
  '.currentDeployment.containers |
   .[$name].image = $image' \
  "$WORK_DIR/service.json" \
  > "$WORK_DIR/containers.json"

jq -e '.currentDeployment.publicEndpoint' \
  "$WORK_DIR/service.json" \
  > "$WORK_DIR/endpoint.json"
```

The recovery procedure changes only the application image within the current container configuration.

| Configuration element         | Recovery behavior                          |
| ----------------------------- | ------------------------------------------ |
| Container image               | Restored from previous deployment          |
| Environment variables         | Preserved from current deployment          |
| Database connection           | Preserved                                  |
| JWT signing configuration     | Preserved                                  |
| Container ports               | Preserved                                  |
| Public endpoint configuration | Preserved                                  |
| Database contents             | Unchanged by the rollback operation itself |

##### **Image-only rollback architecture**

<img src="../images/5.7.11-preserve-current-prod-configs.png" alt="Container.yml workflow - rollbacks - image-only rollback architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

Recovery combines the previous application image with the current production configuration.

**This is an application image rollback, not a complete infrastructure or database rollback.**

That distinction is deliberate. Reintroducing historical environment variables could restore obsolete credentials or discard configuration changes that should remain in effect.

The trade-off is that an older application image must remain compatible with the current configuration and database schema.

#### **5.7.12 Create the recovery deployment**

```shell
if ! VERSION=$(aws lightsail \
  create-container-service-deployment \
  --service-name "$SERVICE_NAME" \
  --containers "file://$WORK_DIR/containers.json" \
  --public-endpoint "file://$WORK_DIR/endpoint.json" \
  --query 'containerService.nextDeployment.version || containerService.currentDeployment.version' \
  --output text \
  2>"$WORK_DIR/rollback-error.log"); then

  echo "::error::Rollback submission failed"
  exit 1
fi
```

The rollback operation submits a new Lightsail deployment using the reconstructed container configuration.

A successful recovery does not reactivate the historical deployment version itself. Instead, Lightsail creates a new deployment containing the previous application image.

The returned version is subsequently validated:

```shell
[[ "$VERSION" =~ ^[0-9]+$ ]]
test "$VERSION" -gt "$FAILED_VERSION"

echo "version=$VERSION" >> "$GITHUB_OUTPUT"
```

This ensures that the recovery operation has produced a deployment identifier newer than the unsuccessful release.

##### **Deployment version progression**

<img src="../images/5.7.12-deployment-version-progression.png" alt="Container.yml workflow - rollbacks - Deployment version progression" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

This preserves deployment history and supports subsequent investigation.

#### **5.7.13 Wait for recovery deployment activation**

The recovery job uses a bounded polling mechanism similar to the production deployment job.

```shell
for attempt in $(seq 1 60); do
  STATE=$(aws lightsail \
    get-container-service-deployments \
    --service-name "$SERVICE_NAME" \
    --query "deployments[?version==\`$VERSION\`].state | [0]" \
    --output text)

  echo "Attempt $attempt: recovery version $VERSION is $STATE"

  case "$STATE" in
    ACTIVE)
      echo "Recovery deployment active"
      exit 0
      ;;
    FAILED|INACTIVE)
      echo "::error::Recovery deployment unsuccessful"
      exit 1
      ;;
  esac

  sleep 15
done

echo "::error::Recovery deployment timed out"
exit 1
```

| Parameter                    | Configuration                       |
| ---------------------------- | ----------------------------------- |
| Maximum polling attempts     | 60                                  |
| Polling interval             | 15 seconds                          |
| Nominal polling window       | 15 minutes, plus API execution time |
| Successful terminal state    | `ACTIVE`                            |
| Unsuccessful terminal states | `FAILED`, `INACTIVE`                |
| Overall job timeout          | 25 minutes                          |

The polling mechanism evaluates the specific recovery deployment version rather than simply checking whether any deployment is active.

This prevents an unrelated active deployment from satisfying the recovery activation requirement.

#### **5.7.14 Verify recovered application health**

```shell
curl --fail --silent --show-error \
  --retry 5 \
  --retry-delay 5 \
  --retry-all-errors \
  --max-time 10 \
  "$BASE_URL/health" |
  jq -e '.status == "healthy"'
```

Infrastructure activation alone does not establish application availability.

The recovery job therefore performs an additional HTTP request against the public HTTPS endpoint and evaluates its JSON response.

The expected result is:

```json
{
  "status": "healthy"
}
```

This establishes two distinct recovery requirements:

| Verification               | What it establishes                                               |
| -------------------------- | ----------------------------------------------------------------- |
| Lightsail deployment state | The selected recovery deployment reached `ACTIVE`                 |
| Public HTTPS health check  | The application responds successfully through its public endpoint |

Neither verification independently establishes that database operations or authorization controls are functioning correctly. Those responsibilities belong to the subsequent `rollback-verification` job.

#### **5.7.15 Recovery evidence and GitHub Actions summary**

Following successful deployment recovery and health verification, the workflow publishes a structured Markdown summary to `$GITHUB_STEP_SUMMARY`.

An example based on the controlled rollback exercise is shown below.

##### **SecureNotes Deployment Recovery**

| Failed deployment       | 8      |
| ----------------------- | ------ |
| Previous release        | 7      |
| Active recovery version | 9      |
| Recovery health check   | Passed |
| Original release        | Failed |

Notice that the summary explicitly distinguishes recovery success from release success.

The original release remains classified as unsuccessful, even when application availability has been restored.

#### **5.7.16 Security considerations**

| Security consideration               | Implemented control                                           |
| ------------------------------------ | ------------------------------------------------------------- |
| Unauthorized production modification | AWS IAM and OIDC authentication                               |
| Excessive credential persistence     | Temporary AWS session credentials                             |
| Malformed deployment metadata        | Numeric version validation                                    |
| Incorrect recovery target            | Explicit previous deployment identifier                       |
| Concurrent deployment interference   | Pending deployment state validation                           |
| Unrelated deployment overwrite       | Active version comparison                                     |
| Artifact substitution                | Reliance on previously published immutable image tags         |
| Configuration disclosure             | Restricted temporary files                                    |
| Obsolete credential restoration      | Preservation of current environment variables                 |
| Unbounded recovery execution         | Polling limits and job timeout                                |
| False infrastructure recovery        | Exact deployment version polling                              |
| False application recovery           | Public health verification and subsequent integration testing |
| Loss of failure evidence             | Original workflow failure status preserved                    |

#### **5.7.17 Limitations and residual risk**

| Limitation                                     | Implication                                                                   |
| ---------------------------------------------- | ----------------------------------------------------------------------------- |
| Previous image availability                    | Recovery depends on the previous image remaining accessible in ECR            |
| No independent recovery signature verification | The previous image is not cryptographically reverified during rollback        |
| No vulnerability reassessment                  | Historical images may contain newly discovered vulnerabilities                |
| Image-only recovery                            | Infrastructure configuration changes are not reversed                         |
| Database schema compatibility                  | Older application versions may not support newer schemas                      |
| No database restoration                        | Corrupted or modified database records are not recovered                      |
| Shared AWS deployment role                     | Deployment and recovery operations use the same IAM identity                  |
| Non-atomic state inspection                    | An external deployment could occur between inspection and recovery submission |
| Missing deployment outputs                     | Some deployment failures require manual intervention                          |
| Workflow cancellation                          | Automatic recovery does not execute after workflow cancellation               |
| Recovery failure                               | No additional automated rollback is attempted                                 |
| Availability guarantees                        | Zero downtime has not been established                                        |
| Success-only recovery summary                  | Failed recovery attempts rely primarily on workflow logs                      |

**Potential hardening improvements**

There are several improvements that could strengthen recovery assurance without substantially redesigning the deployment architecture.

| Improvement                                                                                      | Benefit                                                               | Effort   |
| ------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------- | -------- |
| Validate that the named current container exists before modifying it                             | Prevent accidental construction of incomplete container configuration | Low      |
| Replace hardcoded `securenotes` in the historical image query with the configured container name | Eliminate duplicated configuration                                    | Low      |
| Publish a recovery outcome summary even on failure                                               | Improve operational visibility                                        | Low      |
| Verify previous image availability in ECR before submitting recovery                             | Detect unavailable artifacts earlier                                  | Low      |
| Record the previous image reference and recovery deployment version as explicit evidence         | Improve traceability                                                  | Low      |
| Reassess historical image vulnerabilities                                                        | Avoid restoring known vulnerable releases                             | Moderate |
| Reverify historical artifact identity and provenance                                             | Increase recovery supply-chain assurance                              | Moderate |
| Add database migration compatibility requirements                                                | Reduce application rollback incompatibility                           | Moderate |
| Implement external deployment coordination                                                       | Reduce concurrent modification risk                                   | High     |

These are proposed improvements, not implemented controls.

#### **5.7.18 NIST SSDF alignment**

The recovery mechanism contributes toward the following practices in [NIST SP 800-218, SSDF Version 1.1](https://csrc.nist.gov/pubs/sp/800/218/final?).



| Practice | Application                                                                    |
| -------- | ------------------------------------------------------------------------------ |
| PO.3     | Automated deployment recovery toolchain                                        |
| PO.4     | Explicit criteria for recovery validation                                      |
| PS.1     | Controlled access to production deployment operations                          |
| PS.3     | Retention and reuse of historical release artifacts                            |
| RV.2     | Supports operational risk mitigation through restoration of an earlier release |

Rollback can mitigate exposure to a defective release, but it does not necessarily eliminate the underlying vulnerability. Root-cause analysis and permanent remediation remain separate responsibilities.

These mappings represent contributions toward SSDF practices rather than complete compliance.

#### **5.7.19 Supporting evidence**

A controlled rollback exercise was performed using a temporary workflow mechanism that intentionally failed the release verification stage after successful production integration testing.

The workflow then successfully executed both recovery jobs.

[GitHub Actions: Controlled rollback exercise](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/actions/runs/48502382416?utm_source=chatgpt.com)

<img src="../images/5.7.19-rollback-exercise.png" alt="Container.yml workflow - rollbacks - Controlled Rollback Exercise" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:200px"> 

**Overall workflow: Failure**

Verified historical workflow job outcomes. The release failed as intended while recovery succeeded.

**Intentional Relase Failure**:

<img src="../images/5.7.19-intentional-release-failure.png" alt="Container.yml workflow - rollbacks - intentional release failure" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Restore previous image**:

<img src="../images/5.7.19-restore-previous-container-image.png" alt="Container.yml workflow - rollbacks - restore previous image" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  
 
**Wait for recovery deployment**:

<img src="../images/5.7.19-wait-for-recovery-deployment.png" alt="Container.yml workflow - rollbacks - wait for recovery deployment" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Verify recovered application health**: 

<img src="../images/5.7.19-recovered-application-health.png" alt="Container.yml workflow - rollbacks - recovered health" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 
  
 **Deployed versions history**:  

<img src="../images/5.7.19-deployment-versions.png" alt="Container.yml workflow - rollbacks - execution path" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">   


### **5.8 Post-Rollback Integration Testing (**`rollback-verification`**)**

**Objective**

The `rollback-verification` job establishes whether the recovered application satisfies the functional and security regression requirements used during ordinary production deployment verification.

Restoring application availability is insufficient if authentication, authorization, database operations, or session invalidation controls no longer behave correctly.

#### **5.8.1 Execution architecture**

<img src="../images/5.8.1-execution-arch.png" alt="Container.yml workflow - rollbacks - execution path" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

#### **5.8.2 Job configuration**

```yaml
rollback-verification:
  needs: rollback-lightsail

  if: >-
    ${{
      !cancelled() &&
      needs.rollback-lightsail.result == 'success' &&
      github.ref == 'refs/heads/main'
    }}

  runs-on: ubuntu-latest
  timeout-minutes: 10

  permissions:
    contents: read
```

The recovery verification job is permitted to execute only after successful infrastructure recovery.

Unlike `rollback-lightsail`, it does not require AWS authentication or infrastructure modification permissions.

The separation implements least privilege by limiting the recovery testing job to application-level operations.

#### **5.8.3 Prepare the testing environment**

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
  run: python -m pip install -r requirements-integration.txt
```

The recovery job uses the same Python version and dependency specification as the ordinary production integration testing job.

This reduces differences between the two verification environments.

Recent integration testing improvements introduced explicit direct dependency versions, improving reproducibility compared with installing the latest available versions during every workflow execution.

#### **5.8.4 Authentication rate-limit consideration**

```yaml
- name: Allow authentication rate limits to reset
  run: sleep 60
```

SecureNotes limits authentication requests to five login attempts per minute.

Because recovery verification may immediately follow unsuccessful production integration testing, repeated authentication requests could produce HTTP 429 responses unrelated to an application defect.

The workflow introduces a 60-second delay to allow the existing login rate-limit window to expire.

This reduces the likelihood of false recovery failures, although it does not guarantee that other requests will not consume the available rate-limit allowance.

#### **5.8.5 Execute recovery integration tests**

```yaml
- name: Verify recovered application
  env:
    SECURENOTES_BASE_URL: https://securenotes-api.xb8nptj5vmv90.us-east-1.cs.amazonlightsail.com
    INTEGRATION_OWNER_PASSWORD: ${{ secrets.INTEGRATION_OWNER_PASSWORD }}
    INTEGRATION_OTHER_PASSWORD: ${{ secrets.INTEGRATION_OTHER_PASSWORD }}
  run: |
    python -m pytest integration/ -v \
      --junitxml=recovery-results.xml
```

The recovery job deliberately reuses the ordinary production integration suite rather than maintaining an independent set of recovery tests.

| Verification                     | Production integration | Recovery integration |
| -------------------------------- | ---------------------- | -------------------- |
| Public application health        | ✓                      | ✓                    |
| HTTP security headers            | ✓                      | ✓                    |
| Missing JWT rejection            | ✓                      | ✓                    |
| Malformed JWT rejection          | ✓                      | ✓                    |
| JWT revocation                   | ✓                      | ✓                    |
| Note lifecycle                   | ✓                      | ✓                    |
| Cross-user ownership enforcement | ✓                      | ✓                    |
| JUnit reporting                  | ✓                      | ✓                    |

This approach reduces test duplication and ensures that the recovered application is evaluated against the same acceptance criteria as a newly deployed application.

#### **5.8.6 Structured recovery evidence**

```yaml
- name: Upload recovery test results
  if: always()
  uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
  with:
    name: rollback-verification-results
    path: recovery-results.xml
    retention-days: 30
    if-no-files-found: warn
```

The recovery verification job retains structured Pytest results using JUnit XML.

| Property                | Configuration                   |
| ----------------------- | ------------------------------- |
| Report format           | JUnit XML                       |
| Report filename         | `recovery-results.xml`          |
| Artifact name           | `rollback-verification-results` |
| Retention               | 30 days                         |
| Upload condition        | `always()`                      |
| Missing report behavior | Warning                         |

The artifact upload is attempted even when integration tests fail, preserving information needed for investigation.

A missing report generates a warning rather than introducing a separate failure condition. The original test execution status remains authoritative.

#### **5.8.7 Recovery verification summary**

```yaml
- name: Publish recovery verification summary
  if: always()
  env:
    JOB_STATUS: ${{ job.status }}
  run: |
    {
      echo "### Post-Rollback Integration Testing"
      echo ""
      echo "Recovery verification: $JOB_STATUS"
      echo "Original release: Failed"
    } >> "$GITHUB_STEP_SUMMARY"
```

Unlike the infrastructure recovery summary, this summary is configured to execute regardless of preceding step success or failure, subject to runner availability.

##### **Post-Rollback Integration Testing**

|Description|Completion| 
|--|--|
|Recovery verification|success
|Original release|failed

The two outcomes are deliberately retained independently.

#### **5.8.8 Combined deployment and recovery decision matrix**

| Deployment | Integration | Rollback | Recovery tests | Interpretation                                  |
| ---------- | ----------- | -------- | -------------- | ----------------------------------------------- |
| Pass       | Pass        | Skipped  | Skipped        | Successful release                              |
| Pass       | Fail        | Pass     | Pass           | Failed release, verified recovery               |
| Pass       | Fail        | Pass     | Fail           | Failed release, application recovery unverified |
| Pass       | Fail        | Fail     | Skipped        | Failed release, recovery unsuccessful           |
| Fail       | Skipped     | Pass     | Pass           | Failed deployment, verified recovery            |
| Fail       | Skipped     | Skipped  | Skipped        | Recovery prerequisites unavailable              |

The final row may require manual investigation even if the previous deployment remains active.

A successful recovery does not change the failed status of the original deployment workflow.

#### **5.8.9 Security considerations**

| Security consideration               | Implemented control                                   |
| ------------------------------------ | ----------------------------------------------------- |
| Excessive infrastructure permissions | Read-only repository access; no AWS credentials       |
| Production credential isolation      | Dedicated integration account secrets                 |
| Unauthorized resource access         | Cross-account ownership testing                       |
| Authentication bypass                | JWT rejection testing                                 |
| Improper session termination         | Token revocation testing                              |
| Data integrity                       | Note lifecycle and ownership assertions               |
| Test environment inconsistency       | Shared integration suite and dependency specification |
| False test success                   | Required target configuration                         |
| Loss of test evidence                | JUnit XML artifact retention                          |
| Misleading release status            | Explicit separation of release and recovery outcomes  |

#### **5.8.10 Limitations and residual risk**

| Limitation                                | Implication                                                       |
| ----------------------------------------- | ----------------------------------------------------------------- |
| Current tests against historical software | Older releases may not support newly introduced test requirements |
| Shared production testing accounts        | Recovery tests depend on account availability                     |
| Persistent database                       | Application recovery does not restore historical database state   |
| Partial dependency pinning                | Transitive testing dependencies may change                        |
| Missing report warning                    | Evidence availability is not independently enforced               |
| Limited test coverage                     | Passing tests do not establish complete application security      |
| No subsequent automatic recovery          | Failed recovery verification requires manual intervention         |

The first limitation is particularly important. The workflow checks out tests from the current workflow revision, not necessarily the revision associated with the restored image.

For example, if a future release introduces a new security header and its corresponding assertion, the previous application image might fail recovery verification because it does not implement that newly introduced control.

This introduces a trade-off between backward compatibility and enforcing current security requirements.

#### **5.8.11 NIST SSDF alignment**

| Practice | Application                                                          |
| -------- | -------------------------------------------------------------------- |
| PO.3     | Automated recovery verification toolchain                            |
| PO.4     | Consistent acceptance criteria and retained assessment evidence      |
| PW\.8    | Functional and security testing of executable software               |
| RV.1     | Identification of observable weaknesses in the recovered application |
| RV.2     | Verification supporting operational risk mitigation                  |

These are partial mappings to SSDF Version 1.1 rather than assertions of complete compliance.

#### **5.8.12 Supporting evidence**

The controlled recovery exercise successfully executed the original production integration suite following restoration of the previous application image.

[GitHub Actions: Successful rollback verification](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/actions/runs/48502382416/job/149004401751?utm_source=chatgpt.com)

**Recovery Rate Limit**:

<img src="../images/5.8.12-recovery-rate-limit-delay.png" alt="Container.yml workflow - rollbacks - rate limit delay" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Verify Recovered Application**:

<img src="../images/5.8.12-verify-recovered-application.png" alt="Container.yml workflow - rollbacks - verify recovered application" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Publish Recovery Verfication Summary**:

<img src="../images/5.8.12-publish-recovery-verification-summary.png" alt="Container.yml workflow - rollbacks - rate limit delay" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 
     |

The historical exercise predates the recent introduction of pinned integration dependencies, dedicated account fixtures, and JUnit XML reporting. It therefore establishes successful operation of the original recovery mechanism, but does not independently verify those newer enhancements during recovery.
 

## **6. Artifact Identity and Traceability**

### **6.1 Objective**

The SecureNotes container delivery pipeline establishes a traceable relationship between source code, container construction, cryptographic verification, registry publication, production deployment, and operational recovery.

Each stage produces or consumes identifiers that connect the application artifact to its origin and deployment history.

The objective is to establish:

- Which source revision initiated a release.
- Which container artifact was constructed and assessed.
- Which artifact was signed and verified.
- Which image was published to Amazon ECR.
- Which Lightsail deployment received that image.
- Whether the deployed application passed production validation.
- Which previous image was restored if recovery became necessary.

### **6.2 End-to-end artifact identity architecture**


<img src="../images/6.1-execution-path.png" alt="Container.yml workflow execution path" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  

The pipeline changes its primary identifier as the artifact progresses through different systems. A Git commit identifies source code, an image digest identifies container content, and a Lightsail deployment version identifies a particular deployment operation.

These identifiers are related, but they are not interchangeable.

### **6.3 Artifact identity inventory**

| Identifier                   | Origin              | Purpose                                                                  |
| ---------------------------- | ------------------- | ------------------------------------------------------------------------ |
| Git commit SHA               | GitHub repository   | Identifies the source revision                                           |
| Workflow run ID              | GitHub Actions      | Identifies a workflow execution                                          |
| Workflow run attempt         | GitHub Actions      | Distinguishes repeated execution attempts                                |
| Build tag                    | Build job           | Distinguishes individual container builds                                |
| GHCR digest                  | Container registry  | Identifies the published container manifest                              |
| Cosign signature             | Signing job         | Associates the artifact digest with a cryptographic signer identity      |
| Provenance attestation       | GitHub Actions      | Provides signed information concerning artifact origin and build context |
| Docker image ID              | Local Docker engine | Identifies the image configuration                                       |
| ECR image tag                | Publication job     | Identifies the named deployment artifact                                 |
| ECR digest                   | Amazon ECR          | Identifies the destination container manifest                            |
| Lightsail deployment version | AWS Lightsail       | Identifies a deployment operation                                        |
| Previous deployment version  | Deployment job      | Identifies the recovery source                                           |
| Recovery deployment version  | Recovery job        | Identifies a newly submitted recovery operation                          |
| JUnit XML report             | Pytest              | Records application verification results                                 |

No single identifier provides complete lifecycle traceability. The relationship between identifiers establishes the audit trail.

### **6.4 Source identity and unique build identification**

The build job constructs the initial image reference using three GitHub Actions identifiers.

```yaml
env:
  IMAGE: ghcr.io/${{ github.repository }}:${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}
```

The tag follows this structure:

```text
<commit-sha>-<workflow-run-id>-<run-attempt>
```

**Build tag: `7bf22d0c…bc5957-48501356966-1`**
|Item|Description|Section
|--|--|--|
|**Commit SHA**|Source code identity|7bf22d0c…bc5957
|**Workflow run ID**|Individual pipeline execution|48501356966
|**Run attempt**|Individual execution attempt|1

This design was introduced after a controlled recovery exercise exposed a conflict between commit-based tagging and ECR tag immutability.

A single source revision may produce multiple container artifacts when rebuilt because dependencies, base images, build metadata, and other inputs can change.

Therefore:

**Source code identity does not establish binary artifact identity.**

Including the workflow run and attempt identifiers prevents separately constructed artifacts from unintentionally competing for the same immutable ECR tag.

### **6.5 Immutable artifact identification**

After publishing the image to GHCR, the workflow resolves its repository digest.

```shell
IMAGE_REF=$(docker inspect \
  --format='{{index .RepoDigests 0}}' "$IMAGE")

IMAGE_REPO="${IMAGE_REF%@*}"
DIGEST="${IMAGE_REF##*@}"

test -n "$IMAGE_REPO"
[[ "$DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]]
```

The resulting reference takes the form:

```
ghcr.io/gloomy-penguin-kim/devsecops-secure-notes@sha256:<digest>
```

Unlike a tag, a digest identifies specific content.

The workflow subsequently uses this digest-addressed reference for signing, provenance generation, cryptographic verification, and retrieval of the verified GHCR artifact.

| Operation                     | Identity mechanism |
| ----------------------------- | ------------------ |
| Initial construction          | Unique build tag   |
| Initial publication           | Unique build tag   |
| Cosign signing                | GHCR digest        |
| Provenance generation         | GHCR digest        |
| Signature verification        | GHCR digest        |
| Provenance verification       | GHCR digest        |
| Retrieval for ECR publication | GHCR digest        |

This reduces the risk of a mutable tag being redirected between artifact verification and retrieval.

### **6.6 Artifact identity versus artifact trust**

An artifact digest establishes content identity, but does not independently establish whether the artifact is authorized or trustworthy.

| Mechanism                | Question answered                                              |
| ------------------------ | -------------------------------------------------------------- |
| Git commit SHA           | Which source revision?                                         |
| Build tag                | Which build execution?                                         |
| Image digest             | Which container content?                                       |
| Cosign signature         | Was this artifact signed by the expected identity?             |
| Provenance attestation   | What signed information describes the artifact's origin?       |
| Vulnerability assessment | What known vulnerabilities were identified?                    |
| Integration testing      | Does the deployed application satisfy the tested requirements? |

These mechanisms provide complementary rather than interchangeable assurances.

For example, a correctly signed artifact could still contain vulnerabilities. An artifact with no detected fixable HIGH or CRITICAL vulnerabilities could still originate from an unauthorized build process.

The SecureNotes pipeline therefore combines artifact identification, vulnerability assessment, cryptographic verification, and application testing.

### **6.7 Identity preservation across registries**

The `publish-ecr` job retrieves the previously verified GHCR image by digest.

```shell
docker pull "${GHCR_IMAGE}"
```

It then publishes the image to Amazon ECR using the original build tag.

```shell
docker tag "$GHCR_IMAGE" "$ECR_IMAGE"
docker push "$ECR_IMAGE"
```

The workflow independently resolves the destination registry digest after publication.

#### **Identity comparison matrix**

| Comparison                                              | Implemented? |
| ------------------------------------------------------- | ------------ |
| GHCR digest against signature subject                   | Yes          |
| GHCR digest against provenance subject                  | Yes          |
| Expected signing workflow identity                      | Yes          |
| Existing ECR image ID against verified GHCR image ID    | Yes          |
| Newly pushed ECR image ID against GHCR image ID         | No           |
| Independent signature verification against ECR artifact | No           |
| Explicit comparison of GHCR and ECR manifest digests    | No           |
| Runtime image digest verification                       | No           |

When an ECR image already exists under the expected immutable tag, the workflow compares the Docker image IDs.

```shell
EXPECTED_ID=$(docker image inspect \
  --format '{{.Id}}' "$GHCR_IMAGE")

ACTUAL_ID=$(docker image inspect \
  --format '{{.Id}}' "$ECR_IMAGE")

if [[ "$EXPECTED_ID" != "$ACTUAL_ID" ]]; then
  echo "::error::ECR image does not match verified GHCR image"
  exit 1
fi
```

This comparison evaluates the image configuration identity. It is not equivalent to independent verification of the entire destination manifest, signature, or provenance attestation.

The current pipeline transfers the application image to ECR but does not explicitly copy its associated Cosign signatures and provenance attestations.

This represents a remaining boundary in end-to-end cryptographic assurance.

### **6.8 Job output propagation**

GitHub Actions job outputs establish the data dependencies connecting artifact construction, publication, deployment, and recovery.

| Producer             | Output             | Consumer                                |
| -------------------- | ------------------ | --------------------------------------- |
| `build-scan-publish` | `image-repo`       | Signing, verification, publication      |
| `build-scan-publish` | `digest`           | Signing, verification, publication      |
| `build-scan-publish` | `build-tag`        | ECR publication                         |
| `publish-ecr`        | `image-ref`        | Available as immutable ECR identity     |
| `publish-ecr`        | `image-tag`        | Lightsail deployment                    |
| `deploy-lightsail`   | `deployed-version` | Recovery job                            |
| `deploy-lightsail`   | `previous-version` | Recovery job                            |
| Rollback step        | `version`          | Recovery activation polling and summary |

<img src="../images/6.8-image.png" alt="Container.yml workflow - rollbacks - execution path" style="background-color: #ffffff; padding: 10px; border-radius: 6px;"> 

Job outputs communicate artifact identifiers between trusted workflow stages. They do not themselves constitute cryptographic evidence.

### **6.9 Production deployment identity**

The publication job produces both a tag-addressed and digest-addressed ECR image reference.

However, the current Lightsail deployment job consumes the tag-addressed output:

```yaml
ECR_IMAGE: ${{ needs.publish-ecr.outputs.image-tag }}
```

The production deployment therefore relies on the uniqueness and immutability of the ECR tag.

Lightsail subsequently assigns a deployment version, which becomes an additional operational identifier.

| Identity layer     | Purpose                       |
| ------------------ | ----------------------------- |
| Git commit         | Source revision               |
| Image digest       | Container content             |
| ECR immutable tag  | Named deployment artifact     |
| Lightsail version  | Deployment operation          |
| Integration report | Observed application behavior |

The current health endpoint returns application health information, but does not expose the commit SHA or running image digest.

Consequently, production integration testing verifies application behavior at the expected endpoint without independently establishing the exact artifact identity serving each request.

### **6.10 Recovery traceability**

Automated recovery preserves the relationship between the unsuccessful release and the previous application image.

The following example reflects the historical controlled rollback exercise.

<img src="../images/5.7.12-deployment-version-progression.png" alt="Container.yml workflow - rollbacks - execution path" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

The recovery deployment retains a distinct version number even though it restores an existing application image.

This supports incident reconstruction by preserving separate records for the original release, unsuccessful release, and recovery operation.

Historical evidence: [Controlled rollback workflow](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/actions/runs/48502382416?utm_source=chatgpt.com).

### **6.11 Traceability limitations**

| Limitation                                      | Implication                                                                     |
| ----------------------------------------------- | ------------------------------------------------------------------------------- |
| Unpinned build inputs                           | Identical commits may produce different container artifacts                     |
| No independent post-push ECR content comparison | Destination artifact equivalence is not explicitly revalidated after a new push |
| Signature and attestation transfer              | Cryptographic evidence remains associated primarily with the GHCR artifact      |
| Tag-based deployment                            | Deployment assurance depends on ECR tag immutability                            |
| No runtime release identity                     | Integration testing cannot independently identify the running image digest      |
| Historical image verification                   | Recovery does not independently reverify the restored image                     |
| Distributed evidence                            | Reconstructing a release requires information from multiple systems             |

A consolidated release manifest could address several of these limitations by retaining the source revision, workflow identifiers, registry digests, verification outcomes, deployment version, and integration testing results in one structured record.

This is a proposed enhancement rather than an implemented control.

## **7. Security Evidence and Retention**

### **7.1 Objective**

Security controls provide greater assurance when their execution produces evidence that can be independently reviewed.

The SecureNotes container workflow generates several forms of evidence throughout the release lifecycle, including vulnerability assessment reports, cryptographic signatures, provenance attestations, deployment records, and application verification results.

These records support security assessment, incident investigation, release reconstruction, and operational recovery.

### **7.2 Security evidence architecture**

<img src="../images/7.2-image.png" alt="Container.yml workflow -
Security Evident Architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

Evidence is distributed across several systems rather than maintained in a single centralized security repository.

### **7.3 Evidence inventory**

| Evidence                         | Producing job           | Storage location                    |
| -------------------------------- | ----------------------- | ----------------------------------- |
| Dockerfile linting results       | `build-scan-publish`    | Workflow logs                       |
| Container smoke test results     | `build-scan-publish`    | Workflow logs                       |
| Trivy vulnerability report       | `build-scan-publish`    | GitHub Actions artifact             |
| Vulnerability assessment summary | `build-scan-publish`    | Workflow summary                    |
| Container image digest           | `build-scan-publish`    | GHCR and workflow logs              |
| Cosign signature                 | `sign-attest`           | GHCR and Sigstore infrastructure    |
| Build provenance                 | `sign-attest`           | GitHub attestation records and GHCR |
| Signature verification results   | `verify`                | Workflow logs                       |
| Provenance verification results  | `verify`                | Workflow logs                       |
| ECR publication metadata         | `publish-ecr`           | ECR and workflow summary            |
| Production deployment metadata   | `deploy-lightsail`      | Lightsail and workflow summary      |
| Production integration results   | `integration-tests`     | JUnit XML artifact and logs         |
| Recovery deployment metadata     | `rollback-lightsail`    | Lightsail and workflow summary      |
| Recovery integration results     | `rollback-verification` | JUnit XML artifact and logs         |

### **7.4 Explicit artifact retention policies**

The workflow currently defines three dedicated security evidence artifacts.


| Workflow             | Evidence artifact                      | Retention | Missing file behavior |
| -------------------- | -------------------------------------- | --------- | --------------------- |
| `security.yml`       | CycloneDX SBOM                         | 90 days   | Error                 |
| `security.yml`       | Checkov and OPA infrastructure reports | 30 days   | Warning               |
| `security.yml`       | Trivy container vulnerability report   | 30 days   | Warning               |
| `security.yml`       | OWASP ZAP HTML and JSON reports        | 14 days   | Error                 |
| `container.yml`      | Production image vulnerability report  | 30 days   | Warning               |
| `container.yml`      | Production integration JUnit XML       | 30 days   | Warning               |
| `container.yml`      | Recovery verification JUnit XML        | 30 days   | Warning               |
| `terraform-plan.yml` | Authenticated Terraform OPA assessment | 30 days   | Warning               |

#### **Exact artifact filenames**

For documentation purposes, these are the actual filenames retained by each artifact.  

| Artifact name                           | Retained files                                                 |
| --------------------------------------- | -------------------------------------------------------------- |
| `sbom`                                  | `sbom.json`                                                    |
| `infrastructure-security-reports`       | `checkov-report.json`, `opa-report.txt`, `opa-violations.json` |
| `trivy-vulnerability-report`            | `trivy-report.json`                                            |
| `zap-report`                            | `zap-report.html`, `zap-report.json`                           |
| `production-integration-results`        | `integration-results.xml`                                      |
| `rollback-verification-results`         | `recovery-results.xml`                                         |
| `authenticated-terraform-policy-report` | `opa-report.txt`, `opa-violations.json`                        |

### **7.5 Preservation of failed assessment evidence**

Each of the three artifact upload steps uses:

```yaml
if: always()
```

This allows the workflow to attempt evidence preservation following unsuccessful security assessment or application testing.

For example:

```yaml
- name: Upload integration test results
  if: always()
  uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
  with:
    name: production-integration-results
    path: integration-results.xml
    retention-days: 30
    if-no-files-found: warn
```

Preserving unsuccessful assessment results is particularly important because those results may explain why publication was blocked or why production recovery was initiated.

| Scenario                              | Evidence behavior                       |
| ------------------------------------- | --------------------------------------- |
| Assessment succeeds                   | Upload attempted                        |
| Assessment identifies vulnerabilities | Upload attempted if the step is reached |
| Integration assertion fails           | JUnit report upload attempted           |
| Report generation fails               | Missing artifact warning                |
| Runner terminates unexpectedly        | Evidence preservation not guaranteed    |

Evidence preservation does not override the original assessment outcome.

The current workflow permits missing reports to generate warnings rather than independently failing the associated job. This represents a distinction between enforcing security criteria and enforcing evidence availability.

### **7.6 Human-readable versus machine-readable evidence**

The pipeline produces evidence intended for both human investigation and automated processing.

| Evidence format     | Primary use                           |
| ------------------- | ------------------------------------- |
| Workflow logs       | Detailed troubleshooting              |
| Markdown summaries  | Rapid human review                    |
| Trivy JSON          | Automated vulnerability analysis      |
| JUnit XML           | Structured test result analysis       |
| Signed attestations | Cryptographic provenance verification |
| Registry digests    | Artifact identification               |
| Deployment history  | Operational reconstruction            |

Machine-readable evidence provides a foundation for future integration with security dashboards and automated assessment systems.

For example, JUnit XML reports could be processed to identify recurring integration failures, while Trivy reports could support analysis of vulnerability trends across releases.

Such historical aggregation is not currently implemented within `container.yml`.

### **7.7 Evidence confidentiality**

Security evidence can itself contain sensitive information.

The workflow must therefore balance auditability with the protection of credentials and production configuration.

| Sensitive information                      | Implemented protection                          |
| ------------------------------------------ | ----------------------------------------------- |
| GitHub authentication token                | Passed to Docker through standard input         |
| AWS credentials                            | Temporary OIDC-authenticated sessions           |
| Production database connection information | Restricted temporary configuration files        |
| JWT signing configuration                  | Preserved without intentionally printing values |
| Integration account passwords              | GitHub Actions secrets                          |
| Production configuration JSON              | Not uploaded as workflow artifacts              |
| Deployment error output                    | Redirected to restricted temporary files        |

Temporary production configuration is protected through:

```shell
umask 077
WORK_DIR=$(mktemp -d)
trap 'rm -rf "$WORK_DIR"' EXIT
```

Additional care is necessary when generating test reports because assertion failures, captured output, and exception messages may disclose application data.

Integration tests should avoid intentionally including credentials, access tokens, or private note contents in diagnostic messages.

### **7.8 Evidence retention limitations**

| Limitation                                     | Implication                                                    |
| ---------------------------------------------- | -------------------------------------------------------------- |
| Thirty-day report retention                    | Older assessment evidence may expire                           |
| Missing artifact warnings                      | Successful jobs may lack retained reports                      |
| Distributed evidence                           | Release reconstruction requires multiple systems               |
| No dedicated verification JSON artifacts       | Cryptographic verification outcomes primarily rely on logs     |
| No production image SBOM                       | Component inventory is not retained for each production image  |
| No centralized release manifest                | Artifact and deployment identifiers require manual correlation |
| No independent evidence archive                | Evidence availability depends on existing platforms            |
| No formal registry retention policy documented | Historical image availability is not guaranteed indefinitely   |

The retention of historical container images must be coordinated with the recovery strategy.

Deleting an image that remains referenced by an earlier Lightsail deployment could prevent restoration of that release.

### **7.9 Proposed evidence management improvements**

| Improvement                                     | Benefit                                                  |
| ----------------------------------------------- | -------------------------------------------------------- |
| Generate a production image SBOM                | Establish component inventory for each released artifact |
| Retain signature verification results as JSON   | Support automated verification analysis                  |
| Retain provenance verification results as JSON  | Improve supply-chain auditability                        |
| Generate a consolidated release manifest        | Correlate release identifiers and assessment outcomes    |
| Require essential security evidence to exist    | Prevent successful assessment without required records   |
| Define image retention requirements             | Preserve eligible recovery artifacts                     |
| Export selected evidence to longer-term storage | Support historical investigation                         |

These improvements are proposed and should be incorporated into the consolidated security remediation register.

### **7.10 Cross-workflow evidence retention strategy**

The SecureNotes project implements differentiated artifact retention periods across its security assessment, container delivery, and authenticated infrastructure workflows.

The software bill of materials is retained for 90 days, providing a longer historical record of application dependency composition. Vulnerability assessments, infrastructure policy evaluations, production integration results, and recovery verification reports are retained for 30 days. Dynamic application security testing reports are retained for 14 days.

Evidence availability requirements also differ between assessment mechanisms. Missing SBOM and ZAP artifacts generate errors, while missing vulnerability, infrastructure, and integration testing reports generate warnings.

These configurations establish explicit evidence retention requirements at the workflow level. However, container registry retention, cryptographic evidence availability, and deployment history are governed separately.

A comprehensive retention strategy must coordinate these mechanisms to ensure that security evidence remains available for the investigation and recovery of historical releases.

**Source files verified:**

[security.yml](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/blob/main/.github/workflows/security.yml) · [container.yml](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/blob/main/.github/workflows/container.yml) · [terraform-plan.yml](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/blob/main/.github/workflows/terraform-plan.yml)

## **8. Consolidated Security Assessment**

### **8.1 Objective**

The SecureNotes container workflow implements a defense-in-depth approach to software delivery.

Rather than relying exclusively on source code analysis, vulnerability scanning, artifact signing, or application testing, the workflow combines multiple controls across the software release lifecycle.

Each control addresses a different category of risk and establishes a prerequisite for subsequent operations.

### **8.2 Security control architecture**
<img src="../images/8.2-image.png" alt="Container.yml workflow - Security control architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

Security assurance is established incrementally. An artifact must satisfy multiple independent requirements before it can be considered a successfully verified production release.

### **8.3 Consolidated security control inventory**

| Control                           | Classification         | Implementation                                         |
| --------------------------------- | ---------------------- | ------------------------------------------------------ |
| Dockerfile linting                | Preventive             | Hadolint                                               |
| Container execution assessment    | Detective              | Hardened smoke test                                    |
| Vulnerability identification      | Detective              | Trivy JSON report                                      |
| Vulnerability release enforcement | Preventive             | Fixable HIGH and CRITICAL gate                         |
| Artifact signing                  | Preventive / assurance | Cosign                                                 |
| Build provenance                  | Assurance              | GitHub artifact attestations                           |
| Signature verification            | Preventive             | Expected workflow and OIDC issuer                      |
| Provenance verification           | Preventive             | Expected repository and workflow                       |
| Registry identity preservation    | Preventive             | Digest-addressed GHCR retrieval                        |
| Image substitution protection     | Preventive             | Unique immutable ECR tags                              |
| Existing artifact comparison      | Preventive             | Docker image ID comparison                             |
| Cloud authentication              | Preventive             | GitHub OIDC and AWS IAM                                |
| Deployment coordination           | Preventive             | GitHub Actions concurrency and deployment state checks |
| Application health verification   | Detective              | Public HTTPS health endpoint                           |
| Authentication regression testing | Detective              | Pytest                                                 |
| Authorization regression testing  | Detective              | Cross-user ownership assertions                        |
| Session invalidation testing      | Detective              | JWT revocation assertions                              |
| Automated image rollback          | Corrective             | Lightsail recovery deployment                          |
| Recovery verification             | Detective              | Post-rollback integration testing                      |
| Security evidence retention       | Supporting             | Reports, summaries and historical records              |

Several controls contribute to more than one classification. For example, vulnerability scanning detects weaknesses, while the associated release gate prevents identified qualifying vulnerabilities from reaching subsequent stages.

### **8.4 Threat-to-control mapping**

The following matrix connects relevant STRIDE threat categories to the container workflow's implemented controls.

| STRIDE category        | Example threat                                         | Relevant control                                   |
| ---------------------- | ------------------------------------------------------ | -------------------------------------------------- |
| Spoofing               | Unauthorized workflow impersonates the expected signer | OIDC identity and certificate verification         |
| Spoofing               | Unauthorized access to AWS                             | IAM trust policy and temporary credentials         |
| Tampering              | Container image replaced after verification            | Digest-addressed image retrieval                   |
| Tampering              | Different artifact assigned an existing release tag    | ECR immutability and image identity comparison     |
| Repudiation            | Release origin cannot be established                   | Provenance, signatures and workflow history        |
| Information disclosure | Production secrets exposed in deployment logs          | Restricted temporary files and credential handling |
| Information disclosure | One user retrieves another user's notes                | Ownership regression testing                       |
| Denial of service      | Defective deployment disrupts availability             | Health verification and automated rollback         |
| Elevation of privilege | User modifies another user's records                   | BOLA regression testing                            |
| Elevation of privilege | Testing process obtains unnecessary AWS permissions    | Job-specific permissions and credential separation |

The matrix establishes relationships between threats and controls, but does not demonstrate that every threat within each STRIDE category has been eliminated.

### **8.5 Release enforcement decision matrix**

| Failure condition                      | Production publication | Production deployment | Recovery                         |
| -------------------------------------- | ---------------------- | --------------------- | -------------------------------- |
| Dockerfile lint failure                | Blocked                | Blocked               | Not required                     |
| Container smoke test failure           | Blocked                | Blocked               | Not required                     |
| Fixable HIGH or CRITICAL vulnerability | Blocked                | Blocked               | Not required                     |
| Artifact signing failure               | Blocked                | Blocked               | Not required                     |
| Provenance generation failure          | Blocked                | Blocked               | Not required                     |
| Cryptographic verification failure     | Blocked                | Blocked               | Not required                     |
| ECR identity mismatch                  | Blocked                | Blocked               | Not required                     |
| Deployment activation failure          | Already published      | Failed                | Conditional                      |
| Production health failure              | Already published      | Failed verification   | Conditional                      |
| Integration test failure               | Already published      | Failed verification   | Attempted if prerequisites exist |
| Recovery failure                       | Already published      | Recovery unsuccessful | Manual intervention required     |

The pipeline distinguishes preventive enforcement from corrective recovery.

Failures before deployment generally stop artifact promotion. Failures after deployment initiation may require restoration of a previous application image.

### **8.6 Consolidated residual risk assessment**

The implemented controls substantially reduce several software delivery risks, but do not establish complete supply-chain or operational security.

The following risk priorities are qualitative engineering judgments based on the current implementation, rather than calculated risk scores.

| Residual risk                                        | Potential consequence                                              | Priority |
| ---------------------------------------------------- | ------------------------------------------------------------------ | -------- |
| Unpinned application dependencies and base image     | Build inconsistency or unexpected dependency changes               | High     |
| Independent PR and production builds                 | Production artifact differs from the pre-merge assessment artifact | High     |
| Incomplete cryptographic assurance across registries | Destination artifact trust not independently established           | High     |
| Vulnerabilities without available fixes              | Known vulnerabilities may remain in released images                | High     |
| Historical image vulnerabilities                     | Recovery may restore a vulnerable application version              | High     |
| Limited runtime security monitoring                  | Post-deployment malicious activity may remain undetected           | High     |
| Database migration incompatibility                   | Earlier application image cannot operate correctly                 | Medium   |
| Limited production integration coverage              | Untested regressions may remain undetected                         | Medium   |
| Shared AWS deployment role                           | Insufficient separation between cloud operations                   | Medium   |
| External signing infrastructure dependency           | Release interruption during Sigstore or GitHub outages             | Medium   |
| Non-atomic deployment state inspection               | Potential interference with external deployment activity           | Medium   |
| Partial dependency pinning for testing               | Testing environment changes between executions                     | Medium   |
| Limited evidence retention                           | Reduced historical investigation capability                        | Medium   |
| No consolidated release manifest                     | Additional investigation effort                                    | Low      |

The priorities should be revisited when the application architecture, deployment environment, or available resources change.

### **8.7 Demonstrated security control effectiveness**

The project has produced several practical examples of security control behavior.

| Exercise or incident                         | Observed outcome                              | Security significance                  |
| -------------------------------------------- | --------------------------------------------- | -------------------------------------- |
| Container vulnerability assessment           | Fixable HIGH and CRITICAL gate enforced       | Vulnerability-based release criteria   |
| ECR image identity mismatch                  | Publication rejected                          | Artifact substitution protection       |
| Controlled release verification failure      | Automated recovery initiated                  | Corrective control execution           |
| Successful post-rollback integration testing | Recovered application passed tested criteria  | Recovery verification                  |
| Production integration testing               | Cross-account note access rejected            | Authorization enforcement              |
| JWT logout testing                           | Revoked token rejected                        | Session invalidation                   |
| Rekor HTTP 500 signing error                 | Subsequent publication and deployment blocked | Fail-closed artifact trust enforcement |

The Rekor error demonstrates that external trust dependencies can interrupt software delivery without requiring the application itself to be defective. The observed error establishes a signing failure; it does not independently establish the underlying service incident's root cause.

#### **Selected supporting evidence**

| Evidence                         | Reference                                                                                                                                                    |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Historical ECR identity mismatch | [Failed publication workflow](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/actions/runs/48493200448/job/148969696429?utm_source=chatgpt.com) |
| Successful controlled recovery   | [Rollback exercise](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/actions/runs/48502382416?utm_source=chatgpt.com)                            |
| Successful recovery verification | [Recovery integration tests](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/actions/runs/48502382416/job/149004401751?utm_source=chatgpt.com)  |
| Successful normal release        | [Production deployment workflow](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/actions/runs/48515998756?utm_source=chatgpt.com)               |

### **8.8 Consolidated NIST SSDF alignment**

The container workflow contributes toward several practices described in [NIST SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final), Secure Software Development Framework Version 1.1.

csrc.nist.gov



| Practice | SecureNotes implementation                                           |
| -------- | -------------------------------------------------------------------- |
| PO.3     | Automated security assessment and deployment tooling                 |
| PO.4     | Explicit security acceptance and release enforcement criteria        |
| PO.5     | Isolated execution environments and controlled credential handling   |
| PS.1     | Restricted repository, registry and cloud access                     |
| PS.2     | Container signatures, digest references and verification             |
| PS.3     | Retention of released images and associated provenance               |
| PW\.4    | Container dependency and vulnerability assessment                    |
| PW\.6    | Automated build process and Dockerfile assessment                    |
| PW\.8    | Container smoke tests and application security regression testing    |
| PW\.9    | Security-conscious container execution and application configuration |
| RV.1     | Vulnerability identification during container assessment             |
| RV.2     | Vulnerability-based release enforcement and operational mitigation   |

These mappings identify areas of contribution rather than establishing that every associated SSDF task has been satisfied.

The workflow does not constitute independent certification of NIST compliance.

Reference: [NIST SP 800-218, SSDF Version 1.1](https://csrc.nist.gov/pubs/sp/800/218/final).

### **8.9 Security maturity assessment**

### **Current implementation assessment**

<img src="../images/8.9-image.png" alt="Container.yml workflow - Current Implementation Assessment" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 


### **8.10 Conclusion**

The SecureNotes container delivery workflow demonstrates an integrated approach to software supply-chain security and production release management.

The workflow combines container construction, vulnerability assessment, cryptographic signing, provenance generation, identity verification, controlled registry publication, cloud authentication, production deployment, application security regression testing, and automated recovery.

A particularly important characteristic of the implementation is its ability to distinguish between artifact creation, artifact trust, deployment activation, application correctness, and recovery success.

The project also demonstrates that successful execution of a tool does not necessarily establish successful security assessment. Explicit validation requirements, meaningful failure conditions, and retained evidence are necessary to establish useful assurance.

Although several limitations remain, the architecture provides a foundation for subsequent improvements involving reproducible builds, continuous vulnerability assessment, stronger cross-registry artifact verification, runtime monitoring, centralized evidence management, and database recovery.

The objective of SecureNotes is not to establish that the application is invulnerable, but to demonstrate how security requirements can be translated into automated, observable, and enforceable software delivery controls.
