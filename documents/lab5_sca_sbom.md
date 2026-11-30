## Lab 5: Software Composition Analysis (SCA) & SBOM

Software Composition Analysis was integrated into the SecureNotes DevSecOps pipeline to identify vulnerable dependencies, maintain dependency transparency, and automate dependency updates.

### Security Controls

- Dependency vulnerability scanning using Trivy 0.76.2
- CycloneDX Software Bill of Materials (SBOM) generation
- SBOM retention as a GitHub Actions artifact
- Critical vulnerability enforcement using CI exit codes
- Automated dependency updates using Dependabot

### Security Gate Testing

A known vulnerable dependency was intentionally introduced to test vulnerability detection.

| Property | Result |
|---|---|
| Package | PyYAML |
| Vulnerable version | 5.3.1 |
| Vulnerability | CVE-2020-14343 |
| Severity | Critical |
| Fixed version reported | 5.4 |
| Detection | Successful |

### CI/CD Integration

The `sca.yml` GitHub Actions workflow automatically performs:

1. Trivy filesystem vulnerability scanning
2. CycloneDX SBOM generation
3. SBOM artifact upload
4. Critical vulnerability enforcement

The workflow is configured to fail when critical vulnerabilities are detected.

### Automated Dependency Management

Dependabot is configured through `.github/dependabot.yml` to check for weekly updates across:

- Python packages (pip)
- GitHub Actions
- Docker images

Automated pull requests allow dependency updates to undergo existing CI security checks before merging.

### Technologies

Trivy, CycloneDX, SBOM, Dependabot, Docker, GitHub Actions.