## Lab 11: Runtime Security & Incident Response

Falco was deployed to a local Kubernetes cluster to monitor container behavior, detect suspicious runtime activity, and demonstrate incident investigation and response procedures.

### Security Controls

- Runtime system call monitoring using modern eBPF
- Interactive container shell detection
- Sensitive file access detection
- Custom package manager execution detection
- Container and Kubernetes workload identification
- Timestamped security event logging
- Blameless incident postmortem analysis

### Runtime Detection Results

A controlled security simulation was performed against an isolated, deliberately unhardened Alpine container.

| Simulated Activity | Severity | Detection |
|---|---|---|
| Interactive shell execution | Notice | Successful |
| Sensitive file access (`/etc/shadow`) | Warning | Successful |
| Package manager execution | Warning | Successful |
| User identity check (`whoami`) | N/A | No alert |

All three intended security alerts were successfully generated and captured. No actual container breakout occurred.

### Custom Detection Rule

The `Lab11 Package Manager Run in Container` rule detects package manager execution within running containers, including `apk`, `apt`, `yum`, `dnf`, `pip`, and `npm`.

This rule helps identify unauthorized runtime modifications that violate immutable container deployment practices.

### Incident Response

A blameless postmortem documented:

- Incident timeline and alert evidence
- Detection coverage and limitations
- Contributing system configuration weaknesses
- Recommended preventative controls
- Remediation actions with assigned owners and deadlines

Proposed improvements include Restricted Pod Security Standard enforcement, automated alert routing, and incident response runbooks.

### Configuration Files

| File | Purpose |
|---|---|
| `falco/falco-values.yaml` | Falco configuration and custom detection rules |
| `falco/falco-alerts.txt` | Captured runtime security event evidence |

### Technologies

Falco 0.45.2, eBPF, Kubernetes, kind, Helm, Docker Desktop, WSL2, YAML.