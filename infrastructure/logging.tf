# I asked ChatGPT to help me and after refactoring, comment the modifications and say which 
# checkov rules they were solving for each step. 

# ============================================================
# Lab 7: Infrastructure as Code - S3 Access Logging
# ============================================================
#
# Creates and secures a dedicated S3 bucket for storing
# server access logs from the primary SecureNotes S3 bucket.
#
# Security controls:
#   - Public access protection
#   - Server-side encryption
#   - Least-privilege bucket policy
#   - Server access logging
#   - Object versioning
#   - Data lifecycle management
#   - EventBridge notifications
# ============================================================


# ------------------------------------------------------------
# 1. Create a dedicated S3 logging bucket.
#
# A separate logging bucket prevents server access logging
# from recursively generating additional logs in the same
# bucket.
#
# Documented Checkov exceptions:
#   CKV_AWS_144 - Cross-region replication
#   CKV_AWS_145 - KMS encryption
#
# These exceptions apply only to this resource.
# ------------------------------------------------------------

resource "aws_s3_bucket" "lab7_logs" {
  #checkov:skip=CKV_AWS_144:Temporary lab logging bucket with no cross-region recovery requirement.
  #checkov:skip=CKV_AWS_145:SSE-S3 encryption is used for compatibility with AWS S3 server access log delivery.

  bucket = "secure-notes-lab7-a82f9c-logs"

  # Resource identification and governance metadata.
  # The Project tag will also satisfy our custom OPA policy.
  tags = {
    Project = "DevSecOps-Lab7"
    Purpose = "AccessLogging"
  }
}


# ------------------------------------------------------------
# 2. Block public access to the logging bucket.
#
# Resolves:
#   CKV2_AWS_6 - S3 bucket must have a public access block.
#
# Also supports the individual public access restrictions
# evaluated by Checkov:
#   CKV_AWS_53 - Block public ACLs
#   CKV_AWS_54 - Block public policies
#   CKV_AWS_55 - Ignore public ACLs
#   CKV_AWS_56 - Restrict public buckets
#
# Prevents potentially sensitive audit logs from being
# accidentally exposed to the public.
# ------------------------------------------------------------

resource "aws_s3_bucket_public_access_block" "lab7_logs_public_access" {
  bucket = aws_s3_bucket.lab7_logs.id

  # Reject new public access control lists.
  block_public_acls = true

  # Reject new public bucket policies.
  block_public_policy = true

  # Ignore existing public ACL permissions.
  ignore_public_acls = true

  # Restrict access to buckets containing public policies.
  restrict_public_buckets = true
}


# ------------------------------------------------------------
# 3. Enable server-side encryption at rest.
#
# Satisfies:
#   CKV_AWS_19 - S3 data must be encrypted at rest.
#
# Uses SSE-S3 with AES-256 encryption rather than SSE-KMS
# for compatibility with S3 server access log delivery.
#
# CKV_AWS_145 requires KMS specifically and is therefore
# documented as an exception on this logging bucket.
# ------------------------------------------------------------

resource "aws_s3_bucket_server_side_encryption_configuration" "lab7_logs_encryption" {
  bucket = aws_s3_bucket.lab7_logs.id

  rule {
    apply_server_side_encryption_by_default {
      # AWS manages the encryption keys.
      sse_algorithm = "AES256"
    }
  }
}


# ------------------------------------------------------------
# 4. Configure a least-privilege bucket policy.
#
# Allows the AWS S3 logging service to deliver access logs
# without granting unnecessary read, delete, or administrative
# permissions.
#
# Supports:
#   CKV_AWS_18 - S3 server access logging
#
# The policy itself provides the permissions necessary for
# log delivery. The logging resource below enables logging.
# ------------------------------------------------------------

resource "aws_s3_bucket_policy" "lab7_logs_policy" {
  bucket = aws_s3_bucket.lab7_logs.id

  # Convert the Terraform policy object into AWS IAM JSON.
  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [{
      Sid    = "AllowS3LogDelivery"
      Effect = "Allow"

      # Only the AWS S3 logging service receives permission.
      Principal = {
        Service = "logging.s3.amazonaws.com"
      }

      # Grant permission to write objects, not read or delete.
      Action = "s3:PutObject"

      # Restrict writes to the designated access-logs prefix.
      Resource = "${aws_s3_bucket.lab7_logs.arn}/access-logs/*"

      Condition = {
        # Only accept log delivery from the primary lab bucket.
        ArnLike = {
          "aws:SourceArn" = aws_s3_bucket.lab7_bucket.arn
        }

        # Restrict the source to our AWS account.
        # Helps mitigate confused deputy attacks.
        StringEquals = {
          "aws:SourceAccount" = "973750561741"
        }
      }
    }]
  })
}


# ------------------------------------------------------------
# 5. Enable server access logging on the primary bucket.
#
# Resolves:
#   CKV_AWS_18 - S3 bucket must have access logging enabled.
#
# Server access logs provide evidence of requests made
# against the primary bucket, supporting security auditing,
# monitoring, troubleshooting, and incident investigation.
# ------------------------------------------------------------

resource "aws_s3_bucket_logging" "lab7_logging" {
  # The bucket whose activity will be recorded.
  bucket = aws_s3_bucket.lab7_bucket.id

  # The destination bucket where logs will be stored.
  target_bucket = aws_s3_bucket.lab7_logs.id

  # Organize delivered logs under this object key prefix.
  target_prefix = "access-logs/"

  # Ensure log delivery permissions exist before enabling
  # server access logging.
  depends_on = [aws_s3_bucket_policy.lab7_logs_policy]
}


# ------------------------------------------------------------
# 6. Enable object versioning on the logging bucket.
#
# Resolves:
#   CKV_AWS_21 - S3 bucket must have versioning enabled.
#
# Preserves previous versions of objects, improving recovery
# from accidental deletion or overwriting of audit logs.
#
# Versioning does not prevent an authorized user from
# permanently deleting individual object versions.
# ------------------------------------------------------------

resource "aws_s3_bucket_versioning" "lab7_logs_versioning" {
  bucket = aws_s3_bucket.lab7_logs.id

  versioning_configuration {
    status = "Enabled"
  }
}


# ------------------------------------------------------------
# 7. Configure lifecycle management and log retention.
#
# Resolves:
#   CKV2_AWS_61 - S3 bucket must have a lifecycle configuration.
#
# Supports:
#   CKV_AWS_300 - Abort incomplete multipart uploads.
#
# Prevents obsolete logs, previous object versions, and
# incomplete uploads from accumulating indefinitely.
#
# Retention periods are examples selected for this lab.
# Production retention requirements should be based on
# organizational policies and compliance obligations.
# ------------------------------------------------------------

resource "aws_s3_bucket_lifecycle_configuration" "lab7_logs_lifecycle" {
  bucket = aws_s3_bucket.lab7_logs.id

  # Versioning must be configured before applying rules
  # that manage noncurrent object versions.
  depends_on = [aws_s3_bucket_versioning.lab7_logs_versioning]

  rule {
    id     = "manage-log-retention"
    status = "Enabled"

    # Apply the lifecycle rule to every object in the bucket.
    filter {}

    # Expire current log objects after 90 days.
    # In a versioned bucket, expiration normally creates
    # a delete marker rather than immediately erasing all
    # stored versions.
    expiration {
      days = 90
    }

    # Permanently remove noncurrent versions after they
    # have remained noncurrent for 30 days.
    noncurrent_version_expiration {
      noncurrent_days = 30
    }

    # Remove abandoned multipart uploads after seven days.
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
# Allows supported S3 events, such as object creation and
# deletion, to be published to Amazon EventBridge.
#
# Provides a foundation for event-driven security monitoring
# and automated incident response.
#
# EventBridge rules and notification targets would still
# need to be configured for actual alert delivery.
# ------------------------------------------------------------

resource "aws_s3_bucket_notification" "lab7_logs_notification" {
  bucket      = aws_s3_bucket.lab7_logs.id
  eventbridge = true
}