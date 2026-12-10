### Error - Python App Event Logging and Trivy Report Upload
First, we have the smoke test section (a test deployment with an in memory database that demonstrates the container can serve HTTP requests under hardened conditions) of my build missing its new security_events.py file and we also have found that Trivy will fail if there is not a report for it to upload as action/upload-artifact.  

![Python App Event Logging and Trivy Report Upload Errors](images/01_python_event_logging_and_trivy.png)

The Event Logging issue was fixed by modifying the Dockerfile so that security_events.py was included.

![Dockerfile Resolution](images/01_docker_resolution.png)

Next, Trivy's setting for `if-no-files-found` was modified from `error` to be `warning`.

![Trivy Settings](images/01_trivy_resolution.png)

And here we have it all green and good: 

![Green and Good](images/01_working_again.png)


### Modification - Trivy Summary

I found out that you can useu GitHub's built-in `$GITHUB_STEP_SUMMARY` Markdown output plus Trivy's JSON vulnerability fields to create a lovely output summary. 

![Trivy Summary Code](images/02_trivy_github_summary.png)

The report:

![Trivy Output Summary](images/02_trivy_output_summary.png)


### Error - `container.yml` deployment Failed for `publish-ecr`

**Observed security control effectiveness**: During a manually initiated deployment experiment, the pipeline detected a mismatch between a newly built, verified container image and an existing image published under the same source commit identifier. The pipeline terminated before production deployment, preventing publication under a conflicting image tag.

**Corrective action**: Introduce unique build identifiers incorporating the Git commit SHA, workflow run ID, and execution attempt.

**Residual risk**: Unique tags distinguish build artifacts but do not guarantee reproducible builds or enforce registry-level tag immutability.

![Publish to ECR](images/issues/publish-imate-to-ecr-needs-to-match.png)

Modifications to the `build-scan-publish` job itself, modify an environment variable to be slightly more exact: 

Previous settings: 

```yaml 
    env:
        IMAGE: ghcr.io/${{ github.repository }}:${{ github.sha }}
```

New: 

```yaml
    env:
      IMAGE: ghcr.io/${{ github.repository }}:${{ github.sha }}-${{ github.run_id }}-${{ github.run_attempt }}
```

Update the `outputs` area to include `build-tag` for the next jobs:  

```yaml
    outputs:
      image-repo: ${{ steps.image.outputs.image-repo }}
      digest: ${{ steps.image.outputs.digest }}
      build-tag: ${{ steps.image.outputs.build-tag }}
```


In the step titled `Resolve immutable image digest`, include a statement to output the `build-tag` to Github:

```bash
echo "build-tag=${IMAGE##*:}" >> "$GITHUB_OUTPUT"
```

Under the settings for the job `publish-ecr`, include the environment variable for `BUILD_TAG` from the job that was just modified to include it in its output: 

```yaml
    env:
      AWS_REGION: us-east-1
      ECR_REPOSITORY: securenotes
      GHCR_IMAGE: ${{ needs.build-scan-publish.outputs.image-repo }}@${{ needs.build-scan-publish.outputs.digest }}
      BUILD_TAG: ${{ needs.build-scan-publish.outputs.build-tag }}
```

Under the step to `Publish Image to ECR`, update the format for `ECR_IMAGE`

```bash   
ECR_IMAGE="${ECR_REGISTRY}/${ECR_REPOSITORY}:${BUILD_TAG}"
```

Update any occurance of the user of `imageTag` to now use the `BUILD_TAG`.  

```bash
--image-ids "imageTag=${BUILD_TAG}" \
```

And success when the `container.yml` workflow is updated for the next run: 

![GitHub Success on Rerun](images/issues/publish-image-to-ecr-success.png)


### Warning - GHCR warning stating that they are stored unencrypted 

**Issue**: for every job that uses the GitHub Container Registry there is a warning issued that teh credentials are stored unencrypted in `/home/runner/.docker/config.json`.  The [Docker Documentation](https://docs.docker.com/reference/cli/docker/login/?utm_source=chatgpt.com) was consulted and it recommends configuration of a separate container store.  Currently, the solution seems overzealous for a short-lived job runner. 

![GitHub - login to GHCR warning](images/issues/github-ghcr-credentials-issue.png)

**Mitigation**: Short-lived credentials, restricted job permissions, ephemeral runners, and explicit credential cleanup.

**Residual risk**: Credentials remain accessible to sufficiently privileged processes during workflow execution.

### Modification - `container.yml` to logout of GHCR 

**Issue**: the GitHub Container Registry is used throughout the workflow by several jobs but is not logged out of after each use.  

Each logout belongs at the end of its own job because each job runs in a separate runner environment.

Jobs in `container.yml`:
|Job|Insert after
|--|--
|`build-scan-publish`|	Resolve immutable image digest
|`sign-attest`|	Attest build provenance
|`verify`|	Verify Cosign signature
|`publish-ecr`|	Publish image to ECR


The following needs to be placed at the end of each job that uses GHCR.  The `always()` condition ensures that cleanup is attempted even when an earlier step fails.

```yaml
      - name: Remove GHCR credentials
        if: always()
        run: docker logout ghcr.io
```

Security Considerations:

|Control|Purpose|
|--|--|
|`--password-stdin`|Prevent credentials from appearing in command arguments
|`docker logout ghcr.io`|Remove locally stored GHCR credentials
|`if: always()`|Attempt cleanup following successful or failed execution
|Ephemeral GitHub runners|Limit credential persistence
|Temporary GitHub tokens|Limit credential lifetime
|AWS OIDC|Avoid permanent AWS access keys

### Modification - AWS Resource Inventory 


