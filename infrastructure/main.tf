# I asked ChatGPT to help me and after refactoring, comment the modifications and say which 
# checkov rules they were solving for each step. 

# ============================================================
# Lab 7: Infrastructure as Code - Primary S3 Bucket
# ============================================================
#
# Provisions a secured AWS S3 bucket using Terraform.
#
# Security controls:
#   - Provider version constraints
#   - External AWS credential management
#   - Resource tagging and governance
#   - Public access protection
#   - Object versioning
#   - KMS encryption at rest
#   - Data lifecycle management
#   - EventBridge notifications
#
# Additional access logging controls are defined in logging.tf.
#
# Checkov evaluates this configuration for known infrastructure
# misconfigurations before resources are provisioned in AWS.
#
# OPA evaluates the Terraform plan against custom policies
# defined in policy.rego once that policy is implemented.
# ============================================================


# ------------------------------------------------------------
# 1. Configure Terraform provider requirements.
#
# Restricts the AWS provider to compatible 5.x releases.
#
# The .terraform.lock.hcl file records the selected provider
# version and package checksums for reproducible initialization.
#
# This contributes to software supply chain security by
# reducing unexpected provider changes between environments.
#
# The version constraint itself is not an exact version pin.
# ------------------------------------------------------------

terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "ci_mode" {
  description = "Enable offline speculative planning for CI policy checks."
  type        = bool
  default     = false
}


# ------------------------------------------------------------
# 2. Configure the AWS provider.
#
# Satisfies:
#   CKV_AWS_41 - No hardcoded AWS access keys or secret keys
#                in the provider configuration.
#
# Credentials are obtained externally through the AWS
# credential provider chain rather than embedded in source code.
#
# Temporary, least-privilege credentials should be preferred
# over permanent credentials or root account access.
# ------------------------------------------------------------

provider "aws" {
  region = "us-east-1"

  # Allow speculative planning without AWS credentials in CI.
  skip_credentials_validation = var.ci_mode
  skip_requesting_account_id  = var.ci_mode
  skip_metadata_api_check     = var.ci_mode
  skip_region_validation      = var.ci_mode
}


# ------------------------------------------------------------
# 3. Create the primary S3 bucket.
#
# Provides the primary storage resource for this lab.
#
# Associated passing checks from the baseline scan:
#   CKV_AWS_20 - No public READ access through bucket ACLs.
#   CKV_AWS_57 - No public WRITE access through bucket ACLs.
#   CKV_AWS_93 - Prevent bucket policies that lock out all
#                identities except the root account.
#
# Documented security exception:
#   CKV_AWS_144 - Cross-region replication.
#
# Cross-region replication is not implemented because this
# temporary lab bucket has no production data or regional
# disaster recovery requirements.
#
# The exception does not satisfy the replication requirement.
# It documents why the control is not being enforced.
# ------------------------------------------------------------

resource "aws_s3_bucket" "lab7_bucket" {
  #checkov:skip=CKV_AWS_144:Temporary lab bucket containing no production data and having no cross-region recovery requirement.

  # S3 bucket names must be globally unique within the
  # AWS partition.
  bucket = "secure-notes-lab7-a82f9c"

  # Resource identification and governance metadata.
  #
  # The Project tag will satisfy our planned custom OPA
  # policy requiring project identification on S3 buckets.
  #
  # Tags also support resource inventory, ownership,
  # cost allocation, and infrastructure management.
  tags = {
    Environment = "Development"
    #Project = "DevSecOps-Lab7" 
  }
}


# ------------------------------------------------------------
# 4. Block public access to the primary bucket.
#
# Resolves:
#   CKV2_AWS_6 - S3 bucket must have a public access block.
#
# Associated individual Checkov controls:
#   CKV_AWS_53 - Block public ACLs.
#   CKV_AWS_54 - Block public bucket policies.
#   CKV_AWS_55 - Ignore public ACLs.
#   CKV_AWS_56 - Restrict public buckets.
#
# Explicitly defines public access restrictions rather than
# relying exclusively on AWS service defaults.
#
# Protects stored data from accidental public exposure.
# ------------------------------------------------------------

resource "aws_s3_bucket_public_access_block" "lab7_public_access" {
  bucket = aws_s3_bucket.lab7_bucket.id

  # Reject attempts to create new public ACLs.
  block_public_acls = true

  # Reject new bucket policies that grant public access.
  block_public_policy = true

  # Ignore existing public ACL permissions.
  ignore_public_acls = true

  # Restrict access when a bucket contains a public policy.
  restrict_public_buckets = true
}


# ------------------------------------------------------------
# 5. Enable S3 object versioning.
#
# Resolves:
#   CKV_AWS_21 - S3 bucket must have versioning enabled.
#
# Retains previous versions of stored objects, improving
# recovery from accidental overwrites or deletions.
#
# Supports data integrity, availability, and recovery.
#
# Versioning does not prevent permanent deletion of object
# versions by an identity with sufficient permissions.
# ------------------------------------------------------------

resource "aws_s3_bucket_versioning" "lab7_versioning" {
  bucket = aws_s3_bucket.lab7_bucket.id

  versioning_configuration {
    status = "Enabled"
  }
}


# ------------------------------------------------------------
# 6. Configure KMS-backed server-side encryption.
#
# Satisfies:
#   CKV_AWS_19  - S3 data must be encrypted at rest.
#
# Resolves:
#   CKV_AWS_145 - S3 bucket must use KMS encryption by default.
#
# SSE-KMS uses AWS Key Management Service to manage encryption
# keys used to protect stored objects.
#
# Encryption protects data at rest but does not prevent an
# authorized identity from accessing decrypted objects.
#
# Unlike logging.tf, the primary bucket uses KMS encryption.
# ------------------------------------------------------------

resource "aws_s3_bucket_server_side_encryption_configuration" "lab7_encryption" {
  bucket = aws_s3_bucket.lab7_bucket.id

  rule {
    apply_server_side_encryption_by_default {
      # Use server-side encryption backed by AWS KMS.
      #
      # Without an explicit kms_master_key_id, S3 uses
      # the AWS-managed S3 KMS key.
      sse_algorithm = "aws:kms"
    }

    # Enable S3 Bucket Keys to reduce requests to KMS
    # and potentially reduce encryption-related costs.
    bucket_key_enabled = true
  }
}


# ------------------------------------------------------------
# 7. Configure object lifecycle management.
#
# Resolves:
#   CKV2_AWS_61 - S3 bucket must have a lifecycle configuration.
#
# Associated control:
#   CKV_AWS_300 - Abort incomplete multipart uploads.
#
# Automatically removes obsolete object versions and
# abandoned multipart uploads.
#
# Prevents unnecessary data accumulation and storage costs
# while establishing an explicit data retention policy.
#
# Retention periods are illustrative lab requirements,
# not formal production compliance requirements.
# ------------------------------------------------------------

resource "aws_s3_bucket_lifecycle_configuration" "lab7_lifecycle" {
  bucket = aws_s3_bucket.lab7_bucket.id

  # Ensure versioning is configured before establishing
  # rules that manage noncurrent object versions.
  depends_on = [aws_s3_bucket_versioning.lab7_versioning]

  rule {
    id     = "manage-object-lifecycle"
    status = "Enabled"

    # Apply the lifecycle policy to all bucket objects.
    filter {}

    # Permanently remove previous object versions after
    # they have remained noncurrent for 90 days.
    #
    # Current object versions are not expired by this rule.
    noncurrent_version_expiration {
      noncurrent_days = 90
    }

    # Remove incomplete multipart uploads after seven days.
    #
    # Prevents abandoned upload fragments from consuming
    # storage indefinitely.
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}


# ------------------------------------------------------------
# 8. Enable S3 event notifications through EventBridge.
#
# Resolves:
#   CKV2_AWS_62 - S3 bucket must have event notifications enabled.
#
# Publishes supported S3 events to Amazon EventBridge,
# including object creation and deletion events.
#
# Provides a foundation for:
#   - Event-driven security monitoring
#   - Infrastructure activity monitoring
#   - Automated incident response
#   - Integration with other AWS services
#
# Additional EventBridge rules and targets are required to
# route events to notification or incident response systems.
#
# Enabling EventBridge alone does not notify an administrator.
# ------------------------------------------------------------

resource "aws_s3_bucket_notification" "lab7_notification" {
  bucket      = aws_s3_bucket.lab7_bucket.id
  eventbridge = true
}


# ============================================================
# Additional Security Controls
# ============================================================
#
# Server access logging is configured in logging.tf:
#
#   CKV_AWS_18 - S3 bucket must have access logging enabled.
#
# The logging configuration creates a dedicated destination
# bucket and grants restricted log delivery permissions.
#
# Planned custom infrastructure governance policy:
#
#   policy.rego - Requires the Project tag on S3 buckets.
#
# Planned CI security enforcement:
#
#   .github/workflows/iac.yml
#
#   - Terraform initialization and validation
#   - Checkov infrastructure security scanning
#   - Terraform plan generation
#   - OPA policy evaluation
#   - Failure on noncompliant infrastructure changes
#
# Infrastructure is applied manually only after reviewing
# the Terraform plan and successful security checks.
# ============================================================