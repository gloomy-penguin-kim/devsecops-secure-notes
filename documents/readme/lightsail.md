### Lightsail Deployment

```powershell
aws lightsail get-container-services `
    --service-name securenotes-api `
    --region us-east-1 `
    --query "containerServices[0].arn" `
    --output text
```

Use the output to go to AWS -> IAM -> Roles -> github-actions-deploy -> Add Permissions

![Lightsail add policy for github-actions-deploy](images/lightsail/aws-aim-roles-github-actions-deploy-add-policy.png)

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadLightsailDeployment",
      "Effect": "Allow",
      "Action": [
        "lightsail:GetContainerServices",
        "lightsail:GetContainerServiceDeployments"
      ],
      "Resource": "*"
    },
    {
      "Sid": "DeploySecureNotes",
      "Effect": "Allow",
      "Action": "lightsail:CreateContainerServiceDeployment",
      "Resource": "LIGHTSAIL_SERVICE_ARN"
    }
  ]
}
```

In `container.yml`, update the `ecr-publish` step to output a few variables:

![Container.yml output variables](images/lightsail/ecr-publish-outputs.png)

And the actual output from the step named `Publish image to ECR` is given echo statements to reflect these new output variables to be used later.  

![Container.yml output variables](images/lightsail/ecr-publish-echo.png)

Modify the top of `container.yml` to prevent two instances of this workflow from deploying simultaneously so that a newer release does not interrupt active deployment.  

![Container.yml concurrency is false](images/lightsail/cotnainer-yml-concurrency.png)

Add a new job to use Lightsail: 

```yaml
  deploy-lightsail:
    needs: publish-ecr
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    timeout-minutes: 25

    permissions:
      contents: read
      id-token: write

    env:
      AWS_REGION: us-east-1
      SERVICE_NAME: securenotes-api
      CONTAINER_NAME: securenotes
      ECR_IMAGE: ${{ needs.publish-ecr.outputs.image-tag }}
      BASE_URL: https://securenotes-api.xb8nptj5vmv90.us-east-1.cs.amazonlightsail.com
```

The steps in this job accomplish: 

![Container.yml job deploy-lightsail](images/lightsail/container-yml-deploy-lightsail.png)

Security considerations so far: 
- No permanent AWS access keys.
- No production secrets hardcoded in GitHub.
- Temporary configuration files have restricted permissions and are deleted when the script exits.
- Deployment errors that might expose configuration values are not printed.
- Deployment cannot proceed unless the upstream image verification and ECR publication jobs succeed.


---- 

First deployment errors: 

![Lightsail container-check fail](images/lightsail/lightsail-container-check-fail.png)


```Dockerfile 
# Install certificates and patched Debian security packages
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates=20250419+deb13u1 \
        libzstd1=1.5.7+dfsg-1+deb13u1 \
        openssl=3.5.10-1~deb13u1 \
        libssl3t64=3.5.10-1~deb13u1 \
        openssl-provider-legacy=3.5.10-1~deb13u1 \
        libc-bin=2.41-12+deb13u6 \
        libc6=2.41-12+deb13u6 \
    && rm -rf /var/lib/apt/lists/*
```

Local build: `docker build --pull --no-cache -t securenotes:patched .`

Verify the installed versions:  `docker run --rm --entrypoint dpkg-query securenotes:patched -W libc6 libc-bin`

Push the changes back to GitHub and check the existing Pull Request `container-check` for success.

![GutHub Pull Request success](images/lightsail/github-pullrequest-success.png)

Verify changes and the new image in Lightsail: 

```text
(.venv) PS C:\Users\kim\Documents\DevSecOps\secure-notes> python -m pytest integration/ -v
====================================================================================================== test session starts =======================================================================================================
platform win32 -- Python 3.13.2, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\kim\Documents\DevSecOps\secure-notes\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\kim\Documents\DevSecOps\secure-notes
configfile: pytest.ini
plugins: anyio-4.16.0, platformdirs-4.14.9, cov-7.1.0
collected 5 items                                                                                                                                                                                                                 

integration/test_life_api.py::test_health PASSED                                                                                                                                                                            [ 20%]
integration/test_life_api.py::test_security_headers PASSED                                                                                                                                                                  [ 40%]
integration/test_life_api.py::test_missing_token PASSED                                                                                                                                                                     [ 60%]
integration/test_life_api.py::test_invalid_token PASSED                                                                                                                                                                     [ 80%]
integration/test_life_api.py::test_note_lifecycle_and_ownership PASSED                                                                                                                                                      [100%]

======================================================================================================= 5 passed in 13.62s =======================================================================================================
(.venv) PS C:\Users\kim\Documents\DevSecOps\secure-notes> 
```