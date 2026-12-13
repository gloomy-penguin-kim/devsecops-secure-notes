# SBOM Attestation 

## In `container.yml`  

### Update steps in `build-scan-publish`   

Code to update the workflow in `build-scan-publish` after Trivy has its blocking step. 

```yaml
      - name: Generate image SBOM
        run: |
          docker run --rm \
            -v /var/run/docker.sock:/var/run/docker.sock \
            -v "$GITHUB_WORKSPACE:/workspace" \
            aquasec/trivy:0.76.2 image \
            --image-src docker \
            --format cyclonedx \
            --output /workspace/image-sbom.cdx.json \
            "$IMAGE"
          jq -e '.components | length > 0' image-sbom.cdx.json

      - name: Upload image SBOM
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
        with:
          name: image-sbom
          path: image-sbom.cdx.json
          retention-days: 90
          if-no-files-found: error
```          

### Update `sign-attest` 

Code to update in `sign-attest`, after the provernance step:  

`git ls-remote --tags https://github.com/actions/download-artifact`

`git ls-remote --tags https://github.com/actions/attest-sbom`

```yaml
      - name: Download image SBOM
        uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 
        with:
          name: image-sbom

      - name: Attest image SBOM
        uses: actions/attest-sbom@c604332985a26aa8cf1bdc465b92731239ec6b9e
        with:
          subject-name: ${{ needs.build-scan-publish.outputs.image-repo }}
          subject-digest: ${{ needs.build-scan-publish.outputs.digest }}
          sbom-path: image-sbom.cdx.json
          push-to-registry: true
```

### Update `verify`

Code to update in `verify` next to the provernance step: 

```yaml
      - name: Verify image SBOM attestation
        run: |
          gh attestation verify "oci://${IMAGE_REF}" \
            --repo "${GITHUB_REPOSITORY}" \
            --signer-workflow "${GITHUB_REPOSITORY}/.github/workflows/container.yml" \
            --predicate-type https://cyclonedx.org/bom
```            

## Push the code to GitHub to run the Workflow


### Deprecation Error... Slight Distraction

There was a deprecation error found on first run in `sign-attest` but it did not cause the workflow to fail a single job or step.  The GitHub hook `actions/attest-sbom` is deprecated and it now instructs us to use `actions/attest` instead.      

![GitHub workflow container.yml sign-attest Attest Image SBOM](../../images/sbom-attest-sign-attest-deprecated.png)

Updated code for `sign-attest`: 

`git ls-remote --tags https://github.com/actions/attest`

```yaml
      - name: Attest image SBOM
        uses: actions/attest@1e69f48acb82d1966a394da916b4c1698aa569d6    
        with:
          subject-name: ${{ needs.build-scan-publish.outputs.image-repo }}
          subject-digest: ${{ needs.build-scan-publish.outputs.digest }}
          sbom-path: image-sbom.cdx.json
          push-to-registry: true
```          

### Modify the Workflow Summary page to be more readable

Also, the workflow summary for `sign-attest` is unreadable with the other attestation: 

![GitHub workflow attestations](../../images/sbom-attest-readability.png)

Give both attest steps an id so the output is read better: 

```yaml
      - name: Attest build provenance
        id: provenance
        uses: actions/attest-build-provenance@...

      - name: Attest image SBOM
        id: sbom
        uses: actions/attest@...
``` 

At the end of `sign-attest`, summarize the two attestations: 

```yaml
      - name: Publish attestation summary
        env:
          IMAGE_REF: ${{ needs.build-scan-publish.outputs.image-repo }}@${{ needs.build-scan-publish.outputs.digest }}
          PROV_URL: ${{ steps.provenance.outputs.attestation-url }}
          SBOM_URL: ${{ steps.sbom.outputs.attestation-url }}
        run: |
          {
            echo "### Release attestations"
            echo ""
            echo "Subject: \`${IMAGE_REF}\`"
            echo ""
            echo "| Attestation | Predicate | Record |"
            echo "|---|---|---|"
            echo "| Cosign signature | keyless (Fulcio/Rekor) | logged to Rekor |"
            echo "| Build provenance | SLSA provenance v1 | [view](${PROV_URL}) |"
            echo "| Image SBOM | CycloneDX | [view](${SBOM_URL}) |"
          } >> "$GITHUB_STEP_SUMMARY"
```           

### A successful Run 

Here is a screenshot for the step `build-scan-publish`:

![GitHub Workflow build-scan-publish details](../../images/sbom-attest-workflow-build-scan-publish.png)


Here is a screenshot for the step `sign-attest`: 

![GitHub Workflow sign-attest details](../../images/sbom-attest-workflow-sign-attest.png)

Here is a screenshot for the step `verify`: 

![GitHub Workflow verify details](../../images/sbom-attest-workflow-verify.png)

Here is a screenshot for the updated Workflow Summary page:

![GitHub Workflow Summary Page Section](../../images/sbom-attest-workflow-summary.png)

Here is a screenshot for the SBOM attestation details page: 

![GitHub Workflow Attestation Details Page](../../images/sbom-attest-workflow-attestation.png)

**You can find the attestation for this workflow [here](../../sbom-attestation.json).**

**You can find the SBOM for this workflow [here](../../sbom.json).**

Running this command gives you a total of 110 components listed:

```powershell
$b = Get-Content attachment.txt -Raw | ConvertFrom-Json
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b.dsseEnvelope.payload)) |
  Set-Content -Encoding utf8 sbom-decoded.json
(Get-Content sbom-decoded.json | ConvertFrom-Json).predicate.components.Count
```

### Update `deploy-lightsail`

Currently, the workflow trusts that `verify` passed successfully earlier in the run (maybe even hours beforehand) before it was approved to deploy.  These changes will make the deploy job check the signature and both attestations right after the production environment approval and immediately before it touches AWS. 

```yaml
  deploy-lightsail:
    needs: [build-scan-publish, publish-ecr]
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    timeout-minutes: 25
    environment: production

    outputs:
      deployed-version: ${{ steps.deploy.outputs.version }}
      previous-version: ${{ steps.deploy.outputs.previous-version }}

    permissions:
      contents: read
      id-token: write
      packages: read
      attestations: read

    env:
      AWS_REGION: us-east-1
      SERVICE_NAME: securenotes-api
      CONTAINER_NAME: securenotes
      ECR_IMAGE: ${{ needs.publish-ecr.outputs.image-tag }}
      BASE_URL: https://securenotes-api.xb8nptj5vmv90.us-east-1.cs.amazonlightsail.com
      ECR_REPOSITORY: securenotes
      ECR_IMAGE_REF: ${{ needs.publish-ecr.outputs.image-ref }}
      GHCR_IMAGE_REF: ${{ needs.build-scan-publish.outputs.image-repo }}@${{ needs.build-scan-publish.outputs.digest }}
      GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

Edits include: 
- `build-scan-publish` added to `needs`:. A job can only read outputs from jobs it lists directly. Without it, `GHCR_IMAGE_REF` comes out empty.
- `packages: read` and `attestations: read`. These are the same read-only permissions your verify job has, nothing more.
- `GHCR_IMAGE_REF`, a new name. It avoids clashing with the existing `ECR_IMAGE_REF`.

This step takes place before `Configure AWS credentials using OIDC`: 

```yaml
      - name: Re-verify attestations after approval
        run: |
          printf '%s' "${GH_TOKEN}" | docker login ghcr.io -u "${GITHUB_ACTOR}" --password-stdin
          trap 'docker logout ghcr.io' EXIT

          for predicate in https://slsa.dev/provenance/v1 https://cyclonedx.org/bom; do
            gh attestation verify "oci://${GHCR_IMAGE_REF}" \
              --repo "${GITHUB_REPOSITORY}" \
              --signer-workflow "${GITHUB_REPOSITORY}/.github/workflows/container.yml" \
              --predicate-type "${predicate}"
          done      
```