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



# python -m pytest -v `
#     --cov=app `
#     --cov=models `
#     --cov=security_events `
#     --cov-branch `
#     --cov-report=term-missing `
#     --cov-report=html

# start htmlcov/index.html



# Operation or failure	Code	Recommendation
# Register successfully	201	Keep
# Create note successfully	201	Keep
# Login successfully	200	Keep
# Update note successfully	200	Keep
# Delete note successfully	204	Keep, no JSON body needed
# Invalid registration or note content	400	Keep
# Incorrect username or password	401	Keep
# Duplicate username	409	Keep
# Bob attempts to update Alice's note	404	Keep
# Too many login attempts	429	Keep
# Unexpected SQLAlchemy error	500	Keep
# Database connection failure	503	Keep