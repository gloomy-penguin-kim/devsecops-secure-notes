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

