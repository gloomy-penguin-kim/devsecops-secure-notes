## Lab 10: Supply Chain Provenance & Build Integrity

The SecureNotes container security pipeline was extended to establish artifact authenticity, build provenance, and deployment integrity using cryptographic signatures and GitHub artifact attestations.

### Security Controls

- GitHub Actions pinned to immutable commit SHAs
- Container startup and health smoke testing
- SLSA build provenance attestation
- Keyless Cosign image signing using GitHub OIDC
- Immutable SHA-256 image digest verification
- Workflow-specific signing identity verification
- Job-level least-privilege permissions
- Deployment gating based on artifact verification

### CI/CD Integration

The existing `container.yml` workflow was extended with three dependent jobs.

| Job | Responsibility |
|---|---|
| `build-sign-attest` | Build, test, scan, publish, sign and attest the container image |
| `verify` | Independently verify build provenance and Cosign signatures |
| `deploy` | Permit the simulated deployment only after successful verification |

The container image, signature, and provenance attestation are associated with the same immutable SHA-256 digest.

### Security Gate Testing

| Test Scenario | Result |
|---|---|
| Valid signature and provenance | Accepted |
| Incorrect signer workflow | Verification failed |
| Deployment following failed verification | Skipped |
| Unsigned external container image | Signature verification failed |

An intentional signer mismatch demonstrated that the verification gate rejects artifacts that do not satisfy the expected provenance requirements.

### Threat Assessment

A SolarWinds-style supply chain compromise was evaluated against the existing pipeline. Remaining risks include compromised build runners, malicious dependencies, vulnerable base images, and unauthorized workflow modifications.

Provenance establishes artifact origin and build identity but does not guarantee that the artifact is free of malicious content.

### Technologies

Docker, Cosign, Sigstore, SLSA, GitHub Artifact Attestations, GitHub CLI, OIDC, GHCR, Hadolint, Trivy, GitHub Actions.