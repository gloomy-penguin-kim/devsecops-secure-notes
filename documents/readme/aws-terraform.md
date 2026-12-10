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