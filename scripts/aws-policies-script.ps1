
New-Item -ItemType Directory -Force infrastructure/aws | Out-Null

$policies = @(
    @{
        Role = "github-actions-deploy"
        Name = "SecureNotesECRPublish"
        File = "securenotes-ecr-policy.json"
    },
    @{
        Role = "securenotes-ecs-execution-role"
        Name = "SecureNotesProductionParameters"
        File = "securenotes-ecs-ssm-policy.json"
    }
)

foreach ($policy in $policies) {
    $result = aws iam get-role-policy `
        --role-name $policy.Role `
        --policy-name $policy.Name `
        --profile securenotes-admin `
        --output json

    if ($LASTEXITCODE -ne 0) {
        throw "Failed to retrieve $($policy.Name)"
    }

    # Extract only PolicyDocument, not the AWS response wrapper.
    $document = ($result | ConvertFrom-Json).PolicyDocument

    $path = Join-Path "infrastructure/aws" $policy.File
    $json = $document | ConvertTo-Json -Depth 30

    [System.IO.File]::WriteAllText(
        (Join-Path (Get-Location).Path $path),
        $json,
        (New-Object System.Text.UTF8Encoding($false))
    )

    Write-Host "Saved $path"
}
