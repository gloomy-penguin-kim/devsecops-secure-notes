# **Scheduled Security Assessments and Maintenance**

## **1. Objective**

SecureNotes implements scheduled security assessments and maintenance operations to support ongoing application security beyond individual code changes and production releases.

Scheduled execution provides opportunities to identify newly disclosed vulnerabilities, reassess infrastructure policies, maintain dependencies, and remove obsolete database records without requiring manual intervention.

## **2. Weekly execution schedule**

| Time (UTC)  | CST   | CDT   | Monday task                            | Status            |
| ----------- | ----- | ----- | -------------------------------------- | ----------------- |
| 09:00       | 03:00 | 04:00 | Neon JWT revocation cleanup            | Documented        |
| 13:25       | 07:25 | 08:25 | Comprehensive security validation      | Configured        |
| 14:25       | 08:25 | 09:25 | Authenticated Terraform planning       | Configured        |
| 15:25       | 09:25 | 10:25 | Kubernetes runtime security assessment | Proposed          |
| Unspecified | —     | —     | Dependabot dependency maintenance      | Configured weekly |

**Dependabot**

Weekly dependency assessment, independently scheduled

Scheduled operations are independently configured. The chronological ordering does not establish execution dependencies between them.

## **3. Scheduled operation inventory**

| Operation                             | Configuration           | Cron expression          |
| ------------------------------------- | ----------------------- | ------------------------ |
| JWT revocation cleanup                | Neon scheduled function | `0 9 * * 1`              |
| Security validation                   | `security.yml`          | `25 13 * * 1`            |
| Authenticated infrastructure planning | `terraform-plan.yml`    | `25 14 * * 1`            |
| Runtime security assessment           | Future workflow         | `25 15 * * 1` (proposed) |
| Dependency maintenance                | `dependabot.yml`        | Weekly interval          |

### **3.1 Neon JWT revocation cleanup**

**Source:** [jwtcleanup.ts](../../scripts/neon-trigger/jwtcleanup.ts)

The scheduled `jwtcleanup` function removes obsolete JWT revocation records from the Neon PostgreSQL database.

According to the existing implementation documentation, records become eligible for deletion when their original token expiration is at least one week in the past.

The documented deletion criterion is equivalent to:

```sql
DELETE FROM public.revoked_tokens
WHERE expires_at <= NOW() - INTERVAL '1 week';
```

This operation does not revoke active JWTs or replace application-level token validation.

Its purpose is to prevent indefinite accumulation of obsolete revocation records.

| Property              | Configuration                                   |
| --------------------- | ----------------------------------------------- |
| Function              | `jwtcleanup`                                    |
| Trigger               | `weekly-jwt-cleanup`                            |
| Execution environment | Neon Functions                                  |
| Frequency             | Weekly                                          |
| Authentication        | Documented Neon trigger invocation validation   |
| Database modification | Deletion of eligible expired revocation records |
| Evidence              | Function execution logs and deletion count      |

Detailed documentation: Neon JWT revocation cleanup.

### **3.2 Comprehensive security validation**

```yaml
schedule:
  - cron: '25 13 * * 1'
```

The scheduled execution of `security.yml` enables comprehensive security reassessment independently of application changes.

This is particularly useful because vulnerability databases and security assessment rules may change even when the repository remains unchanged.

The workflow performs application testing, static analysis, dependency assessment, infrastructure policy evaluation, container security assessment, dynamic application security testing, and aggregate security enforcement.

Detailed documentation: [Security validation workflow](./01-security.md).

### **3.3 Authenticated Terraform planning**

```yaml
schedule:
  - cron: '25 14 * * 1'
```

The authenticated Terraform workflow periodically validates cloud authentication, Terraform planning, and custom infrastructure governance requirements.

The workflow uses temporary AWS credentials obtained through GitHub OIDC.

It does not provision resources or currently perform comprehensive production infrastructure drift detection.

Detailed documentation: [Authenticated Terraform planning](https://04-terraform-plan.md?utm_source=chatgpt.com).

### **3.4 Dependency maintenance**

```yaml
schedule:
  interval: "weekly"

cooldown:
  default-days: 7
```

Dependabot independently performs weekly dependency version assessments for Python packages, GitHub Actions, and Docker image dependencies.

Eligible updates are proposed through pull requests and subsequently enter the existing security validation process.

Detailed documentation: [Dependency maintenance](https://03-dependabot.md?utm_source=chatgpt.com).

### **3.5 Proposed runtime security assessment**

A future scheduled workflow could periodically create a disposable Kubernetes environment and evaluate the SecureNotes deployment configuration.

Potential assessment activities include Kubernetes Pod Security Standards, Kyverno admission policies, kube-bench configuration assessment, and Falco runtime security detection.

This would establish recurring assessment of container orchestration and runtime security controls.

However, a disposable Kubernetes assessment would not constitute continuous monitoring of the actual Lightsail production environment.

## **4. Scheduled versus event-driven execution**

Not every automated security operation requires a schedule.

The SecureNotes architecture combines periodic reassessment with operations initiated by repository and deployment events.

| Operation                              | Scheduled | Event-driven                                 |
| -------------------------------------- | --------- | -------------------------------------------- |
| Security validation                    | Yes       | Yes                                          |
| Authenticated Terraform planning       | Yes       | Manual dispatch                              |
| Dependency maintenance                 | Yes       | Security updates if enabled                  |
| JWT revocation cleanup                 | Yes       | No additional trigger documented             |
| Container construction and publication | No        | Merge or push to `main`                      |
| Production deployment                  | No        | Successful artifact publication              |
| Production integration testing         | No        | Successful deployment                        |
| Automated rollback                     | No        | Qualifying deployment or integration failure |
| Recovery verification                  | No        | Successful rollback                          |
| Runtime security assessment            | Proposed  | Not implemented                              |

<img src="../images/scheduling-scheduled-vs-events.png" alt="Scheduling" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 
This combination addresses both risks introduced by new software changes and risks that emerge over time.

## **5. Credential boundaries**

Scheduled operations have different authentication and authorization requirements.

| Operation                        | Credential boundary                                           |
| -------------------------------- | ------------------------------------------------------------- |
| Neon cleanup                     | Neon function database connection                             |
| Security validation              | Repository read access and disposable assessment environments |
| Authenticated Terraform planning | Dedicated temporary AWS planning role                         |
| Dependabot                       | GitHub-managed dependency maintenance identity                |
| Proposed runtime assessment      | Intended isolated assessment environment                      |

Separating these credential boundaries reduces unnecessary access to production resources.

## **6. Scheduled assessment evidence**

| Evidence                               | Retention          |
| -------------------------------------- | ------------------ |
| SBOM                                   | 90 days            |
| Infrastructure security reports        | 30 days            |
| Container vulnerability assessment     | 30 days            |
| DAST reports                           | 14 days            |
| Authenticated Terraform policy reports | 30 days            |
| Neon function execution logs           | Platform-dependent |
| Dependabot pull requests               | Repository history |

Because the principal security assessments execute weekly, these retention periods provide different historical investigation windows.


## **7. Scheduling limitations**

| Limitation                                  | Implication                                                                               |
| ------------------------------------------- | ----------------------------------------------------------------------------------------- |
| Independent schedules                       | Successful completion of an earlier assessment is not required for subsequent assessments |
| Weekly assessment frequency                 | Security weaknesses may remain undetected between executions                              |
| Platform scheduling delays                  | Execution may not begin at the exact configured minute                                    |
| External service dependencies               | Availability problems may interrupt assessments                                           |
| Limited artifact retention                  | Historical assessment evidence eventually expires                                         |
| No centralized scheduled-job monitoring     | Missed or unsuccessful executions may require manual investigation                        |
| No scheduled production image reassessment  | The deployed image is not necessarily identical to a newly assessed build                 |
| Runtime security assessment not implemented | Recurring Kubernetes and Falco validation remains a future enhancement                    |

## **8. NIST SSDF alignment**

| Practice | Application                                                   |
| -------- | ------------------------------------------------------------- |
| PO.3     | Automated security assessment toolchains                      |
| PO.4     | Recurring evaluation against security requirements            |
| PW\.4    | Ongoing third-party dependency maintenance                    |
| PW\.7    | Repeated analysis of source and infrastructure configuration  |
| PW\.8    | Recurring executable software assessment                      |
| RV.1     | Periodic identification of newly disclosed vulnerabilities    |
| RV.2     | Supports vulnerability remediation and dependency maintenance |

These mappings represent contributions toward SSDF practices rather than complete compliance.

## **9. Conclusion**

The SecureNotes scheduling architecture extends security assessment beyond individual development and deployment events.

Recurring assessments, dependency maintenance, authenticated infrastructure planning, and database housekeeping establish a foundation for ongoing security maintenance throughout the application lifecycle.

Future improvements should focus on reassessment of deployed artifacts, centralized monitoring of scheduled operations, and recurring runtime security validation.
 