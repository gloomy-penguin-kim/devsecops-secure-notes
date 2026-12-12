# `terraform-plan.yml`**: Authenticated Infrastructure Security Assessment**

## **1. Objective**

The authenticated Terraform planning workflow extends the SecureNotes infrastructure security assessment process by introducing temporary AWS authentication into an otherwise non-provisioning Terraform workflow.

Its primary objectives are to demonstrate federated cloud authentication, validate infrastructure configuration using normal AWS provider initialization, evaluate proposed infrastructure changes against custom security policies, and retain structured assessment evidence.

The workflow does not automatically create, modify, or destroy AWS infrastructure.

**Scope:** The Terraform configuration describes the S3 laboratory infrastructure introduced during Lab 7. It does not currently manage the production Lightsail service, ECR repository, or Neon PostgreSQL database.

## **2. Infrastructure assessment architecture**

SecureNotes implements two complementary infrastructure assessment mechanisms.

<img src="../images/terraform-execution-plan.png" alt="Terraform Execution Plan" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

### **2.1 Comparison of planning environments**

| Characteristic                 | `security.yml`                      | `terraform-plan.yml`                    |
| ------------------------------ | ----------------------------------- | --------------------------------------- |
| Purpose                        | Pre-merge infrastructure assessment | Authenticated infrastructure assessment |
| AWS credentials                | Mock credentials                    | Temporary STS credentials               |
| `ci_mode`                      | `true`                              | `false`                                 |
| Provider credential validation | Skipped                             | Enabled                                 |
| AWS account identification     | Skipped                             | Enabled                                 |
| Terraform refresh              | Explicitly disabled                 | Default behavior                        |
| Checkov assessment             | Included                            | Not repeated                            |
| OPA policy evaluation          | Included                            | Included                                |
| Infrastructure provisioning    | Not permitted by workflow           | Not performed                           |
| Production drift detection     | No                                  | Not currently implemented               |

Separating these workflows allows ordinary pull request validation to remain independent of real AWS credentials.

The authenticated workflow introduces a controlled trust relationship with AWS without unnecessarily granting infrastructure modification permissions.

## **3. Workflow configuration**

**Source:** [`.github/workflows/terraform-plan.yml`](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/blob/main/.github/workflows/terraform-plan.yml?utm_source=chatgpt.com)

### **3.1 Execution triggers**

```yaml
on:
  workflow_dispatch:

  schedule:
    - cron: '25 14 * * 1'
```

| Trigger             | Purpose                                           |
| ------------------- | ------------------------------------------------- |
| `workflow_dispatch` | On-demand authenticated infrastructure assessment |
| `schedule`          | Weekly reassessment                               |
| Monday, 14:25 UTC   | Scheduled execution time                          |

This corresponds to 8:25 AM Central Standard Time or 9:25 AM Central Daylight Time.

The workflow is deliberately scheduled one hour after the comprehensive security validation workflow. This distributes scheduled assessment activity, although it does not establish a dependency requiring the earlier workflow to succeed.

### **3.2 Concurrency**

```yaml
concurrency:
  group: terraform-authenticated-planning
  cancel-in-progress: false
```

The concurrency configuration prevents multiple executions in this group from running simultaneously.

An active assessment is not cancelled when another execution is submitted. GitHub Actions may replace an existing pending execution with a newer pending execution.

This mechanism reduces overlapping authenticated assessments but does not coordinate external Terraform operations or separate workflows using different concurrency groups.

### **3.3 Job configuration**

```
jobs:
  terraform-plan:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    timeout-minutes: 15

    permissions:
      contents: read
      id-token: write

    defaults:
      run:
        working-directory: infrastructure
```

| Configuration           | Purpose                                                          |
| ----------------------- | ---------------------------------------------------------------- |
| Main branch restriction | Restricts authenticated planning to the production source branch |
| `ubuntu-latest`         | Provides the workflow execution environment                      |
| Fifteen-minute timeout  | Bounds assessment duration                                       |
| `contents: read`        | Permits repository retrieval                                     |
| `id-token: write`       | Permits GitHub OIDC token acquisition                            |
| Working directory       | Locates Terraform and Rego configuration                         |

The main branch restriction supplements the AWS IAM trust policy.

GitHub Actions permissions determine what the workflow may request from GitHub. AWS IAM permissions independently determine which AWS operations the assumed identity may perform.

## **4. Infrastructure configuration scope**

The authenticated workflow evaluates Terraform definitions contained within `infrastructure/`.

| File                  | Responsibility                                   |
| --------------------- | ------------------------------------------------ |
| `main.tf`             | AWS provider configuration and primary S3 bucket |
| `logging.tf`          | Dedicated S3 access logging infrastructure       |
| `policy.rego`         | Custom infrastructure governance policy          |
| `.terraform.lock.hcl` | Selected provider versions and package checksums |

### **4.1 Planned infrastructure architecture**

<img src="../images/terraform-planned-infrastructure.png" alt="Terraform Infrastructure Plan" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

The Terraform configuration demonstrates security-conscious infrastructure design, including encryption, public access prevention, resource governance, access logging, and lifecycle management.

These are proposed infrastructure controls evaluated during planning. They must not be represented as deployed AWS resources merely because their Terraform definitions pass assessment.

### **4.2 Infrastructure security requirements**

| Requirement                        | Terraform configuration                            |
| ---------------------------------- | -------------------------------------------------- |
| Public access prevention           | All four S3 public access block settings enabled   |
| Primary data encryption            | SSE-KMS                                            |
| Logging bucket encryption          | SSE-S3 using AES-256                               |
| Object recovery                    | Versioning enabled on both buckets                 |
| Access auditing                    | Dedicated server access logging destination        |
| Restricted log delivery            | S3 logging service principal and source conditions |
| Resource governance                | Nonempty `Project` tags                            |
| Event-driven monitoring foundation | EventBridge notifications                          |
| Storage lifecycle management       | Object expiration and multipart upload cleanup     |

EventBridge notifications provide a foundation for monitoring and incident response. Additional rules and targets would be necessary to implement actual alert delivery.

### **4.3 Infrastructure data retention**

There is also an explicit **S3 lifecycle retention policies** in the Terraform configuration, separate from the GitHub Actions artifact retention policies.

| Resource       | Retention mechanism                  | Period  |
| -------------- | ------------------------------------ | ------- |
| Primary bucket | Noncurrent object version expiration | 90 days |
| Primary bucket | Incomplete multipart upload cleanup  | 7 days  |
| Logging bucket | Current log object expiration        | 90 days |
| Logging bucket | Noncurrent object version expiration | 30 days |
| Logging bucket | Incomplete multipart upload cleanup  | 7 days  |

Current objects in the primary bucket are not expired by its lifecycle rule.

In a versioned logging bucket, expiration of a current object generally creates a delete marker. Historical versions are subsequently governed by the noncurrent version expiration rule.

These retention periods represent laboratory configuration requirements rather than a formal production data retention policy.

### **4.4 Documented security exceptions**

| Checkov rule  | Affected resource | Justification                                                                   |
| ------------- | ----------------- | ------------------------------------------------------------------------------- |
| `CKV_AWS_144` | Primary bucket    | No cross-region replication requirement for temporary laboratory infrastructure |
| `CKV_AWS_144` | Logging bucket    | No cross-region disaster recovery requirement                                   |
| `CKV_AWS_145` | Logging bucket    | SSE-S3 selected for compatibility with S3 server access log delivery            |

These exceptions are declared within the Terraform resource definitions and are evaluated by Checkov in the pre-merge security workflow.

An exception documents acceptance of a requirement deviation; it does not establish that the original security requirement has been satisfied.

## **5. Terraform preparation and validation**

### **5.1 Repository checkout**

```yaml
- name: Checkout repository
  uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
  with:
    persist-credentials: false
```

The checkout action is pinned to a specific commit SHA.

Disabling credential persistence prevents the checkout action from leaving repository authentication credentials configured for subsequent Git operations.

### **5.2 Terraform installation**

```yaml
- name: Set up Terraform
  uses: hashicorp/setup-terraform@dfe3c3f87815947d99a8997f908cb6525fc44e9e
  with:
    terraform_version: "1.17.2"
    terraform_wrapper: false
```

Both the setup action revision and Terraform executable version are explicitly specified.

Disabling the Terraform wrapper allows subsequent commands to invoke the Terraform executable directly.

### **5.3 Provider initialization**

```yaml
- name: Terraform init
  run: terraform init -input=false -lockfile=readonly
```

| Parameter            | Purpose                                                              |
| -------------------- | -------------------------------------------------------------------- |
| `-input=false`       | Prevents interactive prompts                                         |
| `-lockfile=readonly` | Prevents automatic modification of the provider dependency lock file |

The AWS provider constraint is defined in `main.tf`:

```text
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

The version constraint establishes an acceptable provider release range, while the dependency lock file records the selected version and package checksums.

Together, these mechanisms improve provider installation reproducibility and reduce unexpected dependency changes.

### **5.4 Static configuration validation**

```yaml
- name: Terraform validate
  run: terraform validate
```

Terraform validation evaluates configuration syntax and internal consistency before the workflow acquires AWS credentials.

It does not independently establish infrastructure security, deployment feasibility, or compliance with organizational requirements.

## **6. Federated AWS Authentication**

### **6.1 Authentication architecture**

<img src="../images/terraform-authenticated-architecture.png" alt="Terraform Infrastructure Plan" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:400px"> 

The workflow uses federated authentication rather than permanent AWS access keys stored in GitHub Actions secrets.

AWS Security Token Service establishes a temporary role session after validating the supplied identity token against the IAM trust policy.

### **6.2 AWS authentication configuration**

```yaml
- name: Configure AWS credentials using OIDC
  uses: aws-actions/configure-aws-credentials@dc15517bef6b1d2dbba9c6871a971c61ecfbc08e
  with:
    role-to-assume: arn:aws:iam::973750561741:role/github-actions-terraform-plan
    aws-region: us-east-1
    role-session-name: terraform-plan-${{ github.run_id }}
    role-duration-seconds: 900
```

| Configuration                       | Security purpose                                                |
| ----------------------------------- | --------------------------------------------------------------- |
| Commit-pinned authentication action | Establishes action revision identity                            |
| Dedicated planning role             | Separates infrastructure assessment from application deployment |
| AWS region                          | Establishes the intended regional context                       |
| Workflow-specific session name      | Supports correlation with AWS activity records                  |
| 900-second session duration         | Limits temporary credential lifetime to 15 minutes              |

The workflow does not need to store or retrieve persistent AWS access keys.

### **6.3 Separation of AWS responsibilities**

The project uses separate IAM roles for production deployment and authenticated infrastructure planning.

<img src="../images/terraform-aws-aim-roles.png" alt="Terraform Infrastructure Plan" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:500px">  

According to the existing AWS Terraform implementation documentation, the planning role was created without attached AWS permission policies.

Its purpose is to demonstrate authenticated provider planning without granting resource provisioning permissions.

The current live IAM configuration should be independently verified before treating this permission state as guaranteed.

### **6.4 IAM trust policy**

The corrected trust policy is documented as follows:

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Principal": {
                "Federated": "arn:aws:iam::973750561741:oidc-provider/token.actions.githubusercontent.com"
            },
            "Action": "sts:AssumeRoleWithWebIdentity",
            "Condition": {
                "StringEquals": {
                    "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
                    "token.actions.githubusercontent.com:sub": "repo:gloomy-penguin-kim@183440731/devsecops-secure-notes@1472582761:ref:refs/heads/main"
                }
            }
        }
    ]
}
```

The trust policy evaluates two important token claims.

| Claim            | Required value                            | Purpose                                  |
| ---------------- | ----------------------------------------- | ---------------------------------------- |
| Audience (`aud`) | `sts.amazonaws.com`                       | Restricts the intended token audience    |
| Subject (`sub`)  | Exact repository identity and main branch | Restricts the authorized GitHub identity |

The subject includes immutable numeric owner and repository identifiers.

The trust policy establishes **who may assume the role**. It does not independently establish which AWS resources the resulting identity may access.

### **6.5 Authentication and authorization distinction**

| Mechanism               | Security responsibility                              |
| ----------------------- | ---------------------------------------------------- |
| GitHub OIDC             | Establishes workflow identity                        |
| IAM trust policy        | Determines whether that identity may assume the role |
| AWS STS                 | Issues temporary credentials                         |
| IAM permission policies | Determine permitted AWS operations                   |
| Terraform configuration | Describes proposed infrastructure                    |
| OPA policy              | Evaluates infrastructure governance requirements     |

A successful authentication operation must not be interpreted as unrestricted AWS authorization.

### **6.6 Verify authenticated identity**

```yaml
- name: Verify AWS identity
  run: aws sts get-caller-identity
```

This command returns information about the identity associated with the temporary credentials.

An illustrative response is:

```json
{
    "UserId": "<role-id>:terraform-plan-<run-id>",
    "Account": "973750561741",
    "Arn": "arn:aws:sts::973750561741:assumed-role/github-actions-terraform-plan/terraform-plan-<run-id>"
}
```

AWS does not require an IAM permission grant for `GetCallerIdentity`. Consequently, an identity can successfully execute this operation without possessing permissions to create, modify, or inspect ordinary AWS resources 

[This command demonstrates authenticated identity](https://docs.aws.amazon.com/STS/latest/APIReference/API_GetCallerIdentity.html?utm_source=chatgpt.com), not broad resource authorization.

The current implementation displays the identity but does not independently assert the returned account number and role ARN.

## **7. Authenticated Terraform Planning**

### **7.1 Provider validation configuration**

The Terraform provider supports two execution modes.

```text
variable "ci_mode" {
  description = "Enable offline speculative planning for CI policy checks."
  type        = bool
  default     = false
}

provider "aws" {
  region = "us-east-1"

  skip_credentials_validation = var.ci_mode
  skip_requesting_account_id  = var.ci_mode
  skip_metadata_api_check     = var.ci_mode
  skip_region_validation      = var.ci_mode
}
```

| Provider setting            | Speculative planning | Authenticated planning |
| --------------------------- | -------------------- | ---------------------- |
| Skip credential validation  | `true`               | `false`                |
| Skip account identification | `true`               | `false`                |
| Skip metadata API checks    | `true`               | `false`                |
| Skip region validation      | `true`               | `false`                |

The authenticated workflow disables the provider's CI-specific bypass settings, allowing normal provider validation behavior.

### **7.2 Generate the execution plan**

```yaml
- name: Generate authenticated Terraform plan
  run: |
    terraform plan \
      -input=false \
      -var="ci_mode=false" \
      -out=tfplan.binary
```

The workflow generates a saved Terraform execution plan describing proposed infrastructure changes.

Unlike the speculative pre-merge workflow, it does not explicitly disable Terraform's refresh behavior.

However, refresh is meaningful only when Terraform has state identifying existing managed resources and sufficient permissions to inspect them.

### **7.3 Planning versus provisioning**

Terraform separates proposed infrastructure operations from their execution.

| Operation            | Included in workflow? |
| -------------------- | --------------------- |
| `terraform init`     | Yes                   |
| `terraform validate` | Yes                   |
| `terraform plan`     | Yes                   |
| `terraform show`     | Yes                   |
| `terraform apply`    | No                    |
| `terraform destroy`  | No                    |
| `terraform import`   | No                    |

The saved execution plan describes proposed operations but is not applied to AWS infrastructure.

[Terraform planning and applying are distinct operations.](https://developer.hashicorp.com/terraform/cli/commands/plan)  

### **7.4 Convert the plan into machine-readable form**

```yaml
- name: Convert plan to JSON
  run: terraform show -json tfplan.binary > tfplan.json
```

The binary execution plan is converted to JSON for automated policy evaluation.

<img src="../images/terraform-to-opa-policy-eval.png" alt="Terraform Execution Plan" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

The JSON representation exposes proposed resource changes and configuration values to the policy engine.

Both the binary and JSON plan files must be treated as potentially sensitive because saved [Terraform plans](https://developer.hashicorp.com/terraform/cli/commands/plan) can contain sensitive configuration values in plaintext.


### **7.5 Production drift detection limitation**

The authenticated workflow does not constitute production infrastructure drift detection.

| Requirement for meaningful drift detection                | Current implementation |
| --------------------------------------------------------- | ---------------------- |
| Terraform configuration representing production resources | Not implemented        |
| Persistent state tracking deployed resources              | Not established        |
| AWS permissions to inspect managed resources              | Not established        |
| Comparison against actual production configuration        | Not implemented        |
| Scheduled authenticated execution                         | Implemented            |
| Automated policy assessment                               | Implemented            |

The existing production Lightsail environment is managed separately from the Terraform laboratory configuration.

Authenticating Terraform against AWS does not automatically establish a relationship between the Terraform configuration and deployed production resources.

## **8. Policy as Code Assessment**

### **8.1 OPA installation**

```yaml
- name: Set up OPA
  uses: open-policy-agent/setup-opa@b2b258e089860efaadaaf71bf6e3aecb4a3eeff1
  with:
    version: "1.23.0"
```

The workflow explicitly identifies both the setup action revision and the OPA executable version.

This improves policy evaluation reproducibility.

### **8.2 Policy validation**

```yaml
- name: Validate Rego policy
  run: opa check policy.rego
```

The Rego policy is checked before evaluating the Terraform plan.

This distinguishes policy implementation errors from infrastructure policy violations.

### **8.3 Infrastructure governance requirement**

The custom Rego policy requires S3 buckets represented in the Terraform resource changes to contain a nonempty `Project` tag whenever a proposed post-change resource exists.

**Source:** [`infrastructure/policy.rego`](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/blob/main/infrastructure/policy.rego)

```rego
package main

import rego.v1

deny contains msg if {
    resource := input.resource_changes[_]

    resource.type == "aws_s3_bucket"

    resource.change.after != null

    tags := object.get(resource.change.after, "tags", {})

    not valid_project_tag(tags)

    msg := sprintf(
        "S3 bucket %s must have a nonempty Project tag",
        [resource.address],
    )
}

valid_project_tag(tags) if {
    project := object.get(tags, "Project", "")
    is_string(project)
    trim_space(project) != ""
}
```

The policy supports resource identification, accountability, cost allocation, and infrastructure governance.

### **8.4 Policy evaluation logic**

<img src="../images/terraform-evaluate-resource-change.png" alt="Terraform Execution Plan" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:400px"> 

#### **Policy decision matrix**

| Resource type      | Proposed resource | Project tag        | Expected result |
| ------------------ | ----------------- | ------------------ | --------------- |
| S3 bucket          | Present           | `"DevSecOps-Lab7"` | No violation    |
| S3 bucket          | Present           | Missing            | Violation       |
| S3 bucket          | Present           | Empty string       | Violation       |
| S3 bucket          | Present           | Whitespace only    | Violation       |
| S3 bucket          | Present           | Non-string value   | Violation       |
| S3 bucket          | Being removed     | Not applicable     | Ignored         |
| Other AWS resource | Present           | Missing            | Ignored         |

The policy evaluates S3 bucket governance requirements only. It does not enforce the complete set of infrastructure security requirements evaluated by Checkov.

These are expected policy outcomes derived from the Rego implementation, not results from a separately executed automated policy test suite.

### **8.5 Evaluate the complete denial set**

```shell
set -euo pipefail

opa eval \
  --fail \
  --data policy.rego \
  --input tfplan.json \
  --format raw \
  'data.main.deny' > opa-violations.json
```

The workflow evaluates the complete collection of policy violations rather than querying individual denial messages.

This represents an improvement over the original evaluation expression.

| Evaluation expression | Behavior                             |
| --------------------- | ------------------------------------ |
| `data.main.deny[_]`   | Evaluates individual denial messages |
| `data.main.deny`      | Evaluates the complete denial set    |

When no violations exist, the complete set is represented as an empty JSON array:

```json
[]
```

When violations exist, it may produce a result such as:

```json
[
    "S3 bucket aws_s3_bucket.lab7_bucket must have a nonempty Project tag"
]
```

[OPA's](https://www.openpolicyagent.org/docs/cli) `--fail` option rejects undefined query results and evaluation errors. The workflow separately evaluates the number of returned violations. 

### **8.6 Validate policy result structure**

```shell
jq -e 'type == "array"' opa-violations.json > /dev/null

COUNT=$(jq 'length' opa-violations.json)
```

The workflow requires the policy result to contain the expected JSON structure before evaluating its contents.

An invalid or unavailable result must not be interpreted as a successful assessment.

### **8.7 Explicit policy enforcement**

```shell
if [ "$COUNT" -gt 0 ]; then
  exit 1
fi
```

The shell script establishes an explicit failure condition when policy violations are present.

| Policy evaluation result          | Workflow outcome |
| --------------------------------- | ---------------- |
| Valid empty array                 | Pass             |
| Valid array containing violations | Fail             |
| Undefined query result            | Fail             |
| Invalid JSON                      | Fail             |
| Unexpected result structure       | Fail             |
| OPA execution error               | Fail             |

This separates successful policy execution from successful policy compliance.

A remaining limitation is that the workflow validates the output structure, but does not independently validate the expected Terraform input structure or the presence of resource changes. An empty denial set could therefore require additional contextual validation.

## **9. Assessment Evidence and Retention**

### **9.1 Human-readable assessment report**

The policy evaluation step generates a structured text report.

```shell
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
```

The report associates the policy assessment with a source revision and UTC execution timestamp.

The `tee` command simultaneously writes the report to a file and exposes its contents in the workflow execution log.

### **9.2 Evidence artifact retention**

```yaml
- name: Upload OPA assessment
  if: always()
  uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
  with:
    name: authenticated-terraform-policy-report
    path: |
      infrastructure/opa-report.txt
      infrastructure/opa-violations.json
    retention-days: 30
    if-no-files-found: warn
```

| Property                | Configuration                           |
| ----------------------- | --------------------------------------- |
| Artifact name           | `authenticated-terraform-policy-report` |
| Human-readable report   | `opa-report.txt`                        |
| Machine-readable report | `opa-violations.json`                   |
| Retention period        | 30 days                                 |
| Upload condition        | `always()`                              |
| Missing files           | Warning                                 |

The upload operation is attempted even following policy assessment failure, provided the runner remains available.

Missing reports do not independently cause the artifact upload step to fail.

### **9.3 Sensitive plan file cleanup**

```yaml
- name: Remove temporary Terraform plan files
  if: always()
  run: rm -f tfplan.binary tfplan.json
```

Only the derived policy assessment reports are retained as workflow artifacts.

| File                  | Uploaded | Cleanup              |
| --------------------- | -------- | -------------------- |
| `tfplan.binary`       | No       | Explicitly removed   |
| `tfplan.json`         | No       | Explicitly removed   |
| `opa-report.txt`      | Yes      | Retained as artifact |
| `opa-violations.json` | Yes      | Retained as artifact |

This reduces unnecessary retention of raw infrastructure configuration information.

The cleanup operation does not constitute secure erasure and cannot guarantee removal following abrupt runner termination.

## **10. Security Considerations**

| Security consideration                 | Implemented control                            |
| -------------------------------------- | ---------------------------------------------- |
| Permanent AWS credentials              | Federated OIDC authentication                  |
| Excessive cloud permissions            | Dedicated planning role                        |
| Unauthorized repository identity       | Exact OIDC subject matching                    |
| Excessive credential lifetime          | Fifteen-minute AWS session                     |
| Cloud activity traceability            | Workflow-specific role session name            |
| Unexpected provider changes            | Read-only dependency lock file                 |
| Invalid Terraform configuration        | Terraform validation                           |
| Invalid policy implementation          | OPA validation                                 |
| Infrastructure governance violations   | Custom Rego policy                             |
| Incorrect assessment interpretation    | Explicit violation count and result validation |
| Unintended infrastructure provisioning | No Terraform apply operation                   |
| Overlapping assessments                | Workflow concurrency configuration             |
| Sensitive infrastructure disclosure    | Raw plan exclusion and cleanup                 |
| Missing historical assessment evidence | Structured reports with 30-day retention       |

## **11. Demonstrated Authentication Failure and Remediation**

During initial implementation, the authenticated planning workflow encountered an AWS `AccessDenied` response when attempting to assume the planning role.

The configured trust policy expected a conventional repository subject identifier, while the actual GitHub OIDC token contained immutable numeric owner and repository identifiers.

### **11.1 Authentication failure investigation**

| Evidence               | Recorded result                        |
| ---------------------- | -------------------------------------- |
| Failed operation       | `AssumeRoleWithWebIdentity`            |
| AWS error              | `AccessDenied`                         |
| Investigation source   | AWS CloudTrail                         |
| CloudTrail event ID    | `077d9a4c-b721-4423-998d-573875b19628` |
| Documented root cause  | OIDC subject mismatch                  |
| Corrective action      | Exact subject matching                 |
| Permissions escalation | None documented                        |

### **11.2 Corrective action**

The original trust policy expected:

```text
repo:gloomy-penguin-kim/devsecops-secure-notes:ref:refs/heads/main
```

The actual identity subject contained additional immutable identifiers:

```text
repo:gloomy-penguin-kim@183440731/devsecops-secure-notes@1472582761:ref:refs/heads/main
```

The trust policy was updated to match the actual identity rather than introducing wildcard matching or broadening the authorized repository scope.

This demonstrates an important security engineering principle:

**Authentication failures should be resolved by correcting identity requirements, not by unnecessarily weakening access controls.**

### **11.3 Supporting evidence**

The detailed investigation is retained in `documents/readme/aws-terraform.md`.

**Initial OIDC authentication failure**:

![Initial OIDC authentication failure](../images/workflow-terraform-yml-fail.png)

**Authenticated Terraform workflow success**: 

![Authenticated Terraform workflow success](../images/workflow-terraform-yml-success.png)

**IAM planning role and permissions**:

<img src="../images/terraform-planning-role.png" alt="Terraform Plannomg Role" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Corrected IAM trust policy**:

<img src="../images/terraform-trust-policy.png" alt="Terraform Plannomg Role" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Successful STS identity verification**:

<img src="../images/terraform-caller-identity.png" alt="Terraform - Successful STS identity verification" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Structured policy assessment**:

<img src="../images/terraform-opa-assessment.png" alt=" Structured policy assessment" style="background-color: #ffffff; padding: 10px; border-radius: 6px;"> 

**Retained policy report artifact**:

<img src="../images/terraform-opa-artifact.png" alt="Terraform - Retained policy report artifact" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 


Additional recommended screenshots:

| Suggested filename              | Evidence                             |
| ------------------------------- | ------------------------------------ |
| `terraform-planning-role.png`   | IAM planning role and permissions    |
| `terraform-trust-policy.png`    | Corrected IAM trust policy           |
| `terraform-caller-identity.png` | Successful STS identity verification |
| `terraform-opa-assessment.png`  | Structured policy assessment         |
| `terraform-opa-artifact.png`    | Retained policy report artifact      |

[GitHub Actions: Authenticated Terraform Planning](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/actions/workflows/terraform-plan.yml)

[AWS IAM: Terraform planning role](https://us-east-1.console.aws.amazon.com/iam/home)

## **12. Limitations and Residual Risk**

| Limitation                                    | Implication                                                                |
| --------------------------------------------- | -------------------------------------------------------------------------- |
| Laboratory infrastructure scope               | Production Lightsail configuration is not assessed                         |
| No persistent production Terraform state      | Meaningful production drift detection is unavailable                       |
| Limited AWS permissions                       | Existing cloud resource inspection is restricted                           |
| Narrow custom OPA policy                      | Only the defined S3 tagging requirement is evaluated                       |
| No automated Rego unit test suite             | Policy correctness is not independently regression-tested                  |
| No Terraform input structure validation       | Unexpected input may produce an empty denial set                           |
| Identity displayed rather than asserted       | Expected role and account are not independently validated by the shell     |
| Credentials available to subsequent job steps | AWS credentials remain exposed to later execution steps during the session |
| Thirty-day artifact retention                 | Older policy assessments may expire                                        |
| Missing artifact warning                      | Assessment evidence availability is not independently enforced             |
| Temporary plan file protection                | Restrictive file creation permissions are not explicitly configured        |
| Scheduled execution only                      | Continuous cloud security monitoring is not established                    |

### **12.1 Proposed hardening improvements**

| Improvement                                                         | Benefit                                                  | Effort   |
| ------------------------------------------------------------------- | -------------------------------------------------------- | -------- |
| Validate Terraform plan JSON structure                              | Reduce false compliance outcomes                         | Low      |
| Assert expected AWS account and assumed role                        | Strengthen identity assurance                            | Low      |
| Configure restrictive plan file permissions                         | Reduce sensitive file exposure                           | Low      |
| Require assessment artifacts                                        | Strengthen evidence availability                         | Low      |
| Explicitly remove temporary AWS credential variables after planning | Reduce credential exposure during subsequent steps       | Low      |
| Add Rego policy unit tests                                          | Validate expected policy behavior                        | Moderate |
| Expand infrastructure governance requirements                       | Increase custom policy coverage                          | Moderate |
| Establish protected remote Terraform state                          | Support persistent infrastructure management             | High     |
| Import and manage production infrastructure                         | Establish meaningful production configuration assessment | High     |

These improvements should be transferred to the consolidated security remediation register rather than implemented solely for the purpose of completing this documentation.

## **13. NIST SSDF Alignment**

| Practice | Application                                                  |
| -------- | ------------------------------------------------------------ |
| PO.1     | Infrastructure security and governance requirements          |
| PO.3     | Automated infrastructure assessment toolchain                |
| PO.4     | Explicit policy enforcement criteria                         |
| PO.5     | Controlled assessment environments and temporary credentials |
| PS.1     | Restricted access to cloud infrastructure operations         |
| PW\.4    | Controlled Terraform provider dependency selection           |
| PW\.7    | Automated evaluation of infrastructure configuration         |
| PW\.9    | Security-conscious infrastructure configuration              |
| RV.1     | Identification of infrastructure policy violations           |
| RV.2     | Supports remediation of identified configuration weaknesses  |

These mappings represent contributions toward NIST SSDF Version 1.1 practices rather than complete compliance.

## **14. Conclusion**

The authenticated Terraform planning workflow demonstrates how cloud authentication and infrastructure security assessment can be integrated without granting automated provisioning responsibilities to the CI/CD pipeline.

The separation between speculative pre-merge planning and authenticated infrastructure planning reduces unnecessary credential exposure while providing an additional opportunity to validate provider behavior and cloud identity.

The workflow combines federated authentication, bounded temporary credential sessions, explicit provider dependency controls, Terraform configuration validation, policy as code enforcement, and retained assessment evidence.

Its principal limitation is that the evaluated Terraform configuration represents laboratory infrastructure rather than the actual production deployment environment.

The implementation therefore establishes a foundation for future authenticated infrastructure governance, but does not currently provide comprehensive production infrastructure management or drift detection.

### **Technical references**

- [HashiCorp: Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan?utm_source=chatgpt.com)
- [HashiCorp: Terraform show](https://developer.hashicorp.com/terraform/cli/commands/show?utm_source=chatgpt.com)
- [AWS: STS GetCallerIdentity](https://docs.aws.amazon.com/STS/latest/APIReference/API_GetCallerIdentity.html?utm_source=chatgpt.com)
- [Open Policy Agent: CLI reference](https://www.openpolicyagent.org/docs/cli?utm_source=chatgpt.com)
- [NIST SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final?utm_source=chatgpt.com)
