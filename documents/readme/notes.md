Why compare image IDs rather than registry digests?

|Identifier|Represents
|--|--|
|`docker image inspect --format '{{.Id}}'`|Image configuration and layer content identity
|GHCR image digest|Registry image manifest
|ECR imageDigest|Registry image manifest

Manifest digests can differ when an image is transferred between registries, even if the underlying application image is equivalent. Docker explicitly distinguishes image IDs from registry manifest digests.


Immutable image tags prevent existing SHA-tagged images from being silently overwritten.  

```powershell
aws ecr put-image-tag-mutability `
  --repository-name securenotes `
  --image-tag-mutability IMMUTABLE `
  --region us-east-1
```

|SSDF practice|Your implementation|
|--|--|
|**PO.1, PO.4**: Security requirements and criteria|STRIDE threat model, required GitHub status checks, vulnerability severity policies
|**PO.3**: Secure development toolchains|GitHub Actions, scoped permissions, pinned actions, OIDC
|**PS.1**: Protect software|Protected main branch, PR checks, source control
|**PS.2**: Verify release integrity|Cosign signing, signature verification, immutable SHA-256 digests
|**PS.3**: Preserve release artifacts|CycloneDX SBOM, provenance attestations, retained security reports
|**PW.1**: Secure software design|STRIDE, JWT authentication, note ownership enforcement, rate limiting
|**PW.4**: Third-party components|Trivy SCA, Dependabot
|**PW.7**: Review and analyze code|Semgrep SAST
|**PW.8**: Test executable code|Pytest, smoke tests, authorization regression tests
|**RV.1, RV.2**: Identify and respond to vulnerabilities|Vulnerability findings, triage, remediation, documented acceptance of unfixed vulnerabilities