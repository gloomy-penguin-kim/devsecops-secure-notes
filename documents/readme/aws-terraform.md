# AWS Terraform 


| Current speculative plan               | Authenticated plan              |
| -------------------------------------- | ------------------------------- |
| Mock credentials                       | Temporary STS credentials       |
| Skipped provider credential validation | Real credential validation      |
| Skipped AWS account identification     | Real account identification     |
| Offline policy assessment              | Authenticated provider planning |
| No access to AWS resources             | Restricted read access          |


**Important limitation**: the Terraform configuration describes the S3 laboratory infrastructure, not Lightsail. Without Terraform state tracking existing resources, real credentials alone would not give us meaningful production drift detection.

**Demonstration of Key Concepts**:

- Federated authentication.
- Temporary credentials.
- Least-privilege authorization.
- Separation of duties.
- Authenticated infrastructure planning.
- No automated infrastructure provisioning.

Currently, `security.yml` does not have access to real AWS credentials to run `terraform plan` on the deployed container in ECR.  

```yaml
      # 8. Generate a speculative Terraform plan.
      # No real AWS credentials are provided.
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
```            

Updates to the `yaml` will be moved to `.github/workflows/terraform-plan.yml` with this noted changes:  


| Configuration                         | Purpose                                           |
| ------------------------------------- | ------------------------------------------------- |
| `workflow_dispatch`                   | Manual execution only                             |
| `if: github.ref == 'refs/heads/main'` | Restrict execution to main                        |
| `id-token: write`                     | Enable OIDC authentication                        |
| `role-duration-seconds: 900`          | Limit the AWS session to 15 minutes               |
| `role-session-name`                   | Associate AWS activity with a GitHub workflow run |
| `ci_mode=false`                       | Enable normal AWS provider validation             |
| `timeout-minutes: 15`                 | Bound workflow execution time                     |
| `rm -f`                               | Remove temporary plan files after execution       |


### Create the New role in AWS IAM 

**Identity and Access management (IAM) -> Roles -> `github-actions-terraform-plan`

Trust Policy with ZERO permissions: 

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
                    "token.actions.githubusercontent.com:sub": "repo:gloomy-penguin-kim/devsecops-secure-notes:ref:refs/heads/main"
                }
            }
        }
    ]
}
```

**First Failed Run**: 

| Evidence                    | Result                                 |
| --------------------------- | -------------------------------------- |
| Initial OIDC authentication | Denied                                 |
| AWS error code              | `AccessDenied`                         |
| CloudTrail event            | `AssumeRoleWithWebIdentity`            |
| CloudTrail event ID         | `077d9a4c-b721-4423-998d-573875b19628` |
| Root cause                  | OIDC subject mismatch                  |
| Corrective action           | Exact immutable subject matching       |
| Permissions escalation      | None                                   |
| Remediation verification    | Pending rerun                          |

![GitHub Workflow - Terraform.yml First Failed Run](../images/workflow-terraform-yml-fail.png)

The Terraform role expects:

```
repo:gloomy-penguin-kim/devsecops-secure-notes:ref:refs/heads/main
```

GitHub actually supplies:

```
repo:gloomy-penguin-kim@183440731/devsecops-secure-notes@1472582761:ref:refs/heads/main
```

| Identity attribute      | Value                  |
| ----------------------- | ---------------------- |
| Repository owner        | gloomy-penguin-kim     |
| Immutable owner ID      | `183440731`            |
| Repository              | devsecops-secure-notes |
| Immutable repository ID | `1472582761`           |
| Authorized branch       | `main`                 |

The subject must match the trust policy.


### Update Trust Policy Settings

The new Trust Policy now includes the correct subject listed as `token.actions.githubusercontent.com:sub` in the JSON below: 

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

**Evidence of the desired decurity behavior**:

| Scenario                     | Report                   | Job result |
| ---------------------------- | ------------------------ | ---------- |
| No policy violations         | PASS, zero violations    | Success    |
| Missing required Project tag | FAIL, denial messages    | Failure    |
| Invalid Rego policy          | Evaluation error in logs | Failure    |
| Undefined policy result      | Evaluation failure       | Failure    |
| Unexpected JSON structure    | Validation failure       | Failure    |


<img src="../images/workflow-terraform-yml-success.png" alt="GitHub Workflow Terraform Success">