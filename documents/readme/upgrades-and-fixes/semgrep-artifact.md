# Semgrep Artifact Creation


Update `security.yml` to have this `semgrep` job: 

```yaml
  semgrep:
    runs-on: ubuntu-latest

    container:
      image: semgrep/semgrep

    steps:
      - name: Checkout repository
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1

      - name: Run Semgrep
        run: >
          semgrep
          --config auto
          --config .semgrep/custom-rules.yml
          --error
          --json-output=semgrep-report.json
          --sarif-output=semgrep-report.sarif
          .

      - name: Upload Semgrep reports
        if: always()
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9
        with:
          name: semgrep-report
          path: |
            semgrep-report.json
            semgrep-report.sarif
          retention-days: 30
          if-no-files-found: warn 
```

For extra security fun, update the job level permssions in the yaml above: 

```yaml   
    permissions:
      contents: read
      security-events: write
```

Add a step after the upload to send the SARIF to GitHub's Security Tab:

`git ls-remote --tags https://github.com/github/codeql-action | Select-String "v4\."`

```yaml
      - name: Publish findings to GitHub code scanning
        if: always()
        uses: github/codeql-action/upload-sarif@<pin to a commit SHA>
        with:
          sarif_file: semgrep-report.sarif
```          

And this happens if you forget to update the permssions: 

![Semgrep didn't have its permissions](../../images/semgrep-error-permissions.png)

Semgrep artifact from a successful run: 

![Semgrep artifact](../../images/semgrep-artifact.png)

