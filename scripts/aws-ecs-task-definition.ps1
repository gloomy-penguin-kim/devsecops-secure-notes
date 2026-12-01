
# Read the currently registered SecureNotes task definition.
$result = aws ecs describe-task-definition `
    --task-definition securenotes-prod `
    --region us-east-1 `
    --profile securenotes-admin `
    --output json | ConvertFrom-Json

if ($LASTEXITCODE -ne 0 -or !$result) {
    throw "Unable to retrieve ECS task definition"
}

# AWS returns extra read-only metadata, such as revision,
# status, and registration timestamps.
#
# Keep only fields accepted when registering a task definition.

$allowedFields = @(
    "family",
    "taskRoleArn",
    "executionRoleArn",
    "networkMode",
    "containerDefinitions",
    "volumes",
    "placementConstraints",
    "requiresCompatibilities",
    "cpu",
    "memory",
    "runtimePlatform",
    "ephemeralStorage"
)

$task = [ordered]@{}

foreach ($field in $allowedFields) {
    $property = $result.taskDefinition.PSObject.Properties[$field]

    if ($null -ne $property -and $null -ne $property.Value) {
        $task[$field] = $property.Value
    }
}

# Save as UTF-8 JSON without a byte-order mark.
$path = Join-Path (Get-Location).Path "infrastructure/aws/ecs-task-definition.json"
$json = $task | ConvertTo-Json -Depth 100

[System.IO.File]::WriteAllText(
    $path,
    $json,
    [System.Text.UTF8Encoding]::new($false)
)

Write-Host "Task definition exported successfully."
