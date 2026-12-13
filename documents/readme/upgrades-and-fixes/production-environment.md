# Creating a Production Environment

Create in GitHub: 

![Creating a Production Environment](../../images/environment-production.png)

Get the current trust policy for the AWS role responsible for the deploy.  This one refers to `github-actions-deploy`.  

```shell
aws iam get-role --role-name github-actions-deploy --query Role.AssumeRolePolicyDocument --profile securenotes-admin |
  Set-Content -Encoding ascii infrastructure\aws\deploy-trust.json
```

Update the `sub` portion to be as follows: 

```json

"StringLike": {
    "token.actions.githubusercontent.com:sub": [
        "repo:gloomy-penguin-kim@183440731/devsecops-secure-notes@1472582761:ref:refs/heads/main",
        "repo:gloomy-penguin-kim@183440731/devsecops-secure-notes@1472582761:environment:production"
    ]
}
```

Apply it: 

```shell
aws iam update-assume-role-policy `
  --role-name github-actions-deploy `
  --policy-document file://infrastructure/aws/deploy-trust.json `
  --profile securenotes-admin
```

Confirm it: 

`aws iam get-role --role-name github-actions-deploy --query "Role.AssumeRolePolicyDocument.Statement[0].Condition" --profile securenotes-admin`


