# `dependabot.yml`: Dependency maintenance 


# `dependabot.yml`**: Dependency Maintenance**

## **1. Objective**

Dependabot provides automated dependency maintenance for the SecureNotes project by identifying available dependency updates and generating pull requests for review.

Unlike the GitHub Actions workflows, Dependabot does not directly construct, assess, or deploy application artifacts. Instead, it initiates proposed changes that enter the existing security validation and release management processes.

The objective is to reduce dependency obsolescence while maintaining controlled review and security assessment of proposed updates.

## **2. Configuration**

**Source:** [`.github/dependabot.yml`](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/blob/main/.github/dependabot.yml)

```yaml
version: 2

updates:
  - package-ecosystem: "pip"
    directory: "/"
    schedule:
      interval: "weekly"
    cooldown:
      default-days: 7

  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
    cooldown:
      default-days: 7

  - package-ecosystem: "docker"
    directory: "/"
    schedule:
      interval: "weekly"
    cooldown:
      default-days: 7
```

The configuration defines three dependency ecosystems with consistent update scheduling and cooldown requirements.

## **3. Dependency ecosystem coverage**

| Ecosystem        | Target                      | Security significance                          |
| ---------------- | --------------------------- | ---------------------------------------------- |
| `pip`            | Python dependency manifests | Application and testing dependency maintenance |
| `github-actions` | GitHub Actions references   | CI/CD supply-chain maintenance                 |
| `docker`         | Dockerfile image references | Container base image maintenance               |

### **3.1 Python dependencies**

Python dependency maintenance addresses libraries used by the application and its development and testing environments.

Examples include Flask, SQLAlchemy, Flask-JWT-Extended, Pytest, and Requests.

Dependabot evaluates supported dependency manifests and proposes applicable version changes.

However, automated dependency maintenance does not independently establish that a proposed dependency version is secure or compatible with the application.

### **3.2 GitHub Actions dependencies**

GitHub Actions represent executable third-party dependencies within the software delivery pipeline.

SecureNotes uses commit SHA references for numerous workflow actions.

```yaml
uses: aws-actions/configure-aws-credentials@dc15517bef6b1d2dbba9c6871a971c61ecfbc08e
```

Commit SHA pinning establishes the identity of the referenced action revision. Dependabot complements this approach by proposing changes to newer action revisions without requiring the workflow to rely on a mutable version tag.

This is particularly important for actions responsible for cloud authentication, artifact publication, repository access, and cryptographic operations.

### **3.3 Docker dependencies**

The Docker ecosystem configuration monitors supported Dockerfile image references for available updates.

Updating base images can introduce operating system security patches, updated language runtimes, and dependency corrections.

However, this configuration does not guarantee maintenance of every scanner image referenced directly within GitHub Actions shell commands.

Tools such as Trivy, Semgrep, Hadolint, and OWASP ZAP require additional version and integrity management.

## **4. Update scheduling and cooldown**

```yaml
schedule:
  interval: "weekly"

cooldown:
  default-days: 7
```

| Configuration           | Purpose                                                    |
| ----------------------- | ---------------------------------------------------------- |
| Weekly schedule         | Periodically evaluates dependencies for version updates    |
| Seven-day cooldown      | Defers consideration of newly released dependency versions |
| Root directory          | Establishes the configured dependency manifest location    |
| Configuration version 2 | Selects the Dependabot configuration schema                |

The seven-day cooldown provides a short observation period during which defects in newly released dependency versions may be discovered.

It does not guarantee that a dependency has undergone security review or that malicious changes will have been identified.

**The cooldown applies to version updates, not Dependabot security updates.** [Security update functionality is separately controlled](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference?learn=dependency_version_updates&learnproduct=code-security&utm_source=chatgpt.com) through repository settings.


### **4.1 Scheduling behavior**

Because the configuration does not explicitly specify a day, time, or timezone, weekly update checks use [Dependabot's](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference?learn=dependency_version_updates&utm_source=chatgpt.com) default Monday scheduling with an automatically assigned execution time.  

The seven-day cooldown also does not guarantee that an update will be proposed exactly seven days after release. An eligible version must still be encountered during an update check.

## **5. Integration with security validation**

Dependabot-generated pull requests enter the same pre-merge security assessment process as developer-generated pull requests.

The `security.yml` workflow distinguishes branch push events from pull request events.

```yaml
on:
  push:
    branches-ignore:
      - main
      - 'dependabot/**'

  pull_request:
    branches: [main]

  workflow_dispatch:

  schedule:
    - cron: '25 13 * * 1'
```

Excluding `dependabot/**` from push-triggered execution prevents redundant branch-level assessments while retaining security validation through the pull request trigger.

### **5.1 Execution architecture**

<img src="../images/dependabot-5.1-execution-architecture.png" alt="dependabot.yml execution architecture: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

Dependabot does not independently authorize an update for production deployment. The existing security assessment and maintainer review processes remain responsible for that decision.

### **5.2 Security assessment coverage**

| Assessment           | Purpose                                             |
| -------------------- | --------------------------------------------------- |
| Pytest               | Detect application regressions                      |
| Semgrep              | Detect source code and workflow security weaknesses |
| SCA                  | Identify known dependency vulnerabilities           |
| SBOM                 | Record resolved dependency composition              |
| Checkov and OPA      | Evaluate infrastructure security requirements       |
| Hadolint             | Evaluate Dockerfile configuration                   |
| Container smoke test | Verify basic application execution                  |
| Trivy                | Assess container vulnerabilities                    |
| OWASP ZAP            | Evaluate observable HTTP security behavior          |
| Security gate        | Aggregate assessment outcomes                       |

This approach allows proposed dependency changes to be assessed within the broader application and infrastructure context.

## **6. Credential and permission isolation**

Dependabot-triggered workflows operate under additional GitHub security restrictions.

By default, these executions receive a read-only `GITHUB_TOKEN` and do not receive ordinary GitHub Actions secrets. [Dependabot has a separate secret mechanism.](https://docs.github.com/en/code-security/reference/supply-chain-security/troubleshoot-dependabot/dependabot-on-actions?utm_source=chatgpt.com)

The SecureNotes pre-merge security workflow is designed to operate without production credentials.

| Resource                                   | Required by Dependabot PR assessment? |
| ------------------------------------------ | ------------------------------------- |
| Repository read access                     | Yes                                   |
| Production database credentials            | No                                    |
| JWT production signing secret              | No                                    |
| Production integration account credentials | No                                    |
| AWS deployment credentials                 | No                                    |
| Production ECR publication permissions     | No                                    |

The infrastructure assessment uses a credential-free planning configuration, while container and DAST assessments operate against disposable application environments.

Production publication and deployment are performed separately after a merge into `main`.

This separation reduces the exposure of production credentials to proposed dependency changes.

## **7. Version updates versus security updates**

Dependabot provides several related dependency management capabilities.

| Capability                  | Purpose                                                     |
| --------------------------- | ----------------------------------------------------------- |
| Dependabot alerts           | Identify dependencies associated with known vulnerabilities |
| Dependabot security updates | Propose dependency changes addressing known vulnerabilities |
| Dependabot version updates  | Maintain dependencies as newer versions become available    |

The repository's `dependabot.yml` establishes scheduled version update behavior.

It does not independently establish whether Dependabot alerts and security updates are enabled in the repository's security settings.

Those settings should be verified separately.

## **8. Dependency update acceptance criteria**

Dependency updates should be evaluated before being approved for production.

| Acceptance criterion                     | Purpose                                  |
| ---------------------------------------- | ---------------------------------------- |
| Review proposed version or commit        | Establish dependency identity            |
| Review release notes                     | Identify behavioral changes              |
| Review security advisories               | Determine relevant security implications |
| Confirm successful automated assessments | Detect observable regressions            |
| Review permission changes                | Identify expanded privilege requirements |
| Evaluate compatibility                   | Detect breaking changes                  |
| Approve and merge                        | Establish maintainer authorization       |
| Verify production deployment             | Confirm operational compatibility        |

An additional assessment may be necessary when an update affects a component not exercised during pre-merge security validation.

For example, an update to the AWS credential configuration action requires verification of authenticated infrastructure operations after the update has been merged.

## **9. Demonstrated dependency maintenance**

### **9.1 AWS credential configuration action update**

On December 11, 2026, Dependabot generated a pull request updating the AWS authentication action.

**Evidence:** [Pull request #48](https://github.com/gloomy-penguin-kim/devsecops-secure-notes/pull/48?utm_source=chatgpt.com)

The pull request changed the action reference from:

```yaml
uses: aws-actions/configure-aws-credentials@a7f813323b74cca5ad725a7438839cc3654d731d
```

To:

```yaml
uses: aws-actions/configure-aws-credentials@dc15517bef6b1d2dbba9c6871a971c61ecfbc08e
```

The update affected four action references across two workflows.

| Workflow             | Affected operations                                         |
| -------------------- | ----------------------------------------------------------- |
| `container.yml`      | ECR publication, production deployment, deployment recovery |
| `terraform-plan.yml` | Authenticated infrastructure planning                       |

The pull request was successfully merged on December 11, 2026, at 11:07 UTC.

This demonstrates that Dependabot can maintain commit-pinned workflow dependencies while preserving explicit action revision identifiers.

### **9.2 Supporting evidence**

**Dependabot PR #48**:

<img src="../images/dependabot-merge-example.png" alt="dependabot PR #48" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px"> 

**Changed workflow files**:

<img src="../images/dependabot-changed-files.png" alt="dependabot PR #48" style="background-color: #ffffff; padding: 10px; border-radius: 6px; width:600px">  

## **10. Security considerations**

| Security consideration                        | Implemented control                              |
| --------------------------------------------- | ------------------------------------------------ |
| Dependency obsolescence                       | Weekly automated version assessment              |
| Immediate adoption of newly released versions | Seven-day cooldown                               |
| Workflow dependency integrity                 | Commit SHA references                            |
| Unauthorized production updates               | Pull request review process                      |
| Dependency-related regressions                | Automated security validation                    |
| Production credential disclosure              | Separation of pre-merge and production workflows |
| Redundant workflow execution                  | Dependabot branch push exclusion                 |
| Update traceability                           | Pull request and commit history                  |

## **11. Limitations and residual risk**

| Limitation                        | Implication                                                                  |
| --------------------------------- | ---------------------------------------------------------------------------- |
| Weekly assessment interval        | Newly available updates may not be identified immediately                    |
| Seven-day cooldown                | Ordinary version updates are intentionally delayed                           |
| Unpinned application dependencies | Dependency versions may change without manifest modifications                |
| Mutable scanner image references  | Some security tooling is outside explicit version maintenance                |
| Incomplete ecosystem coverage     | Terraform providers are not explicitly configured for Dependabot maintenance |
| Limited compatibility testing     | Automated assessments may not detect every breaking change                   |
| Manual review dependency          | Proposed updates may remain unmerged                                         |
| Third-party dependency compromise | Updated dependencies may introduce malicious behavior                        |
| Security update settings          | Additional repository-level capabilities require verification                |

### **11.1 Potential hardening improvements**

| Improvement                                            | Benefit                                      |
| ------------------------------------------------------ | -------------------------------------------- |
| Pin application dependency versions                    | Improve dependency traceability              |
| Pin security scanner image digests                     | Reduce mutable tooling dependencies          |
| Add Terraform dependency maintenance                   | Expand infrastructure dependency coverage    |
| Verify Dependabot security update settings             | Establish vulnerability remediation behavior |
| Define dependency review criteria                      | Improve consistency of update assessment     |
| Document response expectations for critical advisories | Reduce vulnerability remediation delays      |

These are proposed improvements rather than implemented controls.

## **12. NIST SSDF alignment**

| Practice | Application                                                            |
| -------- | ---------------------------------------------------------------------- |
| PO.3     | Automated dependency maintenance tooling                               |
| PO.4     | Dependency update acceptance criteria                                  |
| PS.1     | Protection of production resources during dependency review            |
| PW\.4    | Maintenance and evaluation of third-party software components          |
| RV.1     | Supports vulnerability identification when security alerts are enabled |
| RV.2     | Supports remediation through reviewed dependency updates               |

These mappings represent contributions toward SSDF Version 1.1 practices rather than complete compliance.

## **13. Conclusion**

Dependabot extends the SecureNotes security architecture beyond initial software development by establishing an automated mechanism for ongoing dependency maintenance.

Its integration with existing pull request validation, artifact assessment, and production deployment controls allows dependency changes to undergo the same review and security assessment processes as application changes.

The combination of automated update discovery, commit-pinned workflow actions, explicit acceptance criteria, and controlled production deployment provides a foundation for maintaining the software supply chain throughout the application lifecycle.

### **Technical references**

- [GitHub: Dependabot configuration reference](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference?utm_source=chatgpt.com)
- [GitHub: Dependabot version updates](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependabot-version-updates?utm_source=chatgpt.com)
- [GitHub: Dependabot and GitHub Actions](https://docs.github.com/en/code-security/reference/supply-chain-security/troubleshoot-dependabot/dependabot-on-actions?utm_source=chatgpt.com)
- [NIST SP 800-218: Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final?utm_source=chatgpt.com)
 