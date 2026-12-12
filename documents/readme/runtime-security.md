 

# **Container Orchestration and Runtime Security**

## **1. Objective**

The SecureNotes project extends container security beyond image construction and vulnerability assessment by evaluating security controls associated with container orchestration and runtime execution.

The implementation demonstrates several complementary security mechanisms:

- Kubernetes Pod Security Standards.
- Container execution restrictions.
- Kyverno admission control.
- CIS Kubernetes Benchmark assessment.
- Kubernetes control plane hardening.
- Falco runtime threat detection.
- Custom runtime detection policies.
- Security incident investigation and response.

These controls address threats that may remain relevant even after an application has successfully completed static analysis, dependency assessment, container scanning, and cryptographic artifact verification.

### **1.1 Implementation scope**

The Kubernetes and Falco assessments were performed within a local laboratory environment using kind, Docker Desktop, and WSL2.

The production SecureNotes application currently operates within AWS Lightsail rather than Kubernetes.

Consequently, these controls represent experimentally demonstrated security capabilities and potential future architectural improvements, not continuous monitoring or admission enforcement within the current production environment.

## **2. Runtime security architecture**

<img src="../images/runtime-security-architecture.png" alt="Runtime Security Architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  

Each security layer addresses a different category of risk.

| Security layer           | Primary responsibility                              |
| ------------------------ | --------------------------------------------------- |
| Image assessment         | Identify vulnerabilities before execution           |
| Deployment configuration | Restrict workload privileges                        |
| Admission control        | Reject noncompliant workload configurations         |
| Cluster assessment       | Identify orchestration infrastructure weaknesses    |
| Runtime detection        | Identify suspicious behavior during execution       |
| Incident response        | Investigate and respond to detected security events |

### **2.1 Configuration and evidence inventory**

| Repository file             | Purpose                                     |
| --------------------------- | ------------------------------------------- |
| `k8s/deployment.yaml`       | Hardened Kubernetes deployment              |
| `k8s/policy.yaml`           | Custom Kyverno admission policy             |
| `k8s/kube-bench-before.txt` | Baseline cluster assessment                 |
| `k8s/kube-bench-after.txt`  | Post-remediation cluster assessment         |
| `falco/falco-values.yaml`   | Falco configuration and custom runtime rule |
| `falco/falco-alerts.txt`    | Captured runtime security events            |

## **3. Kubernetes Deployment Security**

### **3.1 Deployment configuration**

SecureNotes was deployed to a local Kubernetes cluster within the `lab8` namespace.

The deployment configuration establishes explicit application execution restrictions rather than relying exclusively on container runtime defaults.

**Source:** `k8s/deployment.yaml`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: secure-notes
  namespace: lab8
spec:
  replicas: 1
  selector:
    matchLabels:
      app: secure-notes
  template:
    metadata:
      labels:
        app: secure-notes
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 1001
        runAsGroup: 1001
        seccompProfile:
          type: RuntimeDefault

      containers:
        - name: secure-notes
          image: secure-notes:after

          resources:
            limits:
              cpu: "500m"
              memory: "256Mi"

          imagePullPolicy: Never

          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]

          ports:
            - containerPort: 5000

          envFrom:
            - secretRef:
                name: secure-notes-secrets
```

### **3.2 Pod-level security context**

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 1001
  runAsGroup: 1001
  seccompProfile:
    type: RuntimeDefault
```

| Configuration        | Security significance                                   |
| -------------------- | ------------------------------------------------------- |
| `runAsNonRoot: true` | Prevents execution as the root user                     |
| `runAsUser: 1001`    | Establishes a specific non-root user identity           |
| `runAsGroup: 1001`   | Establishes a specific non-root group identity          |
| `RuntimeDefault`     | Applies the container runtime's default seccomp profile |

The seccomp profile restricts available system calls according to the container runtime's configured profile.

Non-root execution reduces the privileges available to an attacker who compromises the application process.

### **3.3 Container-level security context**

```yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
```

| Configuration                     | Security significance                                                                               |
| --------------------------------- | --------------------------------------------------------------------------------------------------- |
| `allowPrivilegeEscalation: false` | Prevents processes from acquiring additional privileges through mechanisms such as setuid execution |
| `drop: ["ALL"]`                   | Removes all Linux capabilities from the container process                                           |

These controls complement non-root execution by restricting additional operating system privileges.

### **3.4 Resource restrictions**

```yaml
resources:
  limits:
    cpu: "500m"
    memory: "256Mi"
```

Maximum configured container memory

Resource limits reduce the ability of an individual workload to consume unrestricted cluster resources.

Excessive CPU consumption may result in throttling, while exceeding the memory limit may result in container termination.

These limits contribute toward availability protection but do not eliminate denial-of-service risks.

### **3.5 Application configuration through Kubernetes Secrets**

```yaml
envFrom:
  - secretRef:
      name: secure-notes-secrets
```

Application configuration is retrieved from a Kubernetes Secret rather than embedding sensitive values directly within the deployment manifest.

However, Kubernetes Secrets are not inherently equivalent to an encrypted external secret management service.

Additional controls are required to protect secret storage, restrict access through RBAC, and manage credential rotation.

### **3.6 Local image management**

```yaml
image: secure-notes:after
imagePullPolicy: Never
```

The deployment uses an image previously made available within the local kind cluster.

This avoids requiring registry retrieval during the laboratory deployment.

However, the image is referenced by a tag rather than an immutable digest. The configuration does not independently verify container signatures or provenance attestations.

## **4. Kubernetes Pod Security Standards**

### **4.1 Security profiles**

Kubernetes Pod Security Standards establish workload security requirements at different levels of restriction.

| Profile    | Purpose                                                     |
| ---------- | ----------------------------------------------------------- |
| Privileged | Provides minimal workload restrictions                      |
| Baseline   | Prevents commonly known privilege escalation configurations |
| Restricted | Enforces stronger workload hardening requirements           |

The SecureNotes laboratory namespace was configured to enforce the Restricted profile, according to the Lab 8 implementation record.

### **4.2 Restricted profile enforcement**

```shell
kubectl label namespace lab8 `
  pod-security.kubernetes.io/enforce=restricted `
  --overwrite
```

The Restricted profile establishes admission requirements addressing workload privileges, security contexts, capability restrictions, and other security-sensitive configuration.

A noncompliant workload may be rejected before its containers begin executing.

<img src="../images/runtime-restricted-profle-enforcement.png" alt="Restricted profile enforcement" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  

### **4.3 Verification**

The following commands support verification of namespace configuration and workload execution:

```shell
kubectl get namespace lab8 --show-labels
kubectl get deployments -n lab8
kubectl get pods -n lab8
kubectl get events -n lab8
kubectl exec -n lab8 deployment/secure-notes -- id
```

The expected process identity includes UID and GID 1001, rather than root.

The namespace configuration was demonstrated during the laboratory exercise but is not independently established by `deployment.yaml` itself.

## **5. Kyverno Admission Control**

### **5.1 Objective**

Pod Security Standards establish general workload security requirements. Kyverno extends admission control by allowing project-specific infrastructure requirements to be expressed as executable policies.

The SecureNotes custom admission policy requires every regular application container within matching Pods to define CPU and memory limits.

This converts a resource governance requirement into an enforceable deployment constraint.

### **5.2 Policy configuration**

**Source:** `k8s/policy.yaml`

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: require-resource-limits
spec:
  validationActions:
    - Deny

  matchConstraints:
    namespaceSelector:
      matchLabels:
        kubernetes.io/metadata.name: lab8
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]

  validations:
    - expression: >
        object.spec.containers.all(c,
          has(c.resources) &&
          has(c.resources.limits) &&
          'cpu' in c.resources.limits &&
          'memory' in c.resources.limits
        )
      message: "CPU and memory limits are required."
```

### **5.3 Policy configuration analysis**

| Configuration             | Purpose                                          |
| ------------------------- | ------------------------------------------------ |
| `ValidatingPolicy`        | Defines a Kubernetes admission validation policy |
| `validationActions: Deny` | Rejects requests that violate the policy         |
| `namespaceSelector`       | Restricts evaluation to the `lab8` namespace     |
| `operations`              | Evaluates Pod creation and update requests       |
| `resources: ["pods"]`     | Targets Kubernetes Pods                          |
| `expression`              | Defines the custom CEL validation requirement    |
| `message`                 | Communicates the reason for rejection            |

### **5.4 Common Expression Language evaluation**

The policy uses Common Expression Language (CEL) to evaluate each container in the Pod specification.

```shell
object.spec.containers.all(c,
  has(c.resources) &&
  has(c.resources.limits) &&
  'cpu' in c.resources.limits &&
  'memory' in c.resources.limits
)
```

All four conditions must be satisfied for every regular container.

| Condition                        | Requirement                   |
| -------------------------------- | ----------------------------- |
| `has(c.resources)`               | Resource configuration exists |
| `has(c.resources.limits)`        | Resource limits exist         |
| `'cpu' in c.resources.limits`    | CPU limit is defined          |
| `'memory' in c.resources.limits` | Memory limit is defined       |

### **5.5 Admission decision matrix**

| Namespace       | CPU limit | Memory limit | Policy decision |
| --------------- | --------- | ------------ | --------------- |
| `lab8`          | Yes       | Yes          | Accept          |
| `lab8`          | Yes       | No           | Deny            |
| `lab8`          | No        | Yes          | Deny            |
| `lab8`          | No        | No           | Deny            |
| Other namespace | No        | No           | Not evaluated   |

For a Pod containing multiple regular containers, every container must satisfy the policy.

### **5.6 Demonstrated policy enforcement**

According to the recorded Lab 8 results:

| Test                                    | Observed result           |
| --------------------------------------- | ------------------------- |
| Deployment with CPU and memory limits   | Accepted                  |
| Deployment with resource limits removed | Rejected at Pod admission |

The policy was migrated from the legacy `ClusterPolicy` implementation to the `ValidatingPolicy` API during laboratory development.

### **5.7 Relationship to OPA**

The project implements policy as code at multiple infrastructure boundaries.

| Characteristic     | OPA                     | Kyverno                      |
| ------------------ | ----------------------- | ---------------------------- |
| Assessment target  | Terraform plan          | Kubernetes admission request |
| Policy language    | Rego                    | CEL in the current policy    |
| Execution stage    | Infrastructure planning | Workload admission           |
| Custom requirement | Nonempty S3 Project tag | CPU and memory limits        |
| Enforcement        | Workflow failure        | Admission denial             |

Both implementations demonstrate the translation of infrastructure governance requirements into automated enforcement mechanisms.

### **5.8 Policy limitations**

The current policy checks for the presence of CPU and memory limits but does not establish acceptable minimum or maximum quantities.

It also does not explicitly evaluate init containers, enforce resource requests, verify container signatures, or restrict registry sources.

These are potential future policy extensions.

## **6. CIS Kubernetes Benchmark Assessment**

### **6.1 Objective**

Kubernetes workload hardening does not independently establish that the underlying cluster is securely configured.

Kube-bench evaluates Kubernetes configuration against applicable CIS Kubernetes Benchmark checks.

The assessment addresses areas including control plane configuration, authentication, authorization, audit logging, file permissions, and node security.

### **6.2 Baseline assessment results**

**Evidence:** `k8s/kube-bench-before.txt`

```
== Summary total ==
63 checks PASS
12 checks FAIL
56 checks WARN
0 checks INFO
```

The baseline assessment identified twelve failed automated checks requiring investigation.

### **6.3 Identified weaknesses and remediation**

| CIS check | Identified weakness                         | Recorded remediation               |
| --------- | ------------------------------------------- | ---------------------------------- |
| 1.2.15    | API server profiling enabled                | Disable profiling                  |
| 1.3.2     | Controller manager profiling enabled        | Disable profiling                  |
| 1.4.1     | Scheduler profiling enabled                 | Disable profiling                  |
| 4.1.1     | Kubelet service file permissions            | Restrict permissions to 600        |
| 4.1.9     | Kubelet configuration file permissions      | Restrict permissions to 600        |
| 1.2.16    | Missing audit log path                      | Configure audit logging            |
| 1.2.17    | Audit log maximum age                       | Configure retention                |
| 1.2.18    | Audit log backup count                      | Configure rotation limits          |
| 1.2.19    | Audit log maximum size                      | Configure size limits              |
| 1.2.30    | Extended service account token expiration   | Disable token expiration extension |
| 1.2.5     | Kubelet certificate authority configuration | Configure authenticated TLS        |
| 1.1.12    | etcd data directory ownership               | Accepted laboratory residual risk  |

### **6.4 Security rationale**

| Remediation category            | Security benefit                                |
| ------------------------------- | ----------------------------------------------- |
| Disable profiling               | Reduce unnecessary diagnostic exposure          |
| Restrict file permissions       | Protect security-sensitive configuration files  |
| Enable audit logging            | Improve accountability and investigation        |
| Bound audit log retention       | Manage storage and preserve relevant evidence   |
| Restrict token expiration       | Reduce extended credential exposure             |
| Verify kubelet TLS certificates | Strengthen control plane-to-node authentication |

### **6.5 Post-remediation assessment**

**Evidence:** `k8s/kube-bench-after.txt`

```
== Summary total ==
75 checks PASS
1 checks FAIL
55 checks WARN
0 checks INFO
```
 
| Metric | Before | After | Change |
| ------ | ------ | ----- | ------ |
| PASS   | 63     | 75    | +12    |
| FAIL   | 12     | 1     | -11    |
| WARN   | 56     | 55    | -1     |
| INFO   | 0      | 0     | 0      |
| Total  | 131    | 131   | 0      |

The reduction in failed checks is calculated as:

$$
\frac{12-1}{12}\times100=91.67\\% 
$$

This represents a measurable improvement in the assessed cluster configuration. It does not represent a 91.7% reduction in overall cybersecurity risk.

### **6.6 Accepted residual finding**

The final assessment retains one failed automated check:

```text
[FAIL] 1.1.12 Ensure that the etcd data directory
ownership is set to etcd:etcd (Automated)
```

The finding was intentionally left unresolved during the laboratory exercise to avoid compromising the stability of the local kind cluster.

| Risk consideration       | Assessment                                               |
| ------------------------ | -------------------------------------------------------- |
| Affected component       | etcd data directory                                      |
| Security concern         | Ownership of sensitive cluster state                     |
| Environment              | Disposable local laboratory cluster                      |
| Decision                 | Defer remediation                                        |
| Justification            | Avoid unintended disruption to laboratory infrastructure |
| Production applicability | Requires separate assessment                             |

Additionally, the remaining 55 WARN results require further review. They must not be interpreted as passing automated checks.

## **7. Falco Runtime Threat Detection**

### **7.1 Objective**

Falco provides runtime visibility into container and operating system activity.

Unlike vulnerability scanners, which primarily evaluate known weaknesses in software components, Falco evaluates observed runtime events against security detection rules.

This allows suspicious behavior to be identified after a workload has already been admitted and started.

### **7.2 Runtime detection architecture**

<img src="../images/runtime-detection-architecture.png" alt="Runtime detection architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  

Falco is primarily a detective control. The configured implementation generates alerts but does not automatically terminate containers, block system calls, or isolate workloads.

### **7.3 Falco configuration**

Falco 0.45.2 was deployed using Helm within the local Kubernetes environment.

**Source:** `falco/falco-values.yaml`

```yaml
driver:
  kind: modern_ebpf

tty: true
```

| Configuration | Purpose                                          |
| ------------- | ------------------------------------------------ |
| `modern_ebpf` | Selects modern eBPF-based system call monitoring |
| `tty: true`   | Enables terminal-style output behavior           |
| Helm values   | Provides deployment customization                |
| Custom rules  | Extends default runtime detection coverage       |

The modern eBPF driver successfully operated within the laboratory's WSL2 environment.

## **8. Custom Runtime Detection Policy**

### **8.1 Security requirement**

Running application containers should generally remain consistent with the software image that was constructed, assessed, verified, and deployed.

Unexpected package manager execution may indicate attempts to modify the container after deployment.

Such activity can undermine assumptions associated with immutable application artifacts.

### **8.2 Custom Falco rule**

```yaml
customRules:
  lab11-rules.yaml: |-
    - rule: Lab11 Package Manager Run in Container
      desc: A package manager was launched inside a running container
      condition: >
        evt.type in (execve, execveat) and evt.dir=< and
        container.id != host and
        proc.name in (apk, apt, apt-get, yum, dnf, pip, pip3, npm)
      output: >
        Package manager run in container (user=%user.name
        command=%proc.cmdline container=%container.name
        image=%container.image.repository)
      priority: WARNING
      tags: [lab11, container, mitre_execution]
```

### **8.3 Detection condition analysis**

| Expression                       | Purpose                                         |
| -------------------------------- | ----------------------------------------------- |
| `evt.type in (execve, execveat)` | Selects process execution system call events    |
| `evt.dir=<`                      | Selects the system call exit event              |
| `container.id != host`           | Excludes ordinary host processes                |
| `proc.name in (...)`             | Matches specified package manager process names |
| `priority: WARNING`              | Assigns the resulting alert priority            |

All conditions must be satisfied for the custom rule to generate an alert.

### **8.4 Package manager coverage**

| Package manager  | Ecosystem                     |
| ---------------- | ----------------------------- |
| `apk`            | Alpine Linux                  |
| `apt`, `apt-get` | Debian and Ubuntu             |
| `yum`, `dnf`     | RPM-based Linux distributions |
| `pip`, `pip3`    | Python                        |
| `npm`            | Node.js                       |

### **8.5 Detection decision matrix**

| Execution location | Process                    | Expected custom rule result |
| ------------------ | -------------------------- | --------------------------- |
| Container          | `apk`                      | Alert                       |
| Container          | `apt-get`                  | Alert                       |
| Container          | `pip`                      | Alert                       |
| Container          | `npm`                      | Alert                       |
| Container          | Python application process | No match                    |
| Container          | `whoami`                   | No match                    |
| Host               | `apt-get`                  | No match                    |

These expected outcomes describe the custom rule only. Other Falco rules may generate additional alerts for the same activity.

### **8.6 Security event context**

The custom alert includes contextual information supporting investigation.

| Output field                  | Investigation purpose                    |
| ----------------------------- | ---------------------------------------- |
| `%user.name`                  | Identify the executing user              |
| `%proc.cmdline`               | Identify the observed command            |
| `%container.name`             | Identify the affected container          |
| `%container.image.repository` | Identify the associated image repository |

The captured laboratory alerts also include Kubernetes namespace and Pod identification.

### **8.7 Detection limitations**

The rule detects process execution rather than proving that a package was successfully installed.

Legitimate package manager operations may also generate alerts, while modifications performed through other processes may not match the rule.

Command-line information may contain sensitive values, so runtime event logs require appropriate access restrictions.

## **9. Runtime Security Simulation**

### **9.1 Simulation environment**

A controlled security simulation was performed against a deliberately unhardened Alpine container.

| Property           | Value                    |
| ------------------ | ------------------------ |
| Namespace          | `lab11-victim`           |
| Container          | `victim`                 |
| Container image    | `alpine:3`               |
| Execution identity | Root                     |
| Runtime monitor    | Falco                    |
| Environment        | Local Kubernetes cluster |

The simulation intentionally permitted behaviors that the hardened SecureNotes deployment is designed to restrict.

### **9.2 Captured runtime events**

**Evidence:** `falco/falco-alerts.txt`

### **Runtime incident timeline**

November 29, 2026 · UTC

1. **00:16:15**

   Modern BPF monitoring probe initialized.
2. **01:03:51**

   Notice

   Interactive container shell detected.
3. **01:04:12**

   Warning

   Sensitive file access detected.
4. **01:12:18**

   Notice

   Additional interactive shell alert.
5. **01:15:23**

   System call monitoring probe initialized again.
6. **01:19:01**

   Warning

   Custom package manager execution rule triggered.

### **9.3 Detection results**

| Simulated behavior          | Alert priority | Result            |
| --------------------------- | -------------- | ----------------- |
| Interactive shell execution | Notice         | Detected          |
| Sensitive file access       | Warning        | Detected          |
| Package manager execution   | Warning        | Detected          |
| User identity inspection    | Not applicable | No captured alert |

All three intended categories of suspicious behavior were successfully detected.

The raw evidence contains two interactive shell alerts, one sensitive file access alert, and one custom package manager alert.

No actual container breakout occurred.

### **9.4 Custom detection evidence**

The captured custom rule output includes:

```text
Warning Package manager run in container
(user=root
command=apk add --no-cache curl
container=victim
image=docker.io/library/alpine)
```

The alert demonstrates that Falco detected process execution consistent with an unexpected modification of the running container environment.

It does not independently establish that an actual compromise occurred.

### **9.5 Detection effectiveness**

| Metric                                  | Result |
| --------------------------------------- | ------ |
| Intended suspicious behavior categories | 3      |
| Successfully detected categories        | 3      |
| Captured Notice alerts                  | 2      |
| Captured Warning alerts                 | 2      |
| Captured container breakouts            | 0      |

The simulation demonstrated the expected detection behavior for the selected scenarios. It does not establish a general detection rate for arbitrary container attacks.

## **10. Incident Response**

### **10.1 Incident investigation lifecycle**

<img src="../images/runtime-incident-investigation-lifecycle.png" alt="Incident investigation lifecycle " style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  

This represents a proposed incident response procedure informed by the laboratory exercise. Automated containment and recovery based on Falco alerts are not currently implemented.

### **10.2 Alert triage**

| Alert                        | Investigation considerations                                                       |
| ---------------------------- | ---------------------------------------------------------------------------------- |
| Interactive shell            | Determine whether shell access was authorized and identify the initiating identity |
| Sensitive file access        | Determine why the process accessed protected information                           |
| Package manager execution    | Determine whether runtime modification was expected                                |
| Repeated suspicious activity | Correlate events and investigate possible compromise                               |

### **10.3 Incident postmortem**

The laboratory exercise produced a blameless incident postmortem documenting:

- The incident timeline.
- Observed runtime security alerts.
- Contributing workload configuration weaknesses.
- Detection successes and limitations.
- Recommended preventive controls.
- Follow-up responsibilities and deadlines.

Detailed evidence: Lab 11 Runtime Security Incident Postmortem.

### **10.4 Relationship to application recovery**

SecureNotes already implements automated application image recovery through the Lightsail delivery workflow.

However, that recovery mechanism is initiated by deployment or integration testing failures, not runtime security alerts.

| Recovery capability                    | Implementation  |
| -------------------------------------- | --------------- |
| Deployment failure recovery            | Implemented     |
| Integration test failure recovery      | Implemented     |
| Historical image restoration           | Implemented     |
| Recovery health verification           | Implemented     |
| Falco-triggered recovery               | Not implemented |
| Automated workload isolation           | Not implemented |
| Automated forensic evidence collection | Not implemented |

Connecting runtime detection to controlled incident response would represent a future architectural extension.

## **11. Consolidated Security Control Assessment**

### **11.1 Preventive versus detective controls**

| Control                           | Classification          | Enforcement mechanism                  |
| --------------------------------- | ----------------------- | -------------------------------------- |
| Non-root execution                | Preventive              | Kubernetes security context            |
| Privilege escalation restrictions | Preventive              | Container security context             |
| Dropped capabilities              | Preventive              | Container runtime                      |
| Seccomp restrictions              | Preventive              | Container runtime                      |
| CPU and memory limits             | Preventive              | Resource management                    |
| Restricted Pod Security Standards | Preventive              | Admission control                      |
| Kyverno policy                    | Preventive              | Admission denial                       |
| kube-bench                        | Detective               | Configuration assessment               |
| Kubernetes audit logging          | Detective               | Recorded API activity                  |
| Falco                             | Detective               | Runtime security alerts                |
| Incident postmortem               | Corrective / supporting | Investigation and remediation planning |

### **11.2 Security assessment throughout the workload lifecycle**

| Stage               | Security question                         | Relevant mechanism    |
| ------------------- | ----------------------------------------- | --------------------- |
| Before construction | Is the source code secure?                | Semgrep               |
| During construction | Are known vulnerable components present?  | Trivy                 |
| Before publication  | Is the artifact trusted?                  | Cosign and provenance |
| Before scheduling   | Is the workload configuration acceptable? | PSS and Kyverno       |
| Cluster operation   | Is orchestration securely configured?     | kube-bench            |
| During execution    | Is suspicious behavior occurring?         | Falco                 |
| After detection     | How should the incident be addressed?     | Incident response     |

The security architecture combines controls addressing both artifact integrity and behavior after execution begins.

### **11.3 STRIDE alignment**

| Threat category        | Relevant security control                                              |
| ---------------------- | ---------------------------------------------------------------------- |
| Spoofing               | Authenticated kubelet TLS communication                                |
| Tampering              | Runtime modification detection                                         |
| Repudiation            | Kubernetes audit logging and Falco event records                       |
| Information disclosure | Sensitive file access detection and restricted privileges              |
| Denial of service      | CPU and memory limits                                                  |
| Elevation of privilege | Non-root execution, capability restrictions and Pod Security Standards |

These controls address selected threats within each category rather than eliminating all associated risks.

## **12. Production Applicability and Residual Risk**

### **12.1 Laboratory versus production controls**

| Security capability                 | Local Kubernetes laboratory | Current Lightsail production |
| ----------------------------------- | --------------------------- | ---------------------------- |
| Kubernetes security contexts        | Demonstrated                | Not applicable               |
| Pod Security Standards              | Demonstrated                | Not applicable               |
| Kyverno admission enforcement       | Demonstrated                | Not applicable               |
| CIS Kubernetes assessment           | Demonstrated                | Not applicable               |
| Control plane audit logging         | Demonstrated                | Not applicable               |
| Falco runtime monitoring            | Demonstrated                | Not implemented              |
| Custom runtime detection rules      | Demonstrated                | Not implemented              |
| Container image assessment          | Available through CI/CD     | Implemented                  |
| Cryptographic artifact verification | Available through CI/CD     | Implemented                  |
| Automated image recovery            | Not part of these labs      | Implemented                  |

The project must distinguish security capabilities demonstrated through controlled experiments from those continuously enforced in production.

### **12.2 Limitations**

| Limitation                                                       | Implication                                                              |
| ---------------------------------------------------------------- | ------------------------------------------------------------------------ |
| Local Kubernetes cluster                                         | Assessment does not represent the production hosting environment         |
| Single application replica                                       | Limited availability and resilience                                      |
| Tag-addressed local image                                        | Artifact identity not independently verified at admission                |
| No explicit read-only root filesystem in the deployment manifest | Runtime filesystem modifications remain possible where permissions allow |
| Limited custom admission policy                                  | Only specified resource requirements are enforced                        |
| No explicit network policy in the reviewed manifests             | Workload network isolation is not established by these files             |
| Remaining CIS finding                                            | Cluster hardening remains incomplete                                     |
| Remaining CIS warnings                                           | Additional manual assessment is required                                 |
| Narrow custom Falco rule coverage                                | Some suspicious activities may remain undetected                         |
| Manual alert investigation                                       | No automated notification or containment                                 |
| No scheduled runtime assessment                                  | Laboratory controls are not continuously reassessed                      |
| No centralized runtime evidence retention                        | Historical event availability depends on retained logs                   |

### **12.3 Proposed hardening improvements**

| Improvement                                   | Security benefit                                   | Estimated effort |
| --------------------------------------------- | -------------------------------------------------- | ---------------- |
| Add Rego/CEL policy regression tests          | Verify expected policy outcomes                    | Low              |
| Extend resource validation to init containers | Improve admission coverage                         | Low              |
| Add read-only filesystem configuration        | Restrict runtime modifications                     | Low              |
| Pin deployment images by digest               | Improve artifact identity                          | Low              |
| Expand Falco detection rules                  | Increase runtime visibility                        | Moderate         |
| Implement Kubernetes NetworkPolicies          | Restrict workload communication                    | Moderate         |
| Configure Falco alert routing                 | Improve incident notification                      | Moderate         |
| Automate local Kubernetes assessments         | Establish recurring verification                   | Moderate         |
| Add signature verification at admission       | Extend artifact trust into orchestration           | High             |
| Implement production runtime monitoring       | Establish visibility into live production behavior | High             |

These are proposed improvements, not implemented production controls.

## **13. Proposed Scheduled Runtime Security Workflow**

The project could extend its existing weekly assessment architecture with an isolated Kubernetes runtime security workflow.

Proposed execution time:

```yaml
schedule:
  - cron: '25 15 * * 1'
```

Monday at 15:25 UTC.

### **13.1 Proposed execution architecture**

<img src="../images/runtime-proposed-execution-architecture.png" alt="Proposed Execution Architecture" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:300px">  
 

### **13.2 Proposed evidence retention**

| Evidence                          | Proposed retention |
| --------------------------------- | ------------------ |
| Kubernetes admission test results | 30 days            |
| kube-bench assessment             | 30 days            |
| Falco detection test results      | 30 days            |
| Runtime assessment summary        | 30 days            |

The proposed retention periods are consistent with several existing SecureNotes assessment artifacts.

**This workflow has not been implemented.** Its feasibility, execution environment requirements, and security privileges would require further evaluation.

## **14. NIST SSDF Alignment**

| Practice | Application                                                            |
| -------- | ---------------------------------------------------------------------- |
| PO.3     | Kubernetes and runtime security assessment tooling                     |
| PO.4     | Explicit workload security and admission requirements                  |
| PO.5     | Isolated and security-conscious assessment environments                |
| PS.1     | Protection of sensitive cluster resources and configuration            |
| PW\.8    | Executable application and runtime security testing                    |
| PW\.9    | Security-conscious workload configuration                              |
| RV.1     | Identification of runtime security events and configuration weaknesses |
| RV.2     | Investigation and remediation of identified weaknesses                 |
| RV.3     | Postmortem analysis of contributing configuration weaknesses           |

These mappings identify contributions toward SSDF Version 1.1 practices rather than complete compliance.

## **15. Supporting Evidence and References**

### **15.1 Existing laboratory documentation**

| Document                    | Content                               |
| --------------------------- | ------------------------------------- |
| Lab 8: Kubernetes Security  | Workload hardening and CIS assessment |
| Lab 8: Kubernetes Notes     | Implementation and remediation notes  |
| Lab 11: Runtime Security    | Falco detection exercises             |
| Lab 11: Incident Postmortem | Incident analysis and response        |

### **15.2 Suggested screenshots**

We already have the raw evidence, so screenshots are optional.

| Suggested filename                  | Evidence                                           |
| ----------------------------------- | -------------------------------------------------- |
| `runtime-kubernetes-deployment.png` | Running SecureNotes Pod                            |
| `runtime-nonroot-identity.png`      | Process UID and GID                                |
| `runtime-kyverno-denial.png`        | Admission policy rejecting missing resource limits |
| `runtime-kubebench-before.png`      | Baseline assessment totals                         |
| `runtime-kubebench-after.png`       | Post-remediation assessment totals                 |
| `runtime-falco-alerts.png`          | Captured runtime security alerts                   |
| `runtime-falco-custom-rule.png`     | Custom package manager detection                   |

### **15.3 Technical references**

- [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/?utm_source=chatgpt.com)
- [Kubernetes Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/?utm_source=chatgpt.com)
- [Kyverno Documentation](https://kyverno.io/docs/?utm_source=chatgpt.com)
- [kube-bench](https://github.com/aquasecurity/kube-bench?utm_source=chatgpt.com)
- [Falco Documentation](https://falco.org/docs/?utm_source=chatgpt.com)
- [NIST SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final?utm_source=chatgpt.com)

## **16. Conclusion**

The SecureNotes Kubernetes and runtime security exercises demonstrate how application security can extend beyond traditional CI/CD assessment.

Kubernetes security contexts restrict workload privileges, admission policies enforce infrastructure requirements, kube-bench identifies cluster configuration weaknesses, and Falco provides visibility into suspicious runtime behavior.

The laboratory implementation produced measurable improvements in Kubernetes configuration security and successfully demonstrated multiple runtime detection scenarios.

These exercises reinforce the importance of combining preventive, detective, and corrective security mechanisms throughout the application lifecycle.

Although these controls are not currently deployed within the Lightsail production environment, they establish a technical foundation for future orchestration security, runtime monitoring, and incident response capabilities.
 