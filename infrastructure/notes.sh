# cd infrastructure

terraform init "-lockfile=readonly"
terraform validate

checkov -d . --framework terraform --compact

opa check policy.rego

terraform plan "-out=tfplan.binary"

terraform show -json tfplan.binary |
    Set-Content -Encoding utf8 tfplan.json

opa eval --fail-defined `
    --data policy.rego `
    --input tfplan.json `
    "data.main.deny[_]" `
    --format pretty

$LASTEXITCODE