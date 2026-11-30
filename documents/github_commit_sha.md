### GitHub full commit SHA  

#### Weekly checks in `dependabot.ymal`
```yaml
- package-ecosystem: "github-actions"
  directory: "/"
  schedule:
    interval: "weekly"
```

#### Security and Mutablity of GitHub Action Commit Types 
|Reference|Mutable?|Security|
|---------|--------|--------|
|@main|Yes|Poor|
|@v4|Yes|Better|
|@v4.2.2|Yes|Better|
|@\<full commit SHA\>|No|Preferred|

#### A Function to Help 
```bash
function Get-ActionSHA {
    param(
        [string]$Action,
        [string]$Version
    )

    $refs = git ls-remote "https://github.com/$Action.git" `
        "refs/tags/$Version" "refs/tags/$Version^{}"

    if (-not $refs) {
        Write-Warning "Version not found."
        return
    }

    $sha = ($refs | Select-Object -Last 1) -split '\s+'

    Write-Output "uses: $Action@$($sha[0]) # $Version"
}
```

#### How to use the function 
```bash
Get-ActionSHA actions/checkout v4.2.2
Get-ActionSHA actions/setup-python v5.6.0
Get-ActionSHA hashicorp/setup-terraform v3
Get-ActionSHA open-policy-agent/setup-opa v2
```