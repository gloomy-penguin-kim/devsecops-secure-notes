## Lab 11: Runtime Security Incident Postmortem

### Summary
A simulated security incident was conducted against a disposable Alpine container running in a Kubernetes cluster on Windows using Docker Desktop and WSL2. Falco 0.45.2 was deployed using Helm with the modern eBPF driver. The simulation demonstrated successful detection of interactive shell access, sensitive file access, and package manager execution.

### Timeline (November 29, 2026, UTC)
***00:16:15***: Falco initialized its system call monitoring probe.\
***01:03:51***: An interactive shell running as root triggered a Notice alert.\
***01:04:12***: Reading `/etc/shadow `triggered a Warning alert.\
***01:19:01***: Executing `apk add --no-cache curl` triggered a custom Warning alert.\

### Detection Coverage and Limitations
Falco successfully identified suspicious activities and provided contextual information, including timestamps, usernames, process names, container IDs, and Kubernetes namespaces. The `whoami` command was not represented in the captured alerts, demonstrating that detection depends on configured security rules rather than identifying every command as suspicious.
The custom package manager rule detected behavior inconsistent with immutable container deployments. However, legitimate administrative activities could also trigger this rule. Alerts were captured in logs, but automated notification and incident response mechanisms were not configured.

### Contributing Factors
The victim container was intentionally deployed without the security restrictions implemented in previous labs. It permitted root execution, interactive shell access, sensitive file access, and package manager execution. These conditions demonstrate how insufficient runtime restrictions can allow suspicious activities even when an application has passed earlier security checks.

### What Went Well
Falco successfully operated within the WSL2 environment, eliminating the need for an external Linux server. Both default detection rules and the custom rule generated alerts containing sufficient contextual information to identify the affected workload. No actual container breakout occurred.

### Follow-up Actions
- Platform team, December 6, 2026: Enforce the Restricted Pod Security Standard in production namespaces and verify that noncompliant root containers are rejected.
- Security operations, December 13, 2026: Configure automated routing of Warning-level Falco alerts and develop an incident response runbook for unexpected shell access, sensitive file access, and package manager execution.
 
#### AI assistance disclosure: ChatGPT assisted with configuration guidance, alert interpretation, and postmortem drafting.
