## Lab 6: Container Security

The SecureNotes Docker image was hardened to reduce its attack surface, minimize vulnerabilities, enforce runtime restrictions, and establish container image integrity.

### Security Controls

- Multi-stage Docker build using `python:3.13-slim`
- Removal of pip from the runtime image
- Pinned system package versions
- Non-root execution using numeric UID/GID
- Read-only container filesystem
- All Linux capabilities dropped
- Temporary writable `/tmp` filesystem
- Keyless Cosign signing by immutable SHA-256 digest

A slim base image was selected instead of a distroless image to retain debugging capabilities.

### Security Assessment

| Metric | Before | After |
|---|---:|---:|
| Image size | 277 MB | 264 MB |
| Total vulnerabilities | 231 | 224 |
| High vulnerabilities | 54 | 53 |
| Critical vulnerabilities | 0 | 0 |

Hadolint findings DL3008 and DL3066 were resolved. The hardened container was successfully tested under restricted runtime conditions.

### CI/CD Integration

The `container.yml` GitHub Actions workflow incorporates automated container security checks:

1. Dockerfile linting with Hadolint
2. Docker image build
3. Trivy vulnerability scanning
4. Image publishing to GitHub Container Registry
5. Immutable image digest resolution
6. Keyless Cosign signing using GitHub OIDC
7. Container signature verification

Image signature verification confirms the signing identity, certificate validity, and transparency log evidence.

### Technologies

Docker, Python, Hadolint, Trivy, Cosign, Sigstore, GitHub OIDC, GHCR, GitHub Actions.