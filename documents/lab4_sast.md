## Lab 4: Static Application Security Testing (SAST)

Semgrep was integrated into the SecureNotes DevSecOps pipeline to automatically detect insecure coding practices, configuration weaknesses, and software supply chain risks.

### Security Controls

- Automated static analysis using Semgrep OSS
- Community security rules
- Custom application-specific security rules
- GitHub Actions pinned to immutable commit SHAs
- Non-root Docker container execution
- Automated CI security enforcement
- Documented vulnerability triage

### Security Assessment

The initial Semgrep scan evaluated 329 rules across 13 files and identified four blocking findings. Subsequent scanning and triage identified six findings in total.

| Finding | Count | Remediation |
|---|---:|---|
| Mutable GitHub Actions references | 5 | Pin actions to full commit SHAs |
| Missing non-root container user | 1 | Configure a dedicated application user |

All six findings were classified as true positives.

### Custom Security Rule

The `no-sensitive-request-logging` rule was implemented in `.semgrep/custom-rules.yml` to detect direct printing of raw HTTP request bodies that may contain passwords, credentials, or private note content.

### CI/CD Integration

The `sast.yml` GitHub Actions workflow automatically performs:

1. Repository checkout using a SHA-pinned action
2. Semgrep community rule scanning
3. Custom security rule scanning
4. Security enforcement using the `--error` flag

Successful and failing CI runs demonstrated that the automated security gate detects violations and rejects noncompliant code.

### Technologies

Semgrep, Python, YAML, Docker, GitHub Actions.