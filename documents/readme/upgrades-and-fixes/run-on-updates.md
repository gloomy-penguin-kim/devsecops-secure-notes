# Updates to workflows run on

`container.yml` is modified from running every push to main, as seen below: 

```yaml
  push:
    branches: [main]
```    

Now, it will not run for pushes that involve the `documents/` directory, .md files, or other things that do not require an actual deployment when the `main` branch is updated. 

```yaml
on:
  push:
    branches: [main]
    paths-ignore:
      - 'documents/**'
      - '**/*.md'
      - '.pre-commit-config.yaml'
      - '.gitleaksignore'
  workflow_dispatch:
```