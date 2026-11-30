#### Kubernetes Lab 
The initial kube-bench scan identified 12 automated failures. These items were corrected: 
- Disabled profiling on the API server, controller manager, and scheduler.
- Least privilege: Restricted kubelet service and configuration file permissions to 600.
- Auditing and accountability: Enabled metadata-level API audit logging with log rotation, retention, and backup limits.

The subsequent kube-bench scan reported only three remaining failures, representing a 75% reduction in automated failures. The remaining findings concern etcd ownership, kubelet certificate authority configuration, and service account token expiration.

- Deployment: 
```bash
kubectl get nodes
kubectl get deployments -n lab8
kubectl get pods -n lab8
kubectl logs -n lab8 deployment/secure-notes --tail=5
```
- Pod Security Standard enforced 
```bash 
kubectl get namespace lab8 --show-labels
kubectl get events -n lab8
kubectl get pods -n lab8
kubectl exec -n lab8 deployment/secure-notes -- id
```
- Adding the pod-level and container-level securityContext configurations - k8s/Deployment.yaml 
```bash
securityContext:
  runAsNonRoot: true
  runAsUser: 1001
  runAsGroup: 1001
  seccompProfile:
    type: RuntimeDefault
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
```
- Admission Policy 
    - Installation of Kyverno.
    - Migration from the deprecated ClusterPolicy to ValidatingPolicy.
    - Using CEL to require CPU and memory limits.
    - Testing both compliant and noncompliant configurations.

- Memory segment added/removed for testing of policy. 
 ```bash
        resources:
        limits:
            cpu: "500m"
            memory: "256Mi"
```
- Kube-Bench findings addressed
    - Disabled control plane profiling, 1.2.15, 1.3.2, 1.4.1
    - Restricted kubelet file permissions, 4.1.1, 4.1.9
    - Enabled audit logging and rotation, 1.2.16–1.2.19
    - Disabled extended token expiration, 1.2.30
    - Configured kubelet TLS verification, 1.2.5
Before Totals: 
```text
== Summary total ==
63 checks PASS
12 checks FAIL
56 checks WARN
0 checks INFO
```
After Totals: 
```text
== Summary total ==
75 checks PASS
1 checks FAIL
55 checks WARN
0 checks INFO
```