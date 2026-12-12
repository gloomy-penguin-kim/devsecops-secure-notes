# `security.yml`: Continuous integration and security gates

## 1. Workflow Architecture 

This workflow is responsible for running several tests on the repository code which is responsible for functional testing and security validation.  It containts six testing/verification jobs and one final security gae job with a seingle step that enforces that all previous jobs have completed successfully.  

![Security.yml workflow architecture](../images/workflows-security-yml.png)

## 2. Workflow triggers

The head of the file states that levels of autmated security are deliberately established:

- **Rapid developer feedback**: Feature branch pushes execute Python tests and static analysis without running the entire security pipeline on every commit.

- **Comprehensive pre-merge validation**: Pull requests targeting main execute the complete security pipeline.

Manual execution also permits comprehensive testing without opening a pull request, although the final aggregate security-gate job is specific to pull requests.

```yaml
name: SecureNotes Security Validation

on:
  push:
    branches-ignore:
      - main
      - 'dependabot/**'

  pull_request:
    branches: [main]

  workflow_dispatch:
```

This configuration establishes the three different execution scenarios.

| Job               | Feature push | PR to main | Manual dispatch |
| ----------------- | ------------ | ---------- | --------------- |
| `pytest`          | ✓            | ✓          | ✓               |
| `semgrep`         | ✓            | ✓          | ✓               |
| `sca`             |              | ✓          | ✓               |
| `iac-policy`      |              | ✓          | ✓               |
| `container-check` |              | ✓          | ✓               |
| `dast`            |              | ✓          | ✓               |
| `security-gate`   |              | ✓          |                 |

The table represents jobs eligible to execute. Downstream jobs can still be skipped if their dependencies fail.

## 3. Workflow permissions 

```yaml 
permissions:
  contents: read
```

The security validation workflow receives read-only repository permissions by default.

Unlike the deployment workflow, it does not require permission to publish container images, generate AWS credentials, or modify production infrastructure.

This is an important **least-privilege and separation-of-responsibilities** decision.

| Capability                     | Security workflow | Deployment workflow |
| ------------------------------ | ----------------- | ------------------- |
| Read source code               | Yes               | Yes                 |
| Execute application tests      | Yes               | Yes                 |
| Scan for vulnerabilities       | Yes               | Yes                 |
| Publish container images       | No                | Yes                 |
| Sign release artifacts         | No                | Yes                 |
| Authenticate to AWS using OIDC | No                | Yes                 |
| Modify production deployments  | No                | Yes                 |

## 4. Job-Level Implementation 

| Job               | Security technology     | Function                                         |
| ----------------- | ----------------------- | ------------------------------------------------ |
| `pytest`          | Pytest                  | Functional and security regression testing       |
| `semgrep`         | Semgrep                 | Static application security testing              |
| `sca`             | Trivy                   | Dependency scanning and CycloneDX SBOM           |
| `iac-policy`      | Terraform, Checkov, OPA | Infrastructure validation and policy enforcement |
| `container-check` | Hadolint, Docker, Trivy | Container security validation                    |
| `dast`            | OWASP ZAP               | Dynamic application security testing             |
| `security-gate`   | jq, GitHub Actions      | Aggregate security decision                      |

### 4.1 Python Testing and Syntax Validation (`pytest`)

#### 4.1.1 Objective

Validate application functionality and existing security controls before allowing changes to progress through the security pipeline.

#### Configuration

```yaml
  pytest:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1

      - name: Set up Python
        uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0
        with:
          python-version: '3.12'
          cache: 'pip'

      - name: Install dependencies
        run: pip install -r requirements-dev.txt

      - name: Check Python syntax
        run: python -m compileall app.py models.py

      - name: Run tests
        run: python -m pytest -v
```

#### 4.1.2 Execution Sequence

- **Checkout Repository**: retrieve the soruce code
- **Configure Python 3.12**: establish the test execution environment
- **Install dependencies**: install application and testing requirements
- **Compile Python source**: ientify syntax errors in app.py and models.py
- **Execute Pytest**: validate functionality and security controls 

#### 4.1.3 Configuration analysis

| Configuration              | Purpose                                                         |
| -------------------------- | --------------------------------------------------------------- |
| `runs-on: ubuntu-latest`   | Provides an isolated GitHub-hosted runner                       |
| `actions/checkout@SHA`     | Retrieves source using a pinned action revision                 |
| `actions/setup-python@SHA` | Configures Python using a pinned action revision                |
| `python-version: '3.12'`   | Establishes the Python testing version                          |
| `cache: 'pip'`             | Reduces repeated dependency downloads                           |
| `requirements-dev.txt`     | Defines dependencies required for development and testing       |
| `compileall`               | Detects Python compilation and syntax errors in specified files |
| `pytest -v`                | Executes the test suite with verbose results                    |

#### 4.1.4 **Security controls validated**

The Pytest suite performs more than traditional application functionality testing. It also validates security behavior.

| Test category             | Security objective                                  |
| ------------------------- | --------------------------------------------------- |
| User registration         | Validate account creation and input handling        |
| Authentication            | Enforce valid credentials                           |
| JWT validation            | Reject missing, malformed and expired tokens        |
| JWT revocation            | Prevent reuse of revoked tokens                     |
| Note ownership            | Prevent Broken Object Level Authorization (BOLA)    |
| Unauthorized modification | Protect data integrity                              |
| Unauthorized deletion     | Protect data availability and integrity             |
| Error handling            | Verify predictable handling of invalid requests     |
| Environment configuration | Detect missing or invalid application configuration |

#### 4.1.5 **Security considerations**

Pinning GitHub Actions to specific commit SHAs reduces the risk of unexpected changes to third-party workflow components.

The Pytest job does not require production database credentials, AWS credentials, or registry write permissions.

A nonzero exit code from compilation or testing causes the job to fail. During pull request validation, this prevents dependent security jobs from successfully completing and causes the aggregate security gate to fail.

#### 4.1.6 **Limitations and residual risk**

- Passing tests only establishes that the behaviors covered by the test suite work as expected.
- Python 3.12 is used for CI testing, while the production integration testing job uses Python 3.13. This introduces a potential environment compatibility difference.
- Compilation checks do not detect logical errors or vulnerabilities.
- `ubuntu-latest` is a moving runner image rather than a completely fixed execution environment.

#### 4.1.7 **NIST SSDF alignment**

| Practice | Application                                      |
| -------- | ------------------------------------------------ |
| PO.3     | Maintain supporting development toolchains       |
| PO.4     | Define criteria for software security checks     |
| PW\.8    | Test executable code to identify vulnerabilities |
| RV.2     | Verify remediation through regression testing    |

### **4.2 Static Application Security Testing (**`semgrep`**)**

#### 4.2.1 **Objective**

Identify potentially insecure coding patterns and violations of project-specific security requirements through static analysis, without executing the application.

#### 4.2.2 **Configuration**

```yaml
  semgrep:
    runs-on: ubuntu-latest

    container:
      image: semgrep/semgrep

    steps:
      - name: Checkout repository
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1

      - name: Run Semgrep
        run: >
          semgrep
          --config auto
          --config .semgrep/custom-rules.yml
          --error .
```

#### 4.2.3 **Configuration analysis**

| Configuration                        | Purpose                                                       |
| ------------------------------------ | ------------------------------------------------------------- |
| `container: image:`                  | Executes the job inside the Semgrep container                 |
| `--config auto`                      | Uses automatically selected Semgrep rules                     |
| `--config .semgrep/custom-rules.yml` | Includes project-specific security rules                      |
| `--error`                            | Returns a failing exit status when findings are detected      |
| `.`                                  | Scans the current repository directory, subject to exclusions |
| `run: >`                             | Uses YAML folded scalar syntax to construct the command       |

#### 4.2.4 **Static analysis architecture**

<img src="../images/workflows-security-yml-semgrep.png" alt="Semgrep" width="550"/>

#### 4.2.5 **Custom security rule integration**

The project includes a custom Semgrep rule in `.semgrep/custom-rules.yml` that detects direct printing of raw HTTP request bodies.

This addresses the potential exposure of:

- User passwords and authentication credentials.
- Private note content.
- Other sensitive information submitted through HTTP requests.

This represents a project-specific security requirement expressed as executable code rather than relying exclusively on developer awareness or manual code review.

Detailed rule implementation, security requirements, pattern coverage, and validation examples are documented in [Custom Semgrep Security Rules](../readme/semgrep-custom-rules.md).

#### 4.2.6 **Security considerations**

Semgrep operates as an early security gate. It executes alongside Pytest on feature branch pushes, providing feedback before a developer submits a pull request.

Using the `--error` argument converts findings into enforceable pipeline failures rather than informational warnings.

#### 4.2.7 **Limitations and residual risk**

| Limitation                 | Implication                                                                                      |
| -------------------------- | ------------------------------------------------------------------------------------------------ |
| Static analysis only       | Cannot fully evaluate runtime behavior                                                           |
| Pattern-based detection    | May produce false positives or false negatives                                                   |
| Custom rule coverage       | Detects specified request-printing patterns, not every possible sensitive-data logging mechanism |
| Unpinned Semgrep container | Scanner implementation may change between executions                                             |
| Automatic rule selection   | Rules may evolve independently of application changes                                            |

The Semgrep container and automatic ruleset are not pinned to immutable versions. We should document this as a reproducibility limitation rather than modify the pipeline again right now.

#### 4.2.8 **NIST SSDF alignment**

| Practice | Application                                    |
| -------- | ---------------------------------------------- |
| PO.4     | Enforce defined security criteria              |
| PW\.5    | Follow secure coding practices                 |
| PW\.7    | Review and analyze human-readable code         |
| RV.1     | Identify and confirm potential vulnerabilities |


### **4.3 Software Composition Analysis (**`sca`**)**

#### **Objective**

Identify known vulnerabilities in third-party software dependencies and generate a Software Bill of Materials (SBOM) that provides visibility into the components used by SecureNotes.

#### **Configuration**

```yaml
  sca:
    if: ${{ github.event_name != 'push' }}
    runs-on: ubuntu-latest 

    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1

      - name: Set up Python
        uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0
        with:
          python-version: '3.13'

      - name: Resolve Python dependencies
        run: |
          python -m venv /tmp/sca-venv
          /tmp/sca-venv/bin/python -m pip install -r requirements.txt

          mkdir -p sca-input

          /tmp/sca-venv/bin/python -m pip freeze \
            > sca-input/requirements.txt

      - name: Generate SBOM
        run: |
          docker run --rm \
            -v "${GITHUB_WORKSPACE}:/src" \
            aquasec/trivy:0.76.2 fs \
            --format cyclonedx \
            --output /src/sbom.json /src/sca-input

      - name: Upload SBOM artifact
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        with:
          name: sbom
          path: sbom.json
          retention-days: 90
          if-no-files-found: error

      - name: Validate SBOM contains components
        run: |
          jq -e '.components | length > 0' sbom.json

      - name: Scan for critical vulnerabilities
        run: |
          docker run --rm \
            -v "${GITHUB_WORKSPACE}:/src:ro" \
            aquasec/trivy:0.76.2 fs \
            --scanners vuln \
            --severity CRITICAL \
            --exit-code 1 /src/sca-input
```

#### **Execution sequence**

- **Checkout Repository**: retrieve the soruce code
- **Configure Python 3.13**: establish the test execution environment
- **Install dependencies**: install application and testing requirements
- **Generate SBOM**: allow Docker to run Trivy CycloneDX 
- **Upload SBOM Artifact**: upload the output file to GitHub
- **Validate SBOM contains components**: ensure the report was not empty
- **Scan for critical vulnerabiliies**: allow Docker to use Trivy to scan for CRITICAL Severity level issues
  

#### **4.3.1 SBOM generation**

A Software Bill of Materials is a machine-readable inventory of software components and dependencies.

An SBOM helps answer questions such as:

- What third-party components are included in the application?
- Which versions of those components are being used?
- Is SecureNotes affected by a newly disclosed vulnerability?
- Which components require investigation or replacement?

The workflow uses the CycloneDX format to generate a structured JSON document that can be consumed by other security and dependency management tools.

| Command argument                | Purpose                                                                     |
| ------------------------------- | --------------------------------------------------------------------------- |
| `docker run --rm`               | Executes Trivy in a temporary container and removes the container afterward |
| `-v "${GITHUB_WORKSPACE}:/src"` | Makes the checked-out repository available to Trivy                         |
| `aquasec/trivy:0.76.2`          | Selects a specific Trivy release                                            |
| `fs`                            | Performs filesystem analysis                                                |
| `--format cyclonedx`            | Generates a CycloneDX SBOM                                                  |
| `--output /src/sbom.json`       | Writes the SBOM into the mounted repository directory                       |

The workspace mount must be writable during SBOM generation because Trivy needs to create the output file.

#### **4.3.2 Artifact retention**

```
     - name: Upload SBOM artifact
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
        with:
          name: sbom
          path: sbom.json
          retention-days: 90
          if-no-files-found: error
```

The generated SBOM is uploaded as a GitHub Actions artifact.

This preserves the component inventory associated with a particular workflow execution and provides supporting evidence for subsequent security assessments.

Generating and retaining the SBOM before executing the blocking vulnerability scan also means the inventory can remain available when that subsequent scan fails.

The GitHub artifact rentention setting is explicitly configured here to be 90 days.  `if-no-files-found` will cause the job to end in failure if there are no files found to upload.  

#### **4.3.3 Vulnerability detection and enforcement**

```
    docker run --rm \
        -v "${GITHUB_WORKSPACE}:/src:ro" \
        aquasec/trivy:0.76.2 fs \
        --scanners vuln \
        --severity CRITICAL \
        --exit-code 1 /src/sca-input
```

| Argument              | Security significance                                               |
| --------------------- | ------------------------------------------------------------------- |
| `:ro`                 | Prevents Trivy from modifying the mounted source directory          |
| `--scanners vuln`     | Restricts analysis to vulnerability detection                       |
| `--severity CRITICAL` | Establishes the vulnerability severity threshold                    |
| `--exit-code 1`       | Causes the job to fail when qualifying vulnerabilities are detected |

The vulnerability scan is therefore an enforceable security control rather than simply an informational report.

#### **4.3.4 Vulnerability threshold decisions**

The workflow deliberately applies different vulnerability policies at different stages.

| Security stage                           | Blocking criteria                                       |
| ---------------------------------------- | ------------------------------------------------------- |
| Source dependency scan (`sca`)           | CRITICAL vulnerabilities                                |
| Container image scan (`container-check`) | HIGH and CRITICAL vulnerabilities with identified fixes |
| Production image scan (`container.yml`)  | HIGH and CRITICAL vulnerabilities with identified fixes |

The source dependency scan does not use `--ignore-unfixed`, whereas the container scans do.

This means a critical source dependency vulnerability can block the pipeline even when a fix is not currently available.

**An SBOM is an inventory, not a vulnerability assessment.** Generating an SBOM does not establish that the listed components are secure. That is why the workflow separately performs vulnerability analysis and enforces an exit-code policy.

#### **4.3.5 Security considerations**

Software Composition Analysis addresses risks inherited from third-party dependencies rather than vulnerabilities introduced exclusively through SecureNotes' own source code.

Using a containerized scanner provides a consistent execution mechanism and reduces the need to install Trivy directly on each runner.

The scan does not require access to the production database, AWS credentials, or deployment permissions.

#### **4.3.6 Limitations and residual risk**

| Limitation                       | Implication                                                                                 |
| -------------------------------- | ------------------------------------------------------------------------------------------- |
| Known vulnerability detection    | Previously undisclosed vulnerabilities may remain undetected                                |
| Filesystem-based SBOM            | Does not necessarily represent every component in the final production image                |
| CRITICAL-only source gate        | Lower-severity source dependency findings do not block this job                             |
| Changing vulnerability databases | Scan results may change even when source code remains unchanged                             |
| Version-tagged scanner           | The Trivy image is version-pinned but not digest-pinned                                     |
| No scheduled SCA execution       | Newly disclosed vulnerabilities may remain unnoticed until the next applicable workflow run |

Dependabot provides a complementary dependency maintenance mechanism, which is be [documented separately](./03-dependabot.md).

#### **4.3.7 NIST SSDF alignment**

| Practice | Application                                                |
| -------- | ---------------------------------------------------------- |
| PO.4     | Define and enforce security check criteria                 |
| PS.3     | Preserve release-related security information              |
| PW\.4    | Evaluate third-party software components                   |
| RV.1     | Identify potential vulnerabilities                         |
| RV.2     | Prioritize vulnerabilities through severity-based policies |

#### **4.3.8 SBOM Validation and Remediation**

During manual inspection of the generated CycloneDX SBOM, it was discovered that the component and dependency inventories were empty, despite successful execution of the SCA workflow. Initially, the report showed zero components listed in its output.  

The underlying issue was the use of unversioned Python dependency declarations in requirements.txt. Without resolved package versions, Trivy could not establish an adequate software component inventory.

The following corrective measures were implemented:

- Resolve application dependencies within an isolated Python 3.13 virtual environment.
- Generate a temporary dependency manifest using pip freeze.
- Perform SBOM generation and vulnerability analysis against the resolved dependency manifest.
- Introduce a validation step that rejects an empty SBOM.

The subsequent vulnerability scan successfully recognized the Python dependency manifest and reported zero CRITICAL vulnerabilities.  There are a verified inventory of 23 components in the remediated SBOM report.  

License detection was skipped because installed Python package metadata was unavailable within the scanner container. License compliance assessment remains outside the current project scope.

This investigation demonstrates the importance of validating security artifacts rather than relying exclusively on successful workflow execution.

### **4.4 Infrastructure as Code and Policy as Code (**`iac-policy`**)**

#### **Objective**

Validate infrastructure configuration, identify known cloud security misconfigurations, and enforce project-specific infrastructure governance requirements before deployment.

This job combines three complementary technologies:

| Technology              | Responsibility                                           |
| ----------------------- | -------------------------------------------------------- |
| Terraform               | Define, validate and plan infrastructure                 |
| Checkov                 | Identify known infrastructure security misconfigurations |
| Open Policy Agent (OPA) | Enforce custom infrastructure policies                   |
| Rego                    | Express infrastructure governance requirements as code   |

#### **4.4.1 Execution architecture**

- **Terraform configuration**: main.tf and logging.tf
- **Terraform initialization**: Install locked provider dependencies
- **Terraform validation**: Validate infrastructure configuration
- **Checkov**: Identify infrastructure security misconfigurations
- **Terraform plan**: Generate speculative infrastructure changes
- **Terraform JSON conversion**: Produce machine-readable plan
- **OPA and Rego**: Evaluate project-specific governance requirements
- **Security decision**: Fail the job when policy violations exist

#### **4.4.2 Job configuration**

```yaml
  iac-policy:
    if: ${{ github.event_name != 'push' }}
    runs-on: ubuntu-latest

    defaults:
      run:
        working-directory: infrastructure
```

The job executes during pull request validation and manual workflow execution.

The `working-directory` setting establishes `infrastructure/` as the default directory for shell commands within this job.

The relevant repository files are:

| File                                                                                                                                      | Purpose                                 |
| ----------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------- |
| [`main.tf`](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/blob/main/infrastructure/main.tf?utm_source=chatgpt.com)         | Primary S3 bucket infrastructure        |
| [`logging.tf`](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/blob/main/infrastructure/logging.tf?utm_source=chatgpt.com)   | Dedicated access logging infrastructure |
| [`policy.rego`](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/blob/main/infrastructure/policy.rego?utm_source=chatgpt.com) | Custom infrastructure governance policy |
| `.terraform.lock.hcl`                                                                                                                     | Provider versions and package checksums |
| `checkov-before.txt`                                                                                                                      | Initial infrastructure assessment       |
| `checkov-after.txt`                                                                                                                       | Post-remediation assessment             |

#### **4.4.3 Terraform initialization and validation**

```yaml
      - name: Checkout repository
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          persist-credentials: false

      - name: Set up Terraform
        uses: hashicorp/setup-terraform@dfe3c3f87815947d99a8997f908cb6525fc44e9e
        with:
          terraform_version: "1.17.2"
          terraform_wrapper: false

      - name: Terraform init
        run: terraform init -input=false -lockfile=readonly

      - name: Terraform validate
        run: terraform validate
```

| Configuration                | Purpose                                                              |
| ---------------------------- | -------------------------------------------------------------------- |
| `persist-credentials: false` | Prevents checkout credentials from persisting in Git configuration   |
| `terraform_version`          | Establishes a specific Terraform version                             |
| `terraform_wrapper: false`   | Executes Terraform directly without the action's output wrapper      |
| `-input=false`               | Prevents interactive input prompts                                   |
| `-lockfile=readonly`         | Prevents Terraform from modifying the committed dependency lock file |
| `terraform validate`         | Checks syntax and internal configuration consistency                 |

Terraform validation establishes that the infrastructure configuration is structurally valid. It does not establish that the infrastructure is secure.

That is the responsibility of the subsequent security checks.

#### **4.4.4 Infrastructure security scanning with Checkov**

```yaml
      - name: Set up Python
        uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0
        with:
          python-version: "3.13"

      - name: Install Checkov
        run: python -m pip install checkov==3.4.11

      - name: Run Checkov
        run: |
          python -m checkov.main -d . \
            --framework terraform \
            --compact \
            --output cli \
            --output json \
            --output-file-path console,checkov-report.json
```

Checkov performs static security analysis against the Terraform configuration.

| Argument                | Purpose                                        |
| ----------------------- | ---------------------------------------------- |
| `checkov==3.4.11`       | Installs a specific tested release             |
| `-d .`                  | Scans the current infrastructure directory     |
| `--framework terraform` | Restricts analysis to Terraform configurations |
| `--compact`             | Produces more concise scan output              |
| `--output`              | Produces output for cli and json formats       |
| `--output-file-path`    | Prepared for upload to GitHub Artifacts        |

A failed Checkov assessment causes the job to fail unless the relevant finding has been explicitly excluded or suppressed.

**Security controls implemented in the Terraform configuration**


| Control                             | Checkov rule |
| ----------------------------------- | ------------ |
| S3 public access restrictions       | CKV2_AWS_6   |
| Block public ACLs                   | CKV_AWS_53   |
| Block public policies               | CKV_AWS_54   |
| Ignore public ACLs                  | CKV_AWS_55   |
| Restrict public buckets             | CKV_AWS_56   |
| Server-side encryption              | CKV_AWS_19   |
| Object versioning                   | CKV_AWS_21   |
| KMS-backed encryption               | CKV_AWS_145  |
| Server access logging               | CKV_AWS_18   |
| Object lifecycle management         | CKV2_AWS_61  |
| Incomplete multipart upload cleanup | CKV_AWS_300  |
| Event notifications                 | CKV2_AWS_62  |
| External credential management      | CKV_AWS_41   |

These controls address confidentiality, integrity, accountability, recovery, and infrastructure governance.

**Documented Checkov exceptions**

| Exception                                      | Rationale                                                                           |
| ---------------------------------------------- | ----------------------------------------------------------------------------------- |
| CKV_AWS_144: Cross-region replication          | Temporary laboratory infrastructure without regional disaster recovery requirements |
| CKV_AWS_145: KMS encryption for logging bucket | SSE-S3 selected for compatibility with S3 server access log delivery                |

The KMS exception applies to the logging bucket. The primary bucket remains configured for SSE-KMS.

**A documented exception is not equivalent to satisfying a security requirement.** It records an intentional decision to accept a particular risk within the project's defined scope.

That distinction is particularly valuable in the NIST assessment.

#### **4.4.5 Speculative infrastructure planning**

```yaml
      - name: Terraform plan
        env:
          AWS_ACCESS_KEY_ID: mock_access_key
          AWS_SECRET_ACCESS_KEY: mock_secret_key
          AWS_EC2_METADATA_DISABLED: "true"
        run: |
          terraform plan \
            -input=false \
            -refresh=false \
            -var="ci_mode=true" \
            -out=tfplan.binary

      - name: Convert plan to JSON
        run: terraform show -json tfplan.binary > tfplan.json
```

This is an important architectural decision.

It is desirable to evaluate proposed infrastructure changes without granting the security validation workflow permission to modify real AWS resources.

The credentials shown here are deliberately nonfunctional placeholders, not actual AWS access credentials.

| Configuration               | Purpose                                                        |
| --------------------------- | -------------------------------------------------------------- |
| Mock AWS credentials        | Allow provider initialization without real account credentials |
| `AWS_EC2_METADATA_DISABLED` | Disable EC2 instance metadata credential discovery             |
| `-refresh=false`            | Disable the normal refresh of existing managed resource state  |
| `ci_mode=true`              | Activate the project's speculative planning configuration      |
| `-out=tfplan.binary`        | Save the proposed infrastructure plan                          |
| `terraform show -json`      | Convert the plan into structured JSON for policy evaluation    |

The corresponding Terraform provider configuration is:

```text
provider "aws" {
  region = "us-east-1"

  skip_credentials_validation = var.ci_mode
  skip_requesting_account_id  = var.ci_mode
  skip_metadata_api_check     = var.ci_mode
  skip_region_validation      = var.ci_mode
}
```

**CI security validation**

Terraform plan -> Evaluate proposed changes (No real AWS credentials)

**Infrastructure provisioning**

Terraform apply -> Modify actual AWS resources (Requires authorized credentials)


This establishes separation between infrastructure security assessment and infrastructure provisioning.

The workflow contains no `terraform apply` command.

#### **4.4.6 Policy as Code with Open Policy Agent**

```yaml
 
      - name: Set up OPA
        uses: open-policy-agent/setup-opa@b2b258e089860efaadaaf71bf6e3aecb4a3eeff1
        with:
          version: "1.23.0"
 
      - name: Validate Rego policy
        run: opa check policy.rego
 
      - name: Run OPA policy check
        shell: bash
        run: |
          set -euo pipefail

          # Evaluate the complete set of policy violations.
          opa eval \
            --fail \
            --data policy.rego \
            --input tfplan.json \
            --format raw \
            'data.main.deny' > opa-violations.json

          # Validate the expected result structure.
          jq -e 'type == "array"' opa-violations.json > /dev/null

          COUNT=$(jq 'length' opa-violations.json)

          {
            echo "OPA Infrastructure Security Assessment"
            echo "======================================"
            echo "Policy: policy.rego"
            echo "Commit: $GITHUB_SHA"
            echo "Timestamp: $(date -u +%FT%TZ)"
            echo "Violations detected: $COUNT"
            echo ""

            if [ "$COUNT" -eq 0 ]; then
              echo "Result: PASS"
              echo "No infrastructure policy violations detected."
            else
              echo "Result: FAIL"
              jq -r '.[]' opa-violations.json
            fi
          } | tee opa-report.txt

          if [ "$COUNT" -gt 0 ]; then
            exit 1
          fi
            
      - name: Upload infrastructure security reports
        if: always()
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
        with:
          name: authenticated-terraform-policy-report
          path: |
            infrastructure/checkov-report.json
            infrastructure/opa-report.txt
            infrastructure/opa-violations.json
          retention-days: 30
          if-no-files-found: warn
```

Checkov evaluates established infrastructure security rules. OPA allows us to define and enforce specific requirements.

Our project-specific requirement is that proposed S3 buckets must have a nonempty `Project` tag.

The actual implementation in `policy.rego`, excluding explanatory comments, is:

```rego
package main

import rego.v1

deny contains msg if {
    resource := input.resource_changes[_]

    resource.type == "aws_s3_bucket"

    resource.change.after != null

    tags := object.get(
        resource.change.after, "tags", {}
    )

    not valid_project_tag(tags)

    msg := sprintf(
        "S3 bucket %s must have a nonempty Project tag",
        [resource.address]
    )
}

valid_project_tag(tags) if {
    project := object.get(tags, "Project", "")
    is_string(project)
    trim_space(project) != ""
}
```

#### **4.4.7 Policy enforcement**

The critical enforcement mechanism is:

```shell 
opa eval \
    --fail-defined \
    --data policy.rego \
    --input tfplan.json \
    --format pretty \
    'data.main.deny[_]' | tee opa-report.txt
```

| Argument              | Purpose                                                          |
| --------------------- | ---------------------------------------------------------------- |
| `--fail-defined`      | Returns a failing exit status when the queried result is defined |
| `--data policy.rego`  | Loads the project's governance policy                            |
| `--input tfplan.json` | Provides the proposed infrastructure changes                     |
| `--format pretty`     | Produces human-readable results                                  |
| `'data.main.deny[_]'` | Queries individual policy violations                             | 

When the policy produces a denial message, OPA returns a failing exit status. GitHub Actions consequently marks the job as failed.  

`opa eval` exits 0 on a successful evaluation by default unless passed `--fail` (non-zero on undefined/empty results or errors) or `--fail-defined` (non-zero on defined/non-empty results or errors).

|Exit Code|Reason|
|--|--|
|0|The query evaluates to udnefined or empty (no violations found)|
|1|The query evaluates to a defined value (violations found) or an expression built function
|Non-Zero|General command line errors, invalid glags, or parsing issues in policy.rego

This converts infrastructure governance from a written recommendation into an automatically enforced security requirement.



#### **4.4.8 Security considerations**

The IaC and PaC job demonstrates two different types of preventive control.

| Security mechanism                            | Example                                                    |
| --------------------------------------------- | ---------------------------------------------------------- |
| General infrastructure security requirements  | Checkov detects insecure S3 configuration                  |
| Organization-specific governance requirements | OPA requires project identification                        |
| Credential isolation                          | Speculative planning uses mock credentials                 |
| Change control                                | Failed assessments prevent successful pre-merge validation |
| Dependency integrity                          | Terraform uses a committed provider lock file              |

#### **4.4.9 Limitations and residual risk**

| Limitation                         | Implication                                                                            |
| ---------------------------------- | -------------------------------------------------------------------------------------- |
| Static infrastructure analysis     | Does not detect all live AWS misconfigurations                                         |
| Speculative planning               | Does not establish whether deployment would succeed in AWS                             |
| Limited Rego policy scope          | Only the specified S3 tagging requirement is enforced                                  |
| Documented Checkov exceptions      | Certain security requirements remain intentionally unenforced                          |
| No live configuration refresh      | Infrastructure drift is not assessed                                                   |
| Separate production infrastructure | The current Lightsail service is not provisioned by these Terraform files              |

That second-to-last distinction matters especially. The Terraform configuration demonstrates secure infrastructure development, and its security checks are actively integrated into CI. However, it is not the configuration managing the current Lightsail production service.

#### **4.4.10 NIST SSDF alignment**

| Practice | Application                                                         |
| -------- | ------------------------------------------------------------------- |
| PO.1     | Establish infrastructure security requirements                      |
| PO.3     | Maintain supporting security toolchains                             |
| PO.4     | Define and enforce security check criteria                          |
| PW\.1    | Incorporate security requirements into infrastructure design        |
| PW\.7    | Analyze human-readable infrastructure code                          |
| RV.2     | Identify, prioritize and remediate infrastructure security findings |

These mappings represent contributions toward SSDF practices, not certification of complete compliance.

#### 4.4.11 Infrastructure Security Evidence and Artifact Retention

Infrastructure security assessments are retained as GitHub Actions artifacts for 30 days.

| Artifact | Purpose |
| --- | --- |
| `checkov-report.json` | Structured infrastructure security assessment |
| `opa-report.txt` | Human-readable policy assessment and security decision |
| `opa-violations.json` | Machine-readable collection of policy violations |

The artifact upload step uses `if: always()` to preserve available assessment evidence even when a preceding security check fails.

Raw Terraform plans (`tfplan.binary` and `tfplan.json`) are not uploaded because Terraform plans may contain sensitive configuration information.

A separate workflow, `terraform-plan.yml`, provides authenticated infrastructure planning using temporary AWS credentials obtained through GitHub OIDC. This preserves the credential-free execution boundary of the existing `iac-policy` job.

### **4.5 Container Security Validation (**`container-check`**)**

#### **Objective**

Validate the security, build integrity, and basic runtime behavior of the SecureNotes container image before allowing application changes to proceed to dynamic security testing and production deployment.

The job combines three security assessment mechanisms:

| Technology | Responsibility                                      |
| ---------- | --------------------------------------------------- |
| Hadolint   | Static analysis of Dockerfile configuration         |
| Docker     | Container image construction and runtime validation |
| Trivy      | Container image vulnerability assessment            |

#### **4.5.1 Execution architecture**
 
<img src="../images/workflow-container-check-execution-arch.svg" alt="Security.yml workflow - container-check job" style="background-color: #ffffff; padding: 10px; border-radius: 6px;"> 

#### **4.5.2 Job configuration**

```yaml
  container-check:
    if: ${{ github.event_name != 'push' }}
    needs: [pytest, semgrep, sca, iac-policy]
    runs-on: ubuntu-latest

    permissions:
      contents: read

    env:
      IMAGE: ghcr.io/${{ github.repository }}:${{ github.sha }}
```

| Configuration    | Purpose                                                                |
| ---------------- | ---------------------------------------------------------------------- |
| `if`             | Excludes ordinary push events                                          |
| `needs`          | Requires successful completion of the four preceding security jobs     |
| `runs-on`        | Establishes the GitHub-hosted execution environment                    |
| `contents: read` | Restricts repository permissions                                       |
| `IMAGE`          | Identifies the candidate container image using the workflow commit SHA |

Unlike the production container workflow, this job does not publish the image to a container registry.

Although the image name begins with `ghcr.io`, it remains a local Docker image on the runner. Naming an image using a registry-qualified tag does not publish it.

#### **4.5.3 Dockerfile static analysis**

```yaml
      - name: Lint Dockerfile with Hadolint
        run: |
          docker run --rm -i hadolint/hadolint < Dockerfile
```

Hadolint performs static analysis of Dockerfile instructions and identifies potentially problematic container construction practices.

| Argument                        | Purpose                                              |
| ------------------------------- | ---------------------------------------------------- |
| `docker run --rm`               | Executes Hadolint in a disposable container          |
| `-i`                            | Keeps standard input available                       |
| `hadolint/hadolint`             | Specifies the Hadolint container image               |
| `<escape><</escape> Dockerfile` | Redirects Dockerfile contents into the analysis tool |

Hadolint contributes to container security by identifying issues involving package management, image construction, shell commands, and other Dockerfile best practices.

It does not build the image, evaluate its runtime behavior, or identify every vulnerable installed component. Those responsibilities belong to Docker and Trivy.

#### **4.5.4 Container image construction**

```yaml
      - name: Build image
        run: docker build -t "$IMAGE" .
```

The application image is constructed using the repository's Dockerfile and assigned the commit-specific image tag.

The existing Dockerfile incorporates several security-oriented design decisions.

| Control                             | Security benefit                                              |
| ----------------------------------- | ------------------------------------------------------------- |
| Multi-stage build                   | Excludes unnecessary build-stage files from the runtime image |
| Python slim base image              | Reduces unnecessary operating system components               |
| Patched Debian packages             | Addresses identified operating system vulnerabilities         |
| Non-root application user           | Reduces privileges within the running container               |
| Removal of pip                      | Reduces unnecessary package-management functionality          |
| Restricted application file copying | Excludes unrelated repository contents from the runtime image |

These controls reduce the container's attack surface and support more predictable runtime behavior.

The Dockerfile itself deserves separate documentation eventually, since its security decisions apply to both `security.yml` and `container.yml`.

#### **4.5.5 Hardened container smoke test**

```
      - name: Smoke test container
        shell: bash
        run: |
          set -euo pipefail

          trap 'docker logs smoke-test || true; docker rm -f smoke-test || true' EXIT

          docker run -d \
            --name smoke-test \
            --read-only \
            --cap-drop=ALL \
            --tmpfs /tmp \
            -e DATABASE_URL="sqlite:///:memory:" \
            -e JWT_SECRET_KEY="$(openssl rand -hex 32)" \
            -p 127.0.0.1:5000:5000 \
            "$IMAGE"

          curl --fail --silent --show-error \
            --retry 15 \
            --retry-delay 2 \
            --retry-all-errors \
            --max-time 5 \
            http://127.0.0.1:5000/health

          echo ""
          echo "Container smoke test passed"
```

The smoke test establishes that the application can initialize and respond to HTTP requests while operating under restrictive container security conditions.

**Container smoke test security boundary.**

<img src="../images/workflow-container-check-execution-specs.svg" alt="GitHub Security Workflow - container-check specs"  style="background-color: #ffffff; padding: 10px; border-radius: 6px;">

No production database connection or production JWT secret is required.

**Container runtime security controls**

| Configuration          | Security purpose                                                |
| ---------------------- | --------------------------------------------------------------- |
| `--read-only`          | Prevents modification of the container root filesystem          |
| `--cap-drop=ALL`       | Removes Linux capabilities from the container's capability sets |
| `--tmpfs /tmp`         | Provides temporary writable storage in memory                   |
| `sqlite:///:memory:`   | Avoids using production database resources                      |
| `openssl rand -hex 32` | Generates a temporary 256-bit JWT secret                        |
| `127.0.0.1:5000:5000`  | Restricts published port accessibility to the local host        |

**Shell execution and cleanup**

The following Bash statement enables stricter error handling:

```bash
set -euo pipefail
```

| Option     | Purpose                                   |
| ---------- | ----------------------------------------- |
| `-e`       | Exits on unhandled command failures       |
| `-u`       | Treats undefined variables as errors      |
| `pipefail` | Detects failures within command pipelines |

The cleanup mechanism is:

```bash
trap 'docker logs smoke-test || true; docker rm -f smoke-test || true' EXIT
```

When the shell exits, it attempts to display the container logs and remove the temporary container.

This supports troubleshooting and reduces the likelihood of abandoned test containers. The `|| true` expressions prevent cleanup failures from replacing the original test result.

**Application readiness verification**

| curl argument        | Purpose                                       |
| -------------------- | --------------------------------------------- |
| `--fail`             | Returns a failing exit status for HTTP errors |
| `--silent`           | Suppresses progress information               |
| `--show-error`       | Displays errors despite silent mode           |
| `--retry 15`         | Allows up to 15 retries                       |
| `--retry-delay 2`    | Waits two seconds between retries             |
| `--retry-all-errors` | Extends retries to other transfer failures    |
| `--max-time 5`       | Limits individual transfer duration           |

The smoke test verifies basic application startup and HTTP availability. It does not independently establish complete API functionality, database connectivity, or authorization correctness.

#### **4.5.6 Container vulnerability assessment**

```yaml
      - name: Generate Trivy JSON report
        run: |
          docker run --rm \
            -v /var/run/docker.sock:/var/run/docker.sock \
            -v "$GITHUB_WORKSPACE:/workspace" \
            aquasec/trivy:0.76.2 image \
            --image-src docker \
            --scanners vuln \
            --severity HIGH,CRITICAL \
            --format json \
            --output /workspace/trivy-report.json \
            --exit-code 0 \
            "$IMAGE"
```

Unlike the filesystem-based SCA assessment in section 4.3, this assessment examines the constructed container image.

| Configuration              | Purpose                                                                     |
| -------------------------- | --------------------------------------------------------------------------- |
| Docker socket mount        | Allows Trivy to inspect the locally constructed image                       |
| Workspace mount            | Provides a destination for the generated report                             |
| `image`                    | Selects container image analysis                                            |
| `--image-src docker`       | Retrieves the image from the local Docker daemon                            |
| `--scanners vuln`          | Enables vulnerability assessment                                            |
| `--severity HIGH,CRITICAL` | Includes the two highest vulnerability severity categories                  |
| `--format json`            | Generates structured assessment evidence                                    |
| `--exit-code 0`            | Prevents vulnerability findings themselves from failing this reporting step |

The first scan intentionally separates vulnerability identification from vulnerability enforcement.

This allows the complete HIGH and CRITICAL vulnerability inventory to be retained before applying the project's blocking criteria.

#### **4.5.7 Vulnerability report retention**

```yaml
      - name: Upload Trivy vulnerability report
        id: upload-trivy
        if: always()
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
        with:
          name: trivy-vulnerability-report
          path: trivy-report.json
          if-no-files-found: warn
          retention-days: 30
```

The report is retained for 30 days and can be used to investigate vulnerability findings, compare assessments, and verify remediation.

The `if: always()` condition attempts to preserve the report even when a preceding step fails.

The `id: upload-trivy` configuration also allows subsequent steps to access the artifact upload outputs.

#### **4.5.8 Automated security assessment summary**

GitHub Actions provides the `$GITHUB_STEP_SUMMARY` environment variable, which permits workflow steps to generate Markdown-formatted summaries.

The workflow extracts three metrics from the Trivy JSON report.

```bash
HIGH=$(jq '[.Results[]?.Vulnerabilities[]? |
  select(.Severity == "HIGH")] | length' trivy-report.json)

CRITICAL=$(jq '[.Results[]?.Vulnerabilities[]? |
  select(.Severity == "CRITICAL")] | length' trivy-report.json)

FIXABLE=$(jq '[.Results[]?.Vulnerabilities[]? |
  select((.Severity == "HIGH" or .Severity == "CRITICAL")
  and (.FixedVersion // "") != "")] |
  length' trivy-report.json)
```

| Metric                | Interpretation                                                 |
| --------------------- | -------------------------------------------------------------- |
| HIGH                  | Number of reported HIGH-severity findings                      |
| CRITICAL              | Number of reported CRITICAL-severity findings                  |
| With identified fixes | HIGH or CRITICAL findings containing a nonempty `FixedVersion` |

#### **4.5.9 Container vulnerability enforcement**

```yaml
      - name: Block fixable HIGH and CRITICAL vulnerabilities
        run: |
          docker run --rm \
            -v /var/run/docker.sock:/var/run/docker.sock \
            aquasec/trivy:0.76.2 image \
            --image-src docker \
            --scanners vuln \
            --severity HIGH,CRITICAL \
            --ignore-unfixed \
            --exit-code 1 \
            "$IMAGE"
```

The second Trivy scan establishes the actual container vulnerability security gate.

| Configuration              | Security significance                                              |
| -------------------------- | ------------------------------------------------------------------ |
| `--severity HIGH,CRITICAL` | Defines the vulnerability severity threshold                       |
| `--ignore-unfixed`         | Excludes vulnerabilities without identified fixes from enforcement |
| `--exit-code 1`            | Fails the job when qualifying vulnerabilities are detected         |

The policy can therefore be expressed as:

$$
\text{Block} = \text{HIGH or CRITICAL} \land \text{Fix available}
$$

Unfixed vulnerabilities remain visible in the previously generated report but do not automatically block the release under this policy.

This represents an accepted residual risk. Such findings still require assessment and monitoring.

#### **4.5.10 Security considerations**

| Security mechanism            | Implementation                              |
| ----------------------------- | ------------------------------------------- |
| Secure container construction | Dockerfile and Hadolint                     |
| Runtime privilege reduction   | Non-root execution and dropped capabilities |
| Filesystem protection         | Read-only root filesystem                   |
| Credential isolation          | Temporary JWT secret and SQLite             |
| Network exposure reduction    | Localhost port binding                      |
| Vulnerability transparency    | Trivy JSON report                           |
| Security evidence retention   | GitHub Actions artifacts                    |
| Automated enforcement         | Vulnerability-based exit codes              |

#### **4.5.11 Limitations and residual risk**

| Limitation                          | Implication                                                                   |
| ----------------------------------- | ----------------------------------------------------------------------------- |
| Unpinned Hadolint container         | Scanner behavior may change between executions                                |
| Mutable Python base image tag       | Different builds may retrieve different base image contents                   |
| Unpinned Python dependencies        | Resolved dependencies may differ between builds                               |
| Basic health endpoint               | Does not establish complete application functionality                         |
| Docker socket access                | Trivy receives powerful access to the runner's Docker daemon                  |
| Unfixed vulnerabilities             | Certain HIGH and CRITICAL findings remain nonblocking                         |
| No container-level SBOM in this job | The existing dependency SBOM does not inventory the complete image            |
| Independent release build           | The image built after merging may differ from the pre-merge candidate         |
| Runtime configuration differences   | Smoke test restrictions are not necessarily enforced identically by Lightsail |

The independent production build is particularly important because it explains why `container.yml` repeats container security assessments before publication.

#### **4.5.12 NIST SSDF alignment**

| Practice | Application                                                   |
| -------- | ------------------------------------------------------------- |
| PO.3     | Maintain supporting development and security toolchains       |
| PO.4     | Define and enforce container security criteria                |
| PW\.6    | Configure software construction processes to improve security |
| PW\.7    | Analyze Dockerfile configuration                              |
| PW\.8    | Test executable container images                              |
| RV.1     | Identify container vulnerabilities                            |
| RV.2     | Prioritize and remediate container vulnerabilities            |


**4.6 Dynamic Application Security Testing (**`dast`**)**.

Since you already have an extensive `owasp-zap.md` document, we'll concentrate on the automated workflow implementation here and reference the existing documentation for the manual security experiments.

I verified the current YAML on `main`. No additional changes are necessary for this section.

### **4.6 Dynamic Application Security Testing (**`dast`**)**

#### **Objective**

Evaluate the running SecureNotes application for observable security weaknesses through automated HTTP-based security testing.

Unlike Static Application Security Testing (SAST), which analyzes source code, Dynamic Application Security Testing (DAST) evaluates application behavior during execution.

| Testing methodology | Assessment target                      |
| ------------------- | -------------------------------------- |
| SAST                | Application source code                |
| SCA                 | Third-party software dependencies      |
| Container scanning  | Installed container image components   |
| DAST                | Running application and HTTP responses |

#### **4.6.1 Execution architecture**

Normal DAST execution sequence. Report upload is attempted even when a preceding step fails.

<img src="../images/dast-execution-architecture.png" alt="Security.yml workflow - Dast - Execution Architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px;"> 

#### **4.6.2 Job configuration**

```yaml
  dast:
    needs: container-check
    runs-on: ubuntu-latest
    if: ${{ github.event_name != 'push' }}
```

| Configuration            | Purpose                                             |
| ------------------------ | --------------------------------------------------- |
| `needs: container-check` | Requires successful container security validation   |
| `runs-on: ubuntu-latest` | Establishes the GitHub-hosted execution environment |
| `if`                     | Excludes ordinary feature branch push events        |

The DAST job executes only after the preceding application, dependency, infrastructure, and container security checks have completed successfully.

This prevents unnecessary dynamic testing of application changes that have already failed earlier security requirements.

#### **4.6.3 Disposable application deployment**

```yaml
      - name: Checkout repository
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1

      - name: Build SecureNotes
        run: docker build -t securenotes:dast .

      - name: Start SecureNotes
        run: |
          docker network create dast-network

          docker run -d \
            --name securenotes-dast \
            --network dast-network \
            -p 127.0.0.1:5000:5000 \
            -e APP_ENV=development \
            -e DATABASE_URL=sqlite:////tmp/securenotes-dast.db \
            -e JWT_SECRET_KEY="$(openssl rand -hex 32)" \
            securenotes:dast
```

A temporary SecureNotes instance is constructed specifically for dynamic security testing.

The application runs within an isolated Docker network and uses a disposable SQLite database rather than the production Neon PostgreSQL database.

| Configuration          | Security purpose                                             |
| ---------------------- | ------------------------------------------------------------ |
| `securenotes:dast`     | Identifies the temporary test image                          |
| `dast-network`         | Provides a dedicated network for the application and scanner |
| `APP_ENV=development`  | Selects the application's development configuration          |
| SQLite database        | Prevents modifications to production data                    |
| Random JWT secret      | Avoids exposing production authentication credentials        |
| Localhost port binding | Restricts direct access through the published host port      |

**DAST network architecture**

<img src="../images/workflow-dast-network-arch.svg" alt="Security.yml workflow - Dast job" style="background-color: #ffffff; padding: 10px; border-radius: 6px;"> 

Application and scanner communicate through Docker networking without requiring access to production infrastructure.

Docker's user-defined bridge network provides container-name resolution, allowing ZAP to access the application using:

```
http://securenotes-dast:5000
```

This avoids dependence on dynamically assigned container IP addresses.

#### **4.6.4 Database initialization and application readiness**

```yaml
      - name: Initialize database
        run: |
          docker exec securenotes-dast \
            flask --app app:create_app init-db

      - name: Wait for application
        run: |
          timeout 60 bash -c \
            'until curl -fsS http://localhost:5000/health; do sleep 2; done'
```

Database initialization prepares the temporary database schema using the SecureNotes Flask CLI command.

The application readiness check prevents ZAP from beginning its assessment before the application is available.

| Command                      | Purpose                                                         |
| ---------------------------- | --------------------------------------------------------------- |
| `docker exec`                | Executes a command inside the running application container     |
| `flask --app app:create_app` | Initializes the Flask application using its application factory |
| `init-db`                    | Creates the required database schema                            |
| `timeout 60`                 | Limits the readiness check to 60 seconds                        |
| `curl -fsS`                  | Checks HTTP availability and reports errors                     |
| `sleep 2`                    | Waits two seconds between attempts                              |

If database initialization fails or the application does not become available within the configured timeout, the job fails.

#### **4.6.5 OWASP ZAP API Passive assessment**

```yaml
      - name: Prepare report directory
        run: |
          mkdir -p reports
          chmod 777 reports

      - name: Run ZAP API passive scan
        run: |
          docker run --rm \
            --network dast-network \
            -v "${PWD}/reports:/zap/wrk/:rw" \
            -v "${PWD}/dast/openapi.yaml:/zap/wrk/openapi.yaml:ro" \
            zaproxy/zap-stable \
            zap-api-scan.py \
            -t /zap/wrk/openapi.yaml \
            -f openapi \
            -S \
            -r zap-report.html \
            -J zap-report.json \
            -I
```

The ZAP passive scan performs application discovery followed by passive security analysis of observed HTTP traffic.

**Command configuration**:

| Configuration              | Purpose                                                             |
| -------------------------- | ------------------------------------------------------------------- |
| `--network dast-network`   | Connects ZAP to the disposable application                          |
| `/zap/wrk/:rw`             | Provides writable report storage                                    |
| `/zap/wrk/openapi.yaml:ro` | Makes the API specification available as a read-only file           |
| `zaproxy/zap-stable`       | Selects the OWASP ZAP scanner image                                 |
| `zap-api-scan.py`          | Executes an API-oriented security assessment                        |
| `-t /zap/wrk/openapi.yaml` | Specifies the API definition to import                              |
| `-f openapi`               | Identifies the API definition format                                |
| `-S`                       | Skips the active attack scanning phase                              |
| `-r zap-report.html`       | Generates human-readable assessment evidence                        |
| `-J zap-report.json`       | Generates machine-readable assessment evidence                      |
| `-I`                       | Prevents WARN findings alone from causing a failing ZAP exit status |

The scanner uses the server address defined within the OpenAPI specification:

```yaml
servers:
  - url: http://securenotes-dast:5000
    description: Isolated DAST testing environment
```

This establishes an explicit relationship between the API contract and the disposable testing environment.

**Comparison of DAST methodologies**:

| Capability                        | Previous baseline scan | Current API passive scan | Active API scan   |
| --------------------------------- | ---------------------- | ------------------------ | ----------------- |
| Primary discovery mechanism       | Spider                 | API specification        | API specification |
| Explicit endpoint inventory       | Limited                | Yes                      | Yes               |
| Request schema information        | Limited                | Yes                      | Yes               |
| Passive HTTP analysis             | Yes                    | Yes                      | Yes               |
| Active attack scanning            | No                     | No                       | Yes               |
| Potential state-changing requests | Possible               | Possible                 | Yes               |
| Implemented in current workflow   | No                     | Yes                      | No                |

Passive scanning should not be confused with read-only application interaction. OpenAPI import and exploration may generate requests using state-changing HTTP methods, including POST, PUT, and DELETE.

The disposable SQLite environment therefore remains an important security boundary.

**OpenAPI endpoint coverage**:

The current specification describes eight API operations across six endpoint paths.

| Method | Endpoint           | Authentication required |
| ------ | ------------------ | ----------------------- |
| GET    | `/health`          | No                      |
| POST   | `/register`        | No                      |
| POST   | `/login`           | No                      |
| GET    | `/notes`           | Yes                     |
| POST   | `/notes`           | Yes                     |
| PUT    | `/notes/{note_id}` | Yes                     |
| DELETE | `/notes/{note_id}` | Yes                     |
| DELETE | `/logout`          | Yes                     |

<img src="../images/dast-declared-openapi-operations.png" alt="Terraform Execution Plan" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Authentication boundary**:

Although the OpenAPI specification declares JWT bearer authentication, the current automated ZAP workflow does not configure a complete authenticated session.

Declaring an authentication scheme does not automatically establish a valid user identity, acquire a JWT, or maintain an authenticated testing session.

Protected API operations may therefore return authentication errors instead of exercising their full authenticated behavior.

Detailed API specification design and authenticated security experiments are documented in OWASP ZAP and API Security.

Technical reference: [ZAP API Scan](https://www.zaproxy.org/docs/docker/api-scan/). The official documentation confirms that `-S` disables the active scanning phase and `-I` suppresses warning-only failure statuses. 

#### **4.6.6 Automated HIGH-severity security gate**

```yaml
      - name: Enforce ZAP HIGH severity gate
        shell: bash
        run: |
          set -euo pipefail

          REPORT="reports/zap-report.json"

          # A missing or empty report must fail.
          test -s "$REPORT"

          # Validate the expected ZAP report structure.
          jq -e '
            (.site | type == "array") and
            (.site | length > 0)
          ' "$REPORT" > /dev/null

          # Count HIGH-risk findings.
          HIGH_COUNT=$(jq -r '
            [
              .site[].alerts[]?
              | select((.riskcode | tonumber) >= 3)
            ] | length
          ' "$REPORT")

          echo "ZAP HIGH-risk alerts: $HIGH_COUNT"

          if [ "$HIGH_COUNT" -gt 0 ]; then
            jq -r '
              .site[].alerts[]?
              | select((.riskcode | tonumber) >= 3)
              | "HIGH: \(.alert)"
            ' "$REPORT"

            echo "::error::ZAP detected HIGH-risk alerts"
            exit 1
          fi

          echo "ZAP security gate passed"
```

The security gate evaluates the structured ZAP report and applies the project's vulnerability acceptance criteria.

**Report validation**

Before evaluating findings, the workflow establishes that:

- The expected JSON report exists.
- The report is not empty.
- The report contains valid JSON.
- The `site` property contains a nonempty array.

This reduces the possibility of treating missing or obviously malformed assessment evidence as a successful security result.

It is similar in principle to the SBOM validation control introduced in section 4.3.

**Risk classification**

| ZAP risk code | Classification | Custom gate decision |
| ------------- | -------------- | -------------------- |
| 0             | Informational  | Nonblocking          |
| 1             | Low            | Nonblocking          |
| 2             | Medium         | Nonblocking          |
| 3             | High           | Blocking             |


#### **4.6.7 Security assessment artifact retention**

```yaml
      - name: Upload ZAP reports
        if: always()
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
        with:
          name: zap-report
          path: |
            reports/zap-report.html
            reports/zap-report.json
          if-no-files-found: error
          retention-days: 14
```

| Artifact          | Purpose                                                    |
| ----------------- | ---------------------------------------------------------- |
| `zap-report.html` | Human-readable vulnerability assessment                    |
| `zap-report.json` | Machine-readable security assessment and policy evaluation |

The reports are retained for 14 days.

The `if: always()` condition permits available assessment evidence to be uploaded even when the security gate detects blocking vulnerabilities.

The `if-no-files-found: error` configuration causes the upload step to fail if no matching report files are available.

#### **4.6.8 Vulnerability threshold decisions**

The DAST security gate complements the vulnerability enforcement policies implemented elsewhere in the workflow.

| Assessment           | Blocking criteria                                              |
| -------------------- | -------------------------------------------------------------- |
| Semgrep              | Detected blocking scan findings under `--error`                |
| Trivy SCA            | CRITICAL vulnerabilities                                       |
| Checkov              | Noncompliant infrastructure checks without accepted exceptions |
| OPA                  | Project-specific policy violations                             |
| Trivy container scan | Fixable HIGH and CRITICAL vulnerabilities                      |
| ZAP custom gate      | HIGH-risk alerts                                               |

Each assessment uses a policy appropriate to its security evaluation methodology.

Severity classifications from different security tools are not necessarily directly equivalent.

#### **4.6.9 Security considerations**

| Security mechanism                          | Implementation                                      |
| ------------------------------------------- | --------------------------------------------------- |
| Production data isolation                   | Disposable SQLite database                          |
| Credential isolation                        | Randomly generated JWT secret                       |
| Network separation                          | Dedicated Docker network and localhost port binding |
| Application readiness                       | Bounded HTTP health check                           |
| API endpoint identification                 | OpenAPI 3.0.3 specification                         |
| API specification integrity during scanning | Read-only file mount                                |
| Dynamic security assessment                 | OpenAPI-driven passive ZAP assessment               |
| Active attack prevention                    | ZAP `-S` option                                     |
| Evidence validation                         | JSON report existence and structure checks          |
| Automated enforcement                       | HIGH-risk alert threshold                           |
| Assessment traceability                     | HTML and JSON reports retained for 14 days          |
| Environment cleanup                         | Explicit container and network removal              |

**Environment cleanup**:

The workflow now explicitly removes the temporary application container and associated Docker network.

```yaml
- name: Clean up DAST environment
  if: always()
  run: |
    docker rm -f securenotes-dast 2>/dev/null || true
    docker network rm dast-network 2>/dev/null || true
```

| Configuration       | Purpose                                                          |
| ------------------- | ---------------------------------------------------------------- |
| `if: always()`      | Attempts cleanup following successful or unsuccessful assessment |
| `docker rm -f`      | Stops and removes the temporary application container            |
| `docker network rm` | Removes the dedicated DAST network                               |
| `2>/dev/null`       | Suppresses cleanup error output                                  |
| `\|\| true`       | Prevents cleanup errors from independently failing the workflow  |

Removing the application container also removes the disposable SQLite database stored in its writable container filesystem.

The cleanup operation is best-effort rather than independently verified. Suppressed errors could conceal unsuccessful resource removal, although the GitHub-hosted runner provides an additional disposable execution boundary.


#### **4.6.10 Limitations and residual risk**

| Limitation                             | Implication                                                                   |
| -------------------------------------- | ----------------------------------------------------------------------------- |
| Passive scanning only                  | Vulnerabilities requiring active attack payloads may remain undetected        |
| No automated authenticated ZAP session | Protected application behavior is not comprehensively assessed                |
| OpenAPI specification maintenance      | Specification may diverge from the actual application                         |
| No automated OpenAPI validation        | Invalid API definitions may not be detected before scanning                   |
| No measured operation coverage         | Importing eight operations does not establish successful testing of all eight |
| SQLite test database                   | Does not reproduce PostgreSQL-specific behavior                               |
| Development configuration              | May differ from production security behavior                                  |
| Unpinned ZAP container                 | Scanner implementation may change between executions                          |
| Permissive report directory            | `chmod 777` permits broad local filesystem access                             |
| Nonblocking MEDIUM findings            | Identified weaknesses may not prevent artifact promotion                      |
| Limited report structure validation    | Does not independently establish assessment completeness                      |
| Best-effort cleanup                    | Cleanup failures are suppressed                                               |
| Independent application construction   | Assessed image is not necessarily identical to the production artifact        |

The DAST environment also does not enforce the same read-only filesystem and dropped-capability restrictions as the preceding hardened container smoke test.

These environments serve different assessment objectives and should not be treated as equivalent production security configurations. 

**Proposed hardening improvements**:

| Improvement                                     | Benefit                                           |
| ----------------------------------------------- | ------------------------------------------------- |
| Validate OpenAPI during CI                      | Detect invalid API definitions before scanning    |
| Compare Flask routes against OpenAPI operations | Detect API specification drift                    |
| Configure authenticated ZAP contexts            | Expand protected endpoint assessment              |
| Validate alert array structure                  | Reduce potentially misleading passing results     |
| Pin ZAP scanner image digest                    | Improve assessment reproducibility                |
| Restrict report directory permissions           | Reduce unnecessary filesystem access              |
| Verify environment cleanup                      | Establish successful resource removal             |
| Measure API operation coverage                  | Establish which endpoints were actually exercised |

These improvements should be included in the consolidated security remediation register.

#### **4.6.11 Supporting security experiments**

The automated OpenAPI-driven passive assessment is supplemented by additional application security testing documented in OWASP ZAP and API Security.

| Security behavior             | Automated ZAP   | Pytest regression | Production integration |
| ----------------------------- | --------------- | ----------------- | ---------------------- |
| HTTP security headers         | Yes             | Yes               | Yes                    |
| Application availability      | Yes             | Yes               | Yes                    |
| Missing JWT rejection         | Potential       | Yes               | Yes                    |
| Malformed JWT rejection       | Limited         | Yes               | Yes                    |
| Expired JWT rejection         | Limited         | Yes               | No                     |
| Revoked JWT rejection         | Limited         | Yes               | Yes                    |
| Cross-user resource ownership | Not established | Yes               | Yes                    |
| Authenticated note lifecycle  | Not established | Yes               | Yes                    |

These mechanisms provide complementary assessment coverage.

The OpenAPI-driven ZAP assessment evaluates observable HTTP security characteristics, while targeted regression tests establish explicit expectations for authentication, authorization, and application behavior.

A passing passive scan alone does not establish that the application is free of authentication or authorization vulnerabilities.

#### **4.6.12 NIST SSDF alignment**

| Practice | Application                                            |
| -------- | ------------------------------------------------------ |
| PO.3     | Maintain supporting application security testing tools |
| PO.4     | Define and enforce application security criteria       |
| PW\.8    | Test executable software to identify vulnerabilities   |
| RV.1     | Identify and confirm potential vulnerabilities         |
| RV.2     | Assess, prioritize, and remediate vulnerabilities      |

These mappings demonstrate contributions toward SSDF practices rather than complete compliance.

#### **4.6.13 Supporting Documents**

**Run ZAP API passive scan**:

<img src="../images/dast-run-scan-high-gate-clean-up.png" alt="Run ZAP API passive scan" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Enforce ZAP HIGH severity gate**:

<img src="../images/dast-enforce-zap-high-gate.png" alt="Enforce ZAP HIGH severity gate" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 


### **4.7 Aggregate Security Gate (**`security-gate`**)**

#### **Objective**

Consolidate the results of individual application and infrastructure security assessments into a single enforceable security decision.

Rather than requiring independent interpretation of multiple workflow jobs, the aggregate security gate establishes a unified status that can be used by GitHub branch protection rules.

#### **4.7.1 Job configuration**

```yaml
  security-gate:
    if: ${{ always() && github.event_name == 'pull_request' }}
    needs:
      - pytest
      - semgrep
      - sca
      - iac-policy
      - container-check
      - dast
    runs-on: ubuntu-latest

    steps:
      - name: Verify security checks
        env:
          RESULTS: ${{ toJSON(needs) }}
        run: |
          echo "$RESULTS" |
            jq -e 'all(.[]; .result == "success")'
```

#### **4.7.2 Execution architecture**

<img src="../images/workflow-security-gate-execution.svg" alt="GitHub Security Workflow - security-gate execution"  style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:550px">

Aggregation of job results, rather than the chronological execution order of the individual jobs.


#### **4.7.3 Configuration analysis**

| Configuration                         | Purpose                                                             |
| ------------------------------------- | ------------------------------------------------------------------- |
| `always()`                            | Allows the aggregate job to evaluate unsuccessful prerequisite jobs |
| `github.event_name == 'pull_request'` | Restricts the aggregate decision to pull request events             |
| `needs`                               | Establishes dependencies on all six security assessment jobs        |
| `toJSON(needs)`                       | Serializes dependency results into structured JSON                  |
| `RESULTS`                             | Provides job results to the shell environment                       |
| `jq -e`                               | Converts the Boolean evaluation into a command exit status          |
| `all(.[]; .result == "success")`      | Requires every listed job to have completed successfully            |

#### **4.7.4 Security decision mechanism**

GitHub Actions provides the `needs` context containing information about the jobs on which the current job depends.

A simplified example of this information is:

```json
{
  "pytest": {
    "result": "success"
  },
  "semgrep": {
    "result": "success"
  },
  "sca": {
    "result": "success"
  },
  "iac-policy": {
    "result": "success"
  },
  "container-check": {
    "result": "success"
  },
  "dast": {
    "result": "success"
  }
}
```

The aggregate security decision is performed using:

```shell
echo "$RESULTS" |
  jq -e 'all(.[]; .result == "success")'
```

The `all()` function evaluates the specified condition against every job result.

| Prerequisite result | Satisfies gate requirement |
| ------------------- | -------------------------- |
| `success`           | Yes                        |
| `failure`           | No                         |
| `cancelled`         | No                         |
| `skipped`           | No                         |

The gate therefore follows a **fail-closed security model**. Missing successful execution of an expected prerequisite does not satisfy the security requirement.

#### **4.7.5 Branch protection integration**

The aggregate security gate provides a status check that can be required through GitHub branch protection.

This establishes a separation between security assessment and enforcement:

| Component                | Responsibility                                        |
| ------------------------ | ----------------------------------------------------- |
| Individual security jobs | Perform technical security assessments                |
| Aggregate security gate  | Consolidate assessment results                        |
| Branch protection        | Prevent merging when required checks are unsuccessful |

A failed workflow alone does not necessarily prevent merging. Branch protection provides the repository-level enforcement mechanism. 

<img src="../images/branch-protection-sec-gate.png" alt="GitHub Branch Protection"  style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:550px">

#### **4.7.6 Security considerations**

The aggregate gate provides several architectural advantages:

- Centralized security decision-making.
- Explicit dependency requirements.
- Automated enforcement of security criteria.
- Reduced risk of overlooking failed or skipped assessments.
- Integration with repository change management.
- A consistent status check for branch protection.

#### **4.7.7 Limitations and residual risk**

| Limitation                            | Implication                                                                                        |
| ------------------------------------- | -------------------------------------------------------------------------------------------------- |
| Job status evaluation only            | Cannot independently establish the quality or completeness of security assessments                 |
| Dependence on individual job policies | Nonblocking vulnerabilities may remain present                                                     |
| Branch protection configuration       | Enforcement depends on correct repository settings                                                 |
| Administrative bypass permissions     | Authorized identities may be capable of bypassing restrictions                                     |
| Pull request execution only           | Manual runs do not currently execute the aggregate security gate                                   |
| Fixed dependency list                 | Newly introduced security jobs must be explicitly incorporated if they are intended to be required |

The planned scheduled security workflow enhancement will address the pull-request-only limitation by extending the aggregate gate to other comprehensive execution scenarios.

#### **4.7.8 NIST SSDF alignment**

| Practice | Application                                              |
| -------- | -------------------------------------------------------- |
| PO.3     | Maintain integrated security toolchains                  |
| PO.4     | Define and enforce criteria for software security checks |
| PS.1     | Protect software through controlled repository changes   |
| PW\.7    | Enforce successful code analysis requirements            |
| PW\.8    | Enforce successful executable software testing           |
| RV.2     | Enforce established vulnerability acceptance criteria    |

## **5. Security Evidence and Artifact Retention**

The security validation workflow generates and retains machine-readable and human-readable security assessment artifacts to support vulnerability investigation, remediation verification, and historical analysis.

| Job               | Artifact file         | Format         | Retention |
| ----------------- | --------------------- | -------------- | --------- |
| `sca`             | `sbom.json`           | CycloneDX JSON | 90 days   |
| `iac-policy`      | `checkov-report.json` | JSON           | 30 days   |
| `iac-policy`      | `opa-report.txt`      | Text           | 30 days   |
| `iac-policy`      | `opa-violations.json` | JSON           | 30 days   |
| `container-check` | `trivy-report.json`   | JSON           | 30 days   |
| `dast`            | `zap-report.html`     | HTML           | 14 days   |
| `dast`            | `zap-report.json`     | JSON           | 14 days   |

### **Security artifact retention periods**

|Artifact Report|Retention period|
|--|--|
|Dependency SBOM|**90 days**|
|Checkov assessment|**30 days**|
|OPA assessment|**30 days**|
|Trivy image assessment|**30 days**|
|OWASP ZAP assessment|**14 days**|

### **5.1 Evidence preservation decisions**

Security assessment reports are generated before blocking vulnerability gates where practical.

Artifact upload steps use `if: always()` where preserving available evidence following a failed assessment is desirable.

Raw Terraform plans are deliberately excluded from artifact retention because they may contain sensitive infrastructure configuration information.

Artifact retention is finite. Evidence required for long-term project documentation must be preserved separately before its expiration.

### **5.2 Evidence limitations**

Pytest, Semgrep, Terraform validation, Hadolint, and aggregate security gate results are currently available primarily through GitHub Actions execution logs.

Dedicated machine-readable reports could be introduced for additional tools in future iterations.

## **6. Consolidated Security Assessment**

### **6.1 Implemented security controls**

| Security domain                      | Technology                           | Control type                           |
| ------------------------------------ | ------------------------------------ | -------------------------------------- |
| Functional and authorization testing | Pytest                               | Preventive release gate                |
| Source code security                 | Semgrep                              | Detective analysis and preventive gate |
| Dependency visibility                | CycloneDX                            | Inventory and evidence                 |
| Dependency vulnerability assessment  | Trivy                                | Detective analysis and preventive gate |
| Infrastructure security              | Checkov                              | Detective analysis and preventive gate |
| Infrastructure governance            | OPA                                  | Preventive policy enforcement          |
| Container construction               | Hadolint                             | Preventive release gate                |
| Container runtime validation         | Docker                               | Security verification                  |
| Container vulnerability assessment   | Trivy                                | Detective analysis and preventive gate |
| Dynamic application security         | OWASP ZAP                            | Detective analysis and preventive gate |
| Repository change control            | Aggregate gate and branch protection | Preventive enforcement                 |

### **6.2 Architectural security principles**

The security validation workflow incorporates the following architectural principles:

- **Shift-left security:** Security assessments are introduced early in the development lifecycle.
- **Defense in depth:** Independent security tools evaluate different aspects of the application.
- **Least privilege:** Security validation does not require production AWS credentials or registry write permissions.
- **Environment isolation:** Disposable containers and databases are used for application testing.
- **Policy as Code:** Security requirements are expressed as executable policies.
- **Evidence-based assessment:** Structured reports support investigation and verification.
- **Automated enforcement:** Security failures prevent successful completion of the aggregate gate.
- **Risk-based security:** Vulnerability thresholds and documented exceptions reflect the project's operational requirements.

### **6.3 Conclusion**

The SecureNotes security validation workflow integrates multiple security assessment methodologies into a unified continuous integration process.

The workflow evaluates application functionality, source code, third-party dependencies, infrastructure configuration, container security, and observable application behavior before changes are accepted into the production branch.

Although successful execution does not establish the absence of vulnerabilities, it provides repeatable evidence that the application's defined security requirements have been evaluated.

The documented limitations and residual risks establish a foundation for subsequent security improvements and continuous refinement of the DevSecOps process.
 