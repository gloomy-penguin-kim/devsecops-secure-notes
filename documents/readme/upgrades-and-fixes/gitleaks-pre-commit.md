# Resolved 

## Gitleaks and me - a `secret-scan` adventure of integration 

Two issues found: 

![Two Gitleaks Issues Found](../../images/gitleaks-two.png)

And they are false positives because it was just a very temporary one time use key that is generated each deployment. 

A `.gitleaksignore` was created for history to ignore the file and the file was removed: 

```text
# False positive: GPG_KEY is the public signing-key fingerprint of the Python
# release manager, inherited from the official python:3.13-slim base image and
# captured in a saved Trivy report. Not a credential. Triaged 2026-12-13.
28ade2e62e65a3c5adede1a8529ce983afeb403a:documents/trivy-patched-2026-12-04.json:generic-api-key:65
28ade2e62e65a3c5adede1a8529ce983afeb403a:documents/trivy-patched-2026-12-04.json:generic-api-key:179
```

No Gitleaks issues!

![Two Gitleaks Issues Solved](../../images/gitleaks-two-solved.png)


A `pre-commit` file has also been added to scan the repo each time it is committed:

```yaml
repos:
  - repo: https://github.com/gitleaks/gitleaks
    rev: v4.7.0  
    hooks:
      - id: gitleaks
```

And since we are here, let's add some more things to the `pre-commit` task list: 

```yaml
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v5.0.0   # placeholder; autoupdate sets the real one
    hooks:
      - id: check-yaml             
      - id: check-json             
      - id: detect-private-key     
      - id: check-merge-conflict
      - id: check-added-large-files
        args: ["--maxkb=2000"]     

  - repo: https://github.com/hadolint/hadolint
    rev: v2.12.0  # placeholder
    hooks:
      - id: hadolint-docker        
```

And the results from `pre-commit run --all-files`:

![pre-commit run --all-files](../../images/pre-commit.png)

Add these checks into the pipe line too!

```yaml
  secrets-scan:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository (full history)
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          fetch-depth: 0
          persist-credentials: false

      - name: Scan git history for secrets with Gitleaks
        run: |
          docker run --rm \
            -v "${GITHUB_WORKSPACE}:/repo" \
            ghcr.io/gitleaks/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f \
            git /repo \
            --redact \
            --exit-code 1 \
            --report-format json \
            --report-path /repo/gitleaks-report.json

      - name: Upload Gitleaks report
        if: always()
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
        with:
          name: gitleaks-report
          path: gitleaks-report.json
          retention-days: 30
          if-no-files-found: warn  
```          

Update `security.yml` to include this in the `security-gate` job:

```yaml
  security-gate:
    if: ${{ always() && github.event_name != 'push' }} 
    needs:
      - secrets-scan
      - pytest 
      - semgrep
      - sca
      - iac-policy
      - container-check
      - dast
    runs-on: ubuntu-latest
    steps:
      - name: Verify security checks
        env:
          RESULTS: ${{ toJSON(needs) }}
        run: |
          echo "$RESULTS" |
            jq -e 'all(.[]; .result == "success")'
```

Successful run on GitHub as part of `security.yml`: 

![GitHub Successful Run of secrets-scan](../../images/github-secrets-scan.png)

### Add a test 

Created a fake token: 

![fake token file](../../images/secrets-scan-bad-token.png)

Push the code to see if the security gate fails:

![GitHub workflow failure](../../images/github-secrets-scan-summary.png)

Details of the failure: 

![GitHub workflow failure details - secrets-scan](../../images/github-secrets-scan-details.png)

The GitHub Workflow artifact: 

![GitHub Workflow Artifact for secrets-scan](../../images/runtime-detection//github-workflow-artifact.png)

And look what else caught the fake secret for us!  Semgrep

![GitHub workflow failure details - semgrep](../../images/github-secrets-scan-semgrep.png)

Back to all green again!

![GitHub workflow - all green again](../../images/github-secrets-scan-green-again.png)

