## Lab 8: Kubernetes & Cloud Native Security

SecureNotes was deployed to a local Kubernetes cluster using kind and hardened through Pod Security Standards, admission control, CIS benchmark assessments, and control plane security improvements.

### Security Controls

- Restricted Pod Security Standard enforcement
- Non-root execution using UID/GID 1001
- Disabled privilege escalation
- All Linux capabilities dropped
- RuntimeDefault seccomp profile
- CPU and memory resource limits
- Kubernetes Secrets for application configuration
- Kyverno admission control
- Kubernetes API audit logging
- Authenticated API server-to-kubelet TLS communication

### Admission Policy

A custom Kyverno CEL-based `ValidatingPolicy` named `require-resource-limits` enforces CPU and memory limits within the `lab8` namespace.

| Policy Test | Result |
|---|---|
| CPU and memory limits defined | Accepted |
| Resource limits removed | Rejected |

The legacy `ClusterPolicy` configuration was migrated to the newer `ValidatingPolicy` API for compatibility with Kyverno.

### CIS Kubernetes Benchmark Assessment

Kube-bench identified configuration weaknesses within the Kubernetes cluster.

| Security Finding | Remediation |
|---|---|
| Control plane profiling | Disabled for API server, controller manager and scheduler |
| Kubelet file permissions | Restricted to 600 |
| API server audit logging | Configured metadata-level auditing and log retention |
| Extended service account token expiration | Disabled |
| Kubelet certificate authority | Configured authenticated TLS using a CA-signed serving certificate |

### Security Assessment Results

| Metric | Before | After |
|---|---:|---:|
| Failed CIS checks | 12 | 1 |
| Findings remediated | 0 | 11 |

The remaining finding concerns etcd data directory ownership. It was intentionally left unresolved to avoid compromising the stability of the local lab cluster.

### Configuration Files

| File | Purpose |
|---|---|
| `k8s/deployment.yaml` | Hardened SecureNotes deployment |
| `k8s/policy.yaml` | Kyverno admission policy |
| `k8s/kube-bench-before.txt` | Baseline CIS assessment |
| `k8s/kube-bench-after.txt` | Post-remediation CIS assessment |

### Technologies

Kubernetes, kind, kubectl, Docker, Kyverno, CEL, kube-bench, CIS Benchmarks, TLS, OpenSSL, YAML.