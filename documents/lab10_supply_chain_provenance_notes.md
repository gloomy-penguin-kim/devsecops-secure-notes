### 1. Least-Privilege Job Permissions
A job should only receive permissions for exactly what it wants to do and nothing more.   
```yaml 
permissions:
  contents: read
```
```yaml 
permissions:
  contents: read
  packages: write
  id-token: write
  attestations: write
```
```yaml 
permissions:
  contents: read
  packages: read
  attestations: read
```

### 2. OpenID Connect (OIDC)
The `id-token: write` permission allows the build job to request an OIDC identity token for keyless signing and attestation.
```yaml 
  id-token: write
```
Later in the workflow, Cosign verifies the expected OIDC issuer:
```yaml 
--certificate-oidc-issuer "https://token.actions.githubusercontent.com"
```

### 3. GitHub Container Registry (GHCR)
A container registry that allows people to manage container images and artifcats. 
```yaml
env:
  IMAGE: ghcr.io/${{ github.repository }}:${{ github.sha }}
```
```yaml 
- name: Log in to GitHub Container Registry
  env:
    GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
  run: |
    printf '%s' "$GH_TOKEN" | docker login ghcr.io \
      -u "${{ github.actor }}" \
      --password-stdin

- name: Push image
  run: docker push "$IMAGE"
```

### 4. Software Supply Chain Security 
Software supply chain security protects every component, tool, and process used to build, deliver, and run software—from source code and third-party dependencies to CI/CD pipelines and runtime environments.
```yaml
- name: Checkout repository
  uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
```
```yaml 
- name: Lint Dockerfile with Hadolint
  run: |
    docker run --rm -i hadolint/hadolint < Dockerfile
```
```yaml 
- name: Scan image with Trivy
  run: |
    docker run --rm \
      -v /var/run/docker.sock:/var/run/docker.sock \
      aquasec/trivy:0.76.2 image \
      --scanners vuln \
      --severity HIGH,CRITICAL \
      --exit-code 1 \
      --ignore-unfixed \
      "$IMAGE"
```    

### 5. Automated Container Smoke Testing
ChatGPT helped refactor and comment my code.  It also suggested that I include a smoke test that  conforms a newly built container starts without immediate runtime or configuration failures. It uses the successful return of a /health endpoint as completion.  
```yaml 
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

### 6. Immutable SHA-256 Container Digests
These are hashes that identify specific container image content.  
```yaml 
- name: Resolve immutable image digest
  id: image
  shell: bash
  run: |
    set -euo pipefail

    IMAGE_REF=$(docker inspect \
      --format='{{index .RepoDigests 0}}' "$IMAGE")

    IMAGE_REPO="${IMAGE_REF%@*}"
    DIGEST="${IMAGE_REF##*@}"

    test -n "$IMAGE_REPO"
    [[ "$DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]] 
```

### 7. Sigstore Cosign Keyless Signing
`Cosign` (part of the Sigstore Project) is the open-source industry standard for signing, storing, and verifying OCI container images (like Docker images).
```yaml
- name: Install Cosign
  uses: sigstore/cosign-installer@6f9f17788090df1f26f669e9d70d6ae9567deba6

- name: Sign image by digest
  run: cosign sign --yes "$IMAGE_REF"
```

### 8. SLSA Build Provenance
`Supply-chain Levels for Software Artifacts (SLSA)` provernance is metadata about the software artifact is built.  It establishes origin but doesn't guarantee contents are safe.  
```yaml 
- name: Attest build provenance
  uses: actions/attest-build-provenance@4d101475d8b20a2381f78447822ac1eab6504dd8
  with:
    subject-name: ${{ steps.image.outputs.image-repo }}
    subject-digest: ${{ steps.image.outputs.digest }}
    push-to-registry: true
```

### . GitHub Artifact Attestations
This generates crypto signed statements.  This allows a person to verify an artifact's origini and build provernance. 
```yaml 
- name: Verify build provenance
  run: |
    gh attestation verify "oci://${IMAGE_REF}" \
      --repo "${{ github.repository }}" \
      --signer-workflow "${{ github.repository }}/.github/workflows/container.yml"
```

### 10. Independent Artifact Verification 
By isolating verification from afrtifact creation, you are able to define different permissions and this separation validates the artifact's signature, integrity, and provenance before allowing deployment.  
```yaml 
verify:
  needs: build-sign-attest
  runs-on: ubuntu-latest

  permissions:
    contents: read
    packages: read
    attestations: read

  env:
    IMAGE_REF: ${{ needs.build-sign-attest.outputs.image-repo }}@${{ needs.build-sign-attest.outputs.digest }}
    GH_TOKEN: ${{ github.token }}
```
- Provernance:
```yaml 
- name: Verify build provenance
  run: |
    gh attestation verify "oci://${IMAGE_REF}" \
      --repo "${{ github.repository }}" \
      --signer-workflow "${{ github.repository }}/.github/workflows/container.yml"
```
- Signature: 
```yaml 
- name: Verify Cosign signature
  run: |
    cosign verify "$IMAGE_REF" \
      --certificate-identity "https://github.com/${{ github.repository }}/.github/workflows/container.yml@${{ github.ref }}" \
      --certificate-oidc-issuer "https://token.actions.githubusercontent.com"
```

### 11. Fail-Closed Deployment Gates 
```yaml 
- name: Deploy verified image (placeholder)
  run: |
    echo "All artifact verification checks passed."
    echo "Would deploy ${{ needs.build-sign-attest.outputs.image-repo }}@${{ needs.build-sign-attest.outputs.digest }}"
```
