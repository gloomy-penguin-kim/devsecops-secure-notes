## AWS Deployment

### Create User Account with IAM Identity Center

![Enable Identity Center $$$](images/aws_deployment/03_enable_identity_center.png)

Costs money!!! 

![This thing costs money](images/aws_deployment/04_paid_account.png)

Using the panel to the left, set up a user with whatever information you want or need. 

![IAM Identity Center Board for Dec 2026](images/aws_deployment/05_identity_center_board.png)

Yay!  Account creation.  Have the user check their email and follow the instructions to set up MFA on the account.  AWS likes security.

![Yay!  Account creation.](images/aws_deployment/06_setup_account.png)

Create a permissions set for Administrator Access

![Create a Permission Set](images/aws_deployment/07_create_permission_set.png)

Security feature: session durration limit set to 4 hours 

![Session Durration Limit of 4 Hours](images/aws_deployment/08_session_durration_limit.png)

Assign your user to the permission set 

![Assign users or groups to Permission sets](images/aws_deployment/09_aws_accounts_assign.png)

Verification that it did work to associate the permission set `AdministratorAccess` to my user `gloomypenguin`.

![](images/aws_deployment/10_administrator_access_permission_set.png)

AWS CLI Login: this will open up a broswer so you can start your session by using the MFA with the account.  

`aws configure sso --profile securenotes-admin`

![aws cli session login](images/aws_deployment/12_cli_login.png)
 
 `aws sts get-caller-identity --profile securenotes-admin`

![aws cli session login](images/aws_deployment/13_verify_cli_login.png)

---

### Get a baseline

```bash
aws --version
aws configure list-profiles 
aws sts get-caller-identity
aws sts get-caller-identity --profile securenotes-admin
aws configure get region
```
![settings](images/aws_deployment/01_settings.png)

```bash
aws ecs list-clusters --region us-east-1

aws ecr describe-repositories --region us-east-1 `
  --query "repositories[].repositoryName"

aws logs describe-log-groups --region us-east-1 `
  --query "logGroups[].logGroupName"
```
![settings](images/aws_deployment/02_settings.png)

--- 

### Create the AWS ECR reposityory

`$env:AWS_PROFILE = "securenotes-admin"`

```bash
aws ecr create-repository `
  --repository-name securenotes `
  --region us-east-1 `
  --image-tag-mutability IMMUTABLE `
  --encryption-configuration encryptionType=AES256
```

![ecr create repository](images/aws_deployment/14_aws-ecr_create_repository.png)

to Verify: 

```bash
aws ecr describe-repositories `
  --repository-names securenotes `
  --region us-east-1
```

--- 

### Deactivate the AWS Root Key for Security 

In your AWS console in the browser, click on your account username in teh upper righthand corner and click on Security Credentials.  Scroll down to "Access Keys" and deactivate your root key so that you will be using an AdministratorAcesss user instead.  Don't do this if anyone else is using it.  No one else is using my root key access for anything and I will eventually delete it.  

Verify it all works still from your terminal: 

```bash
$env:AWS_PROFILE = "securenotes-admin"

aws sts get-caller-identity

aws ecr describe-repositories `
  --repository-names securenotes `
  --region us-east-1
```

### Logging in again

`aws sso login --profile securenotes-admin`

`aws sts get-caller-identity --profile securenotes-admin`

![AWS SSO Login](images/aws_deployment/22_sso_login.png)

---

### Create an ECS Cluster 

We use Elastic Container Registry (ECR) to store verified container images, Elastic Container Service (ECS) to orchestrate their deployment, and Fargate (serverless container computing) to run them without managing the underlying servers.

|Term|Meaning|SecureNotes example
|--|--|--|
|Cluster|Logical home for running containers|securenotes-cluster
|Task definition|Instructions for running containers|Image, CPU, RAM, environment, logs
|Task|A running instance of a task definition|One running SecureNotes container
|Service|Maintains a desired number of tasks|Keep one SecureNotes task running

![Diagram of GitHub to ECR to ECS to Fargate Task](images/aws_deployment/15_diagram.png)
 
```bash
(.venv) DevSecOps\secure-notes> aws ecs create-cluster `
>>   --cluster-name securenotes-cluster `
>>   --region us-east-1
>>   --profile securenotes-admin 
{                                                                                                                           
    "cluster": {
        "clusterArn": "arn:aws:ecs:us-east-1:973750561741:cluster/securenotes-cluster",
        "clusterName": "securenotes-cluster",
        "status": "ACTIVE",
        "registeredContainerInstancesCount": 0,
        "runningTasksCount": 0,
        "pendingTasksCount": 0,
        "activeServicesCount": 0,
        "statistics": [],
        "tags": [],
        "settings": [
            {
                "name": "containerInsights",
                "value": "disabled"
            }
        ],
        "capacityProviders": [],
        "defaultCapacityProviderStrategy": []
    }
}
```
And to verity the cluster: 
```bash
(.venv) DevSecOps\secure-notes> aws ecs describe-clusters `
>>   --clusters securenotes-cluster `
>>   --region us-east-1 `
>>   --query "clusters[].{Name:clusterName,Status:status,RunningTasks:runningTasksCount}"
[                                                                                                                           
    {
        "Name": "securenotes-cluster",
        "Status": "ACTIVE",
        "RunningTasks": 0
    }
]   
```

### Create the CloudWatch log group 

```bash
aws logs create-log-group `
  --log-group-name "/ecs/securenotes" `
  --region us-east-1 `
  --profile securenotes-admin

aws logs put-retention-policy `
  --log-group-name "/ecs/securenotes" `
  --retention-in-days 7 `
  --region us-east-1 `
  --profile securenotes-admin
```

### Create the ECS execution role 

create `ecs-tasks-trust-policy.json` as follows: 

```bash 
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "ecs-tasks.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
} 
```

Create the role: 

```bash
aws iam create-role `
  --role-name securenotes-ecs-execution-role `
  --assume-role-policy-document file://ecs-tasks-trust-policy.json `
  --profile securenotes-admin
```

Attach the AWS-managed execution policy: 

```bash
aws iam attach-role-policy `
  --role-name securenotes-ecs-execution-role `
  --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy `
  --profile securenotes-admin
```

Verify: 

```bash
(.venv) DevSecOps\secure-notes> aws logs describe-log-groups `
>>   --log-group-name-prefix "/ecs/securenotes" `
>>   --region us-east-1 `
>>   --profile securenotes-admin
{                                                                                                                           
    "logGroups": [
        {
            "logGroupName": "/ecs/securenotes",
            "creationTime": 1796093501298,
            "retentionInDays": 7,
            "metricFilterCount": 0,
            "arn": "arn:aws:logs:us-east-1:973750561741:log-group:/ecs/securenotes:*",
            "storedBytes": 0,
            "logGroupClass": "STANDARD",
            "logGroupArn": "arn:aws:logs:us-east-1:973750561741:log-group:/ecs/securenotes",
            "deletionProtectionEnabled": false,
            "bearerTokenAuthenticationEnabled": false
        }
    ]
}
 
(.venv) DevSecOps\secure-notes> aws iam list-attached-role-policies `
>>   --role-name securenotes-ecs-execution-role `
>>   --profile securenotes-admin
{                                                                                                                           
    "AttachedPolicies": [
        {
            "PolicyName": "AmazonECSTaskExecutionRolePolicy",
            "PolicyArn": "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
        }
    ]
} 
```

### Check GitHub Deployment Role 

```bash
aws iam list-roles `
  --query "Roles[?contains(RoleName, 'github-actions')].[RoleName,Arn]" `
  --output table `
  --profile securenotes-admin
```

![GitHub Development Role](images/aws_deployment/16_github_development_role.png)

Role info:  

```bash
aws iam get-role `
  --role-name github-actions-deploy `
  --profile securenotes-admin `
  --query "Role.{Name:RoleName,TrustPolicy:AssumeRolePolicyDocument,LastUsed:RoleLastUsed}"
```

![GitHub Role Info](images/aws_deployment/17_role_info.png)

Attached Role Policies: 

```bash
aws iam list-attached-role-policies `
  --role-name github-actions-deploy `
  --profile securenotes-admin
```

![GitHub Role Attached Polcies](images/aws_deployment/18_role_policies.png)

Role Policies: 
```bash
aws iam list-role-policies `
  --role-name github-actions-deploy `
  --profile securenotes-admin
```

![GitHub Role Policies](images/aws_deployment/20_role_policies_none.png)

--- 

### Create a least-privilege ECR polciy 

Create `securenotes-ecr-policy.json` as follows: 

```powershell  
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ECRAuthentication",
      "Effect": "Allow",
      "Action": "ecr:GetAuthorizationToken",
      "Resource": "*"
    },
    {
      "Sid": "PublishSecureNotesImages",
      "Effect": "Allow",
      "Action": [
        "ecr:BatchCheckLayerAvailability",
        "ecr:InitiateLayerUpload",
        "ecr:UploadLayerPart",
        "ecr:CompleteLayerUpload",
        "ecr:PutImage",
        "ecr:BatchGetImage",
        "ecr:GetDownloadUrlForLayer",
        "ecr:DescribeImages"
      ],
      "Resource": "arn:aws:ecr:us-east-1:973750561741:repository/securenotes"
    }
  ]
} 
```

Attach the policy inline: 

```powershell
aws iam put-role-policy `
  --role-name github-actions-deploy `
  --policy-name SecureNotesECRPublish `
  --policy-document "file:///securenotes-ecr-policy.json" `
  --profile securenotes-admin
```

Verify your policy: 

```powershell
aws iam get-role-policy `
  --role-name github-actions-deploy `
  --policy-name SecureNotesECRPublish `
  --profile securenotes-admin
```

![ECR Role Policy](images/aws_deployment/21_ecr_policy.png)

--- 

### Update the Workflow Pipeline `container.yml`: Connect GitHub Actions to ECR 

We're going to replace that placeholder with a real GHCR --> Amazon ECR publishing job, while keeping these protections:
- Publishing runs only after both upstream jobs succeed.
- Only runs from main, not manually triggered development branches.
- Uses the verified GHCR image digest, not a mutable tag.
- Authenticates to AWS using GitHub OIDC, without storing AWS keys.

#### New Deploy Step in `container.yml` to replace the placeholder 

```yaml
 
  # ============================================================
  # JOB 3: PUBLISH VERIFIED IMAGE TO AWS ECR
  # ============================================================

  deploy:
    needs: [build-sign-attest, verify]
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest

    permissions:
      contents: read
      packages: read
      id-token: write

    env:
      AWS_REGION: us-east-1
      ECR_REPOSITORY: securenotes
      GHCR_IMAGE: ${{ needs.build-sign-attest.outputs.image-repo }}@${{ needs.build-sign-attest.outputs.digest }}

    steps:
      - name: Authenticate to GHCR
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          printf '%s' "$GH_TOKEN" |
            docker login ghcr.io \
              -u "${{ github.actor }}" \
              --password-stdin

      - name: Pull verified GHCR image
        run: docker pull "$GHCR_IMAGE"

      - name: Configure AWS credentials using OIDC
        uses: aws-actions/configure-aws-credentials@a7f813323b74cca5ad725a7438839cc3654d731d
        with:
          role-to-assume: arn:aws:iam::973750561741:role/github-actions-deploy
          aws-region: us-east-1

      - name: Authenticate to Amazon ECR
        id: ecr-login
        uses: aws-actions/amazon-ecr-login@7290e214a610b32bc0eef81748948b6d466a8783

      - name: Publish image to ECR
        shell: bash
        run: |
          set -euo pipefail

          ECR_IMAGE="${{ steps.ecr-login.outputs.registry }}/${ECR_REPOSITORY}:${GITHUB_SHA}"

          if aws ecr describe-images \
            --repository-name "$ECR_REPOSITORY" \
            --image-ids "imageTag=${GITHUB_SHA}" \
            --region "$AWS_REGION" >/dev/null 2>&1; then

            echo "Image already exists in ECR. Skipping push."

          else
            docker tag "$GHCR_IMAGE" "$ECR_IMAGE"
            docker push "$ECR_IMAGE"
          fi

          ECR_DIGEST=$(aws ecr describe-images \
            --repository-name "$ECR_REPOSITORY" \
            --image-ids "imageTag=${GITHUB_SHA}" \
            --query 'imageDetails[0].imageDigest' \
            --output text)

          echo "Published image: $ECR_IMAGE"
          echo "ECR digest: $ECR_DIGEST"

          {
            echo "### AWS ECR Publication"
            echo ""
            echo "Verified GHCR source: \`$GHCR_IMAGE\`"
            echo ""
            echo "ECR image: \`$ECR_IMAGE\`"
            echo ""
            echo "ECR digest: \`$ECR_DIGEST\`"
          } >> "$GITHUB_STEP_SUMMARY"

```
--- 

### In the App: Dev and Production Environments 

Near the beginning of create_app() this logic is introduced: 

```python
def create_app(test_config=None): 
    environment = os.getenv("APP_ENV", "production")

    if environment not in {"development", "testing", "production"}:
        raise ValueError(f"Unknown APP_ENV: {environment}")

    app = Flask(__name__)


    # With Docker's --tmpfs /tmp, it's still stored in memory
    # and disappears when the container stops.
    app.config.update(
        APP_ENV=environment,
        SQLALCHEMY_DATABASE_URI=os.getenv(
            "DATABASE_URL",
            "sqlite:////tmp/securenotes-dev.db"
            if environment == "development"
            else None
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY"),
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=30)
    )

    if test_config:
        app.config.update(test_config)

    if not app.config["SQLALCHEMY_DATABASE_URI"]:
        raise RuntimeError("DATABASE_URL is required")

    if not app.config["JWT_SECRET_KEY"]:
        raise RuntimeError("JWT_SECRET_KEY is required")
```

**TODO:** One extra protection I'd eventually add is a startup assertion preventing a production container from using SQLite, even if someone accidentally supplies the wrong DATABASE_URL.

**TODO**: `flask seed-dev` with data for the in memory database, SQLite3

---

### The Python Dotenv files 

#### Development Environment: `securenotes/dev/.env`

```powershell
APP_ENV=development
DATABASE_URL=sqlite:////tmp/securenotes-dev.db
JWT_SECRET_KEY=<your-unique-development-secret>
```

#### Production Environment: `securenotes/prod/.env`

A new JWT secret fpr the production environment is formed this way:

```powershell
$bytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
$rng.Dispose()
$jwtSecret = [System.BitConverter]::ToString($bytes).Replace("-", "").ToLowerInvariant()
Set-Clipboard -Value $jwtSecret
```
```powershell
APP_ENV=production
DATABASE_URL=<your-prod-db-connection-string>
JWT_SECRET_KEY=<your-unique-production-secret>
```
---

### Permissions in GitHubCR to AWS ECR:

- There are two different IAM policies involved:

  - **Trust policy**: Who is allowed to assume this role?

    In your case, GitHub Actions running from the authorized SecureNotes repository and main branch.

  - **Permissions policy**: What can the assumed role do?

    In your case, publish and inspect images in the securenotes ECR repository, plus the S3 read access you decided to retain.

- So `gloomypenguin` is my administrative identity. I used it to create and configure the role. But GitHub Actions authenticates independently, using the role's temporary credentials rather than impersonating me.

--- 

### Now the stored secrets need to be stored in AWS

[AWS Paremeter store in `us-east-1`](https://us-east-1.console.aws.amazon.com/systems-manager/parameters?region=us-east-1)

![AWS Parameter Store](images/aws_deployment/23_aws_parameter_store.png)

Although this is recommending AWS Secrets Manager, it does cost money and this is not a real application that needs to pay $0.40 (ChatGPT estimation) per secret.  

![SecureString Parameter Type](images/aws_deployment/24_aws_seecure_string.png)

Verify they both exist from AWS CLI on the computer: 

![Verify SecureString Params Existence](images/aws_deployment/25_verify_both_params_exist.png)

Give ECS permission to read them in `securenotes-ecs-ssm-policy.json`

```json  
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadSecureNotesProductionParameters",
      "Effect": "Allow",
      "Action": "ssm:GetParameters",
      "Resource": [
        "arn:aws:ssm:us-east-1:973750561741:parameter/securenotes/prod/DATABASE_URL",
        "arn:aws:ssm:us-east-1:973750561741:parameter/securenotes/prod/JWT_SECRET_KEY"
      ]
    }
  ]
} 
```
Attach that policy to your ECS task execution role: 

```powershell
aws iam put-role-policy `
  --role-name securenotes-ecs-execution-role `
  --policy-name SecureNotesProductionParameters `
  --policy-document "file://$env:TEMP\securenotes-ecs-ssm-policy.json" `
  --profile securenotes-admin
```

Verify the policy allows AWS CLI to access both SecretString parameters: 

```powershell 
aws iam get-role-policy `
  --role-name securenotes-ecs-execution-role `
  --policy-name SecureNotesProductionParameters `
  --profile securenotes-admin
```

![Verify both params can be accessed in AWS](images/aws_deployment/26_verify_both_params_exist_in_aws.png)

---

## Milestone: Create the ECS **Fargate** task definition

An **ECS cluster** is where we organize the application. A **task definition** is the blueprint telling AWS exactly how to run it.

The SecureNotes blueprint will specify:
|Setting|Configuration
|--|--|
|Container|Your verified SecureNotes image in ECR
|CPU|0.25 vCPU
|Memory|512 MB
|Application port|5000
|Database|Production Neon connection from Parameter Store
|JWT key|Production secret from Parameter Store
|Logging|CloudWatch /ecs/securenotes
|Execution role|securenotes-ecs-execution-role

**Registering a Fargate task definition does not start a container or incur Fargate compute charges.** 

Create `ecs-task-definition.json` as follows: 

```json
{
  "family": "securenotes-prod",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "256",
  "memory": "512",
  "executionRoleArn": "arn:aws:iam::973750561741:role/securenotes-ecs-execution-role",
  "runtimePlatform": {
    "operatingSystemFamily": "LINUX",
    "cpuArchitecture": "X86_64"
  },
  "containerDefinitions": [
    {
      "name": "securenotes",
      "image": "973750561741.dkr.ecr.us-east-1.amazonaws.com/securenotes@sha256:225a6e27905935cbb586f4110cbe70a4214c52d0bff8bdada839c305c12cd267",
      "essential": true,
      "portMappings": [
        {
          "containerPort": 5000,
          "protocol": "tcp"
        }
      ],
      "secrets": [
        {
          "name": "DATABASE_URL",
          "valueFrom": "arn:aws:ssm:us-east-1:973750561741:parameter/securenotes/prod/DATABASE_URL"
        },
        {
          "name": "JWT_SECRET_KEY",
          "valueFrom": "arn:aws:ssm:us-east-1:973750561741:parameter/securenotes/prod/JWT_SECRET_KEY"
        }
      ],
      "environment": [
        {
          "name": "APP_ENV",
          "value": "production"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/securenotes",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "ecs"
        }
      },
      "linuxParameters": {
        "capabilities": {
          "drop": ["ALL"]
        },
        "initProcessEnabled": true
      }
    }
  ]
}
```

Register the **Fargate** task definition:

```powershell
aws ecs register-task-definition `
  --cli-input-json file://ecs-task-definition.json `
  --region us-east-1 `
  --profile securenotes-admin `
  --query "taskDefinition.{Family:family,Revision:revision,Status:status,Arn:taskDefinitionArn}" `
  --output table
```

Verify the **Fargate** task definition was created correctly: 

```powershell
aws ecs describe-task-definition `
  --task-definition securenotes-prod `
  --region us-east-1 `
  --profile securenotes-admin `
  --query "taskDefinition.{Family:family,CPU:cpu,Memory:memory,Image:containerDefinitions[0].image}" `
  --output table
```

Expected output from the **Fargate** task definition creation and verification: 

![Register the task definition](images/aws_deployment/27_registering_the_task_definition.png)

### Goal: a temporary **Fargate** task, without a load balancer or NAT Gateway

#### Registered **ECS** **Fargate** task definition `securenotes-prod:1` with 0.25 vCPU, 512 MB memory, and an _immutable ECR image digest_.

Default VPC and subnets ec2 query: 

```powershell
aws ec2 describe-vpcs `
  --filters "Name=isDefault,Values=true" `
  --query "Vpcs[].{VpcId:VpcId,Cidr:CidrBlock}" `
  --region us-east-1 `
  --profile securenotes-admin `
  --output table

aws ec2 describe-subnets `
  --filters "Name=default-for-az,Values=true" `
  --query "Subnets[].{SubnetId:SubnetId,AZ:AvailabilityZone,AvailableIPs:AvailableIpAddressCount}" `
  --region us-east-1 `
  --profile securenotes-admin `
  --output table
```

Expected output from those commands: 

![Default VPC and Subnets](images/aws_deployment/28_default_vpc_and_subnets.png)

#### Create a dedicated security group for SecureNotes

```powershell 
aws ec2 create-security-group `
  --group-name securenotes-prod-sg `
  --description "SecureNotes production Fargate tasks" `
  --vpc-id vpc-041f42a5cf74affd3 `
  --region us-east-1 `
  --profile securenotes-admin
```

The group ID is in the output of the previous command but if you forget that you can use: 

```powershell
aws ec2 describe-security-groups `
  --filters "Name=group-name,Values=securenotes-prod-sg" `
  --query "SecurityGroups[].GroupId" `
  --region us-east-1 `
  --profile securenotes-admin `
  --output text
```

Use the `sg-GROUP-ID` from the previous command and verify it is correct: 

```powershell
aws ec2 describe-security-groups `
  --group-ids sg-GROUP-ID `
  --region us-east-1 `
  --profile securenotes-admin `
  --query "SecurityGroups[].{Name:GroupName,Inbound:IpPermissions,Outbound:IpPermissionsEgress}" `
  --output json
```

The important distinction is that outbound access doesn't mean the application is publicly accessible. The security group won't accept unsolicited incoming connections.

```json
[                                                                    
    {
        "Name": "securenotes-prod-sg",
        "Inbound": [],
        "Outbound": [
            {
                "IpProtocol": "-1",
                "UserIdGroupPairs": [],
                "IpRanges": [
                    {
                        "CidrIp": "0.0.0.0/0"
                    }
                ],
                "Ipv6Ranges": [],
                "PrefixListIds": []
            }
        ]
    }
]
```

Verify the VPC subnet has internet access beforealugning **Fargate**:

```powershell
aws ec2 describe-route-tables `
  --filters "Name=vpc-id,Values=vpc-041f42a5cf74affd3" `
  --region us-east-1 `
  --profile securenotes-admin `
  --query "RouteTables[].{Table:RouteTableId,Routes:Routes[].{Destination:DestinationCidrBlock,Gateway:GatewayId,State:State},Associations:Associations[].{Subnet:SubnetId,Main:Main}}" `
  --output json
```

This gives us the network route needed for **Fargate** to reach **ECR**, **Parameter Store**, **CloudWatch**, and the **Neon** database when it is assigned the task a public IP. 

`172.31.0.0/16 → local` is our internal VPC communication.  
`0.0.0.0/0 → igw-03424fe8a451261ed` is internet bound IPv4 traffic.  

```json
[ 
    {
        "Table": "rtb-0463a6af52737688f",
        "Routes": [
            {
                "Destination": "172.31.0.0/16",
                "Gateway": "local",
                "State": "active"
            },
            {
                "Destination": "0.0.0.0/0",
                "Gateway": "igw-03424fe8a451261ed",
                "State": "active"
            }
        ],
        "Associations": [
            {
                "Subnet": null,
                "Main": true
            }
        ]
    }
]
```

###  Ready for the first real deployment 

#### Launch SecureNotes on **Fargate** 

```powershell
aws ecs run-task `
  --cluster securenotes-cluster `
  --task-definition securenotes-prod:1 `
  --launch-type FARGATE `
  --count 1 `
  --network-configuration "awsvpcConfiguration={subnets=[subnet-082b85fc3815f1c26],securityGroups=[sg-03203c908750a9940],assignPublicIp=ENABLED}" `
  --region us-east-1 `
  --profile securenotes-admin `
  --query "{Tasks:tasks[].{Arn:taskArn,Status:lastStatus},Failures:failures}" `
  --output json
```

The output from the launch: 

```json
{       
    "Tasks": [
        {
            "Arn": "arn:aws:ecs:us-east-1:973750561741:task/securenotes-cluster/904b78b3b82e41cd8bb2d7d4295f7cfd",
            "Status": "PROVISIONING"
        }
    ],
    "Failures": []
}
```

Check your **CloudWatch** logs to see that it worked:

```powershell
aws logs tail "/ecs/securenotes" `
  --since 15m `
  --region us-east-1 `
  --profile securenotes-admin
```

![Fargate Deployment Logs](images/aws_deployment/29_fargate_deployment_logs.png)
 

Fargate costs money so let's stop it after testing, get `TASK_ARN` ID from this command:  

```powershell
aws ecs list-tasks `
  --cluster securenotes-cluster `
  --desired-status RUNNING `
  --region us-east-1 `
  --profile securenotes-admin
```

And use it with this command to stop the Fargate instance: 

```powershell 
aws ecs stop-task `
  --cluster securenotes-cluster `
  --task "TASK-ARN" `
  --reason "Completed initial deployment test" `
  --region us-east-1 `
  --profile securenotes-admin
```

---

### CloudWAatch failed-login detection 

My application creates logs that currently have similiar fields to: 

```json
{
  "event": "auth.login_failed",
  "reason": "invalid_credentials",
  "service": "securenotes"
}
```

This format will be used so it can look for logs that have a field called `event` that look for `auth.login_failed` as the value.  

```powershell
`aws logs put-metric-filter `
  --log-group-name "/ecs/securenotes" `
  --filter-name "SecureNotesFailedLogins" `
  --filter-pattern '{ $.event = \"auth.login_failed\" }' `
  --metric-transformations `
    "metricName=FailedLogins,metricNamespace=SecureNotes/Security,metricValue=1" `
  --region us-east-1 `
  --profile securenotes-admin
```

Verify the setup was done correctly: 

```powershell
aws logs describe-metric-filters `
  --log-group-name "/ecs/securenotes" `
  --region us-east-1 `
  --profile securenotes-admin `
  --query "metricFilters[].{Name:filterName,Pattern:filterPattern}" `
  --output table
```  
Output from the command: 

![Verify the CloudWatch Detection setup](images/aws_deployment/30_verify_cloudwatch_detection.png)

#### A **CloudWatch** alarm 

I'll trigger an alarm when at least one failed login occurs within a five-minute period.

- `--treat-missing-data notBreaching` means missing data won't trigger an alarm
- `--no-actions-enabled` means the alarm can enter the `ALARM` state, but won't send notifications or invoke other actions yet.

```powershell
aws cloudwatch put-metric-alarm `
  --alarm-name "SecureNotes-Failed-Login-Detected" `
  --alarm-description "Detect failed SecureNotes authentication events from ECS logs" `
  --namespace "SecureNotes/Security" `
  --metric-name "FailedLogins" `
  --statistic Sum `
  --period 300 `
  --evaluation-periods 1 `
  --threshold 1 `
  --comparison-operator GreaterThanOrEqualToThreshold `
  --treat-missing-data notBreaching `
  --no-actions-enabled `
  --region us-east-1 `
  --profile securenotes-admin
```

And verify that was done correctly: 

```powershell
aws cloudwatch describe-alarms `
  --alarm-names "SecureNotes-Failed-Login-Detected" `
  --region us-east-1 `
  --profile securenotes-admin `
  --query "MetricAlarms[].{Name:AlarmName,State:StateValue,Threshold:Threshold}" `
  --output table
```
![Verify CloudWatch Alarm](images/aws_deployment/31_verify_cloudwatch_alarm.png)

#### Testing the CloudWatch Alarm with ChatGPT6

This is meant to generate a genuine failed-login event from SecureNotes without exposing port 5000 to the internet.  Instead of launching Gunicorn normally, we'll temporarily override the container's startup command.  he test will use Flask's own test client to submit three invalid login requests. This exercises the real `/login` route, but doesn't require an open network port or a database query.

Run in Powershell to have a failed login occur 3 times in a row: 

```powershell
$python = @'
from app import create_app

app = create_app()
client = app.test_client()

for i in range(3):
    response = client.post(
        "/login",
        json={"username": 123, "password": "invalid"}
    )
    print(f"Test {i + 1}: HTTP {response.status_code}")
    assert response.status_code == 401

print("Security detection test complete")
'@

$overrides = @{
    containerOverrides = @(
        @{
            name = "securenotes"
            command = @("python", "-c", $python)
        }
    )
}

$overridePath = Join-Path $env:TEMP "securenotes-detection-test.json"

$overrides |
  ConvertTo-Json -Depth 10 |
  Set-Content -Path $overridePath -Encoding ascii
```

Run the temporary **Fargate** test task:

```powershell
aws ecs run-task `
  --cluster securenotes-cluster `
  --task-definition securenotes-prod:1 `
  --launch-type FARGATE `
  --count 1 `
  --network-configuration "awsvpcConfiguration={subnets=[subnet-082b85fc3815f1c26],securityGroups=[sg-03203c908750a9940],assignPublicIp=ENABLED}" `
  --overrides "file://$overridePath" `
  --region us-east-1 `
  --profile securenotes-admin `
  --query "{Tasks:tasks[].{Arn:taskArn,Status:lastStatus},Failures:failures}" `
  --output json
```

**CloudWatch** logs:

```powershell
aws logs tail "/ecs/securenotes" `
  --since 15m `
  --region us-east-1 `
  --profile securenotes-admin
```

Output of the previous two commands: 

![Temporary Fargate Task w/ CloudWatch Alarm Logs](images/aws_deployment/32_temporary_fargate_cloudwatch_alarm.png)

Inspect the alarm:

```powershell
aws cloudwatch describe-alarms `
  --alarm-names "SecureNotes-Failed-Login-Detected" `
  --region us-east-1 `
  --profile securenotes-admin `
  --query "MetricAlarms[].{Name:AlarmName,State:StateValue,Reason:StateReason}" `
  --output table
```

Screenshot of the alarm description output: 

![CloudWatch Alarm Inspection](images/aws_deployment/33_cloudwatch_alarm_inspection.png)

The task should terminate automatically after the Python command finishes but confirm there are no running **Fargate** tasks: 

```powershell
aws ecs list-tasks `
  --cluster securenotes-cluster `
  --desired-status RUNNING `
  --region us-east-1 `
  --profile securenotes-admin
```

Implemented and validated a runtime authentication-failure detection using AWS CloudWatch. SecureNotes emits structured JSON security events when authentication fails. A CloudWatch metric filter counts these events and triggers an alarm when the configured threshold is exceeded. A controlled test on ECS Fargate produced three failed authentication events, successfully transitioning the alarm to the ALARM state.

[**CloudWatch** queries for Log Analytics and Insights](https://us-east-1.console.aws.amazon.com/cloudwatch/home?region=us-east-1#log-analytics?from=%23logsV2%3Alogs-insights)

Generic query for all logs and things associated with our **ECS**:

```sql
SOURCE "arn:aws:logs:us-east-1:973750561741:log-group:/ecs/securenotes" START=-1h END=0s |
fields @timestamp, @message
| sort @timestamp desc
| limit 10000
```

Query for failed login messages: 

```sql
SOURCE "arn:aws:logs:us-east-1:973750561741:log-group:/ecs/securenotes" START=-1h END=0s |
fields @timestamp, @message
| filter @message like /auth.login_failed/
| sort @timestamp desc
| limit 50
```

Screenshot of the query results: 

![CloudWatch Query for Failed Logins](images/aws_deployment/34_cloudwatch_query.png)


Aggregated by an hour for reporting purposes: 

```sql
SOURCE "arn:aws:logs:us-east-1:973750561741:log-group:/ecs/securenotes" START=-1h END=0s |
filter @message like /auth.login_failed/
| stats count(*) as failed_logins by bin(1h) as hour
| sort hour desc
```

Failures by reasons: 

```sql
SOURCE "arn:aws:logs:us-east-1:973750561741:log-group:/ecs/securenotes" START=-1h END=0s |
fields @timestamp, event, reason
| filter event = "auth.login_failed"
| stats count(*) as failures by reason
```

---

### Testing the **Neon** database from **Fargate**

Create a test Python script for the command line.  

```powershell 
$python = @'
import sys
from app import create_app
from models import db
from sqlalchemy import inspect, text

app = create_app()

try:
    with app.app_context():
        with db.engine.connect() as connection:
            result = connection.execute(text("SELECT 1")).scalar_one()

        print("Database connection: OK" if result == 1 else "Database check failed")

        inspector = inspect(db.engine)
        for table in ("users", "notes"):
            exists = inspector.has_table(table)
            print(f"Table {table}: {'EXISTS' if exists else 'MISSING'}")
            if not exists:
                sys.exit(2)

        print("SecureNotes database check PASSED")
except Exception as error:
    print(f"Database check FAILED: {type(error).__name__}")
    sys.exit(1)
'@

$overrides = @{
    containerOverrides = @(
        @{
            name = "securenotes"
            command = @("python", "-c", $python)
        }
    )
}

$overridePath = Join-Path $env:TEMP "securenotes-db-test.json"

$overrides |
    ConvertTo-Json -Depth 10 |
    Set-Content $overridePath -Encoding ascii
```

 Launch the **Fargate** test from AWS CLI with `$overridePath` from the previous command: 

```powershell
aws ecs run-task `
  --cluster securenotes-cluster `
  --task-definition securenotes-prod:1 `
  --launch-type FARGATE `
  --count 1 `
  --network-configuration "awsvpcConfiguration={subnets=[subnet-082b85fc3815f1c26],securityGroups=[sg-03203c908750a9940],assignPublicIp=ENABLED}" `
  --overrides "file://$overridePath" `
  --region us-east-1 `
  --profile securenotes-admin `
  --query "{Tasks:tasks[].{Arn:taskArn,Status:lastStatus},Failures:failures}" `
  --output json
```

Check the results

```powershell
aws logs tail "/ecs/securenotes" `
  --since 15m `
  --region us-east-1 `
  --profile securenotes-admin
```

Output from the command to show the good connection to Neon:

![Test Fargate with Neon Database](images/aws_deployment/35_test_fargate_with_neon_database.png)

Verify your tasks have cleared and are not running any longer: 

```powershell 
aws ecs list-tasks `
  --cluster securenotes-cluster `
  --desired-status RUNNING `
  --region us-east-1 `
  --profile securenotes-admin
```

#### End-to-End testing with a Python Script 

Use the previous code pattern to do the same for this script, which tests that one user cannot access another user's information from the SecureNotes Flask REST API.  This is BOLA (Broken Object Level Authorization protection) in action.  

```python
import secrets
import uuid
from app import create_app
from models import db, User, Note

app = create_app()
client = app.test_client()

suffix = uuid.uuid4().hex[:12]
alice = "e2e_alice_" + suffix
bob = "e2e_bob_" + suffix

def check(response, expected, description):
    assert response.status_code == expected, (
        f"{description}: expected {expected}, got {response.status_code}"
    )
    print(f"PASS: {description}", flush=True)

try:
    passwords = [secrets.token_urlsafe(24) for _ in range(2)]

    for username, password in zip((alice, bob), passwords):
        r = client.post("/register", json={
            "username": username, "password": password
        })
        check(r, 201, "Register " + username.split("_")[1])

    tokens = []
    for username, password in zip((alice, bob), passwords):
        r = client.post("/login", json={
            "username": username, "password": password
        })
        check(r, 200, "Login " + username.split("_")[1])
        tokens.append(r.get_json()["access_token"])

    a = {"Authorization": "Bearer " + tokens[0]}
    b = {"Authorization": "Bearer " + tokens[1]}

    r = client.post("/notes",
        json={"content": "Temporary E2E test note"}, headers=a)
    check(r, 201, "Alice creates note")
    note_id = r.get_json()["id"]

    r = client.get("/notes", headers=a)
    check(r, 200, "Alice retrieves notes")
    assert any(n["id"] == note_id for n in r.get_json())
    print("PASS: Alice can see her note")

    r = client.get("/notes", headers=b)
    check(r, 200, "Bob retrieves notes")
    assert all(n["id"] != note_id for n in r.get_json())
    print("PASS: Bob cannot see Alice's note")

    r = client.put(f"/notes/{note_id}",
        json={"content": "Unauthorized change"}, headers=b)
    check(r, 404, "Bob cannot modify Alice's note")

    r = client.delete(f"/notes/{note_id}", headers=b)
    check(r, 404, "Bob cannot delete Alice's note")

    r = client.delete(f"/notes/{note_id}", headers=a)
    check(r, 204, "Alice deletes her note")

    print("ALL API TESTS PASSED", flush=True)

finally:
    with app.app_context():
        for username in (alice, bob):
            user = User.query.filter_by(username=username).first()
            if user:
                Note.query.filter_by(user_id=user.id).delete()
                db.session.delete(user)
        db.session.commit()
        print("Temporary test records cleaned up", flush=True)
```

Output from the **CloudWatch** logs after the test had ran: 

![Fargate to Neon, end-to-end](images/aws_deployment/36_fargate_neon_end_to_end.png)

#### **`tests/test_authorization.py`** added in the repo to reflect tests for ci.yml that will be ran each time a feature branch or main branch is updated

![A Successful Push to GitHub and Deployment to AWS](images/aws_deployment/37_commit_push_after_bola_auth_test.png)