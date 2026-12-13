# SBOM Attestation 

## Update `container.yml`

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

Code to update in `verify` next to the provernance step: 

```yaml
      - name: Verify image SBOM attestation
        run: |
          gh attestation verify "oci://${IMAGE_REF}" \
            --repo "${GITHUB_REPOSITORY}" \
            --signer-workflow "${GITHUB_REPOSITORY}/.github/workflows/container.yml" \
            --predicate-type https://cyclonedx.org/bom
```            

Deprecation error found on first run: 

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

Here is a screenshot for the step `build-scan-publish`:

![GitHub Workflow build-scan-publish details](../../images/sbom-attest-workflow-build-scan-publish.png)

This step had an issue, `sign-attest`. The GitHub hook `actions/attest-sbom` is deprecated and it now instructs us to use `actions/attest` instead.  

![GitHub Workflow sign-attest details](../../images/sbom-attest-sign-attest-deprecated.png)

It requried a small edit and a new GitHub full commit SHA.  There is also the addition of an `id` attribute and `show-summary: false` has also been set.  These two things have also been done for the provenance step in this job for a better layout on the Workflow Summary page.  

```yaml
      - name: Attest image SBOM
        id: sbom
        uses: actions/attest@59d89421af93a897026c735860bf21b6eb4f7b26
        with:
          subject-name: ${{ needs.build-scan-publish.outputs.image-repo }}
          subject-digest: ${{ needs.build-scan-publish.outputs.digest }}
          sbom-path: image-sbom.cdx.json
          push-to-registry: true    
          show-summary: false
```

And here it is in its working state after the edit: 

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