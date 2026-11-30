# I asked ChatGPT to help me and after refactoring, comment the modifications and say which
# checkov rules they were solving for each step.

# ============================================================
# Lab 7: Policy as Code - Infrastructure Governance
# ============================================================
#
# Evaluates a Terraform execution plan in JSON format.
#
# Security requirement:
#   All newly created or updated S3 buckets must have
#   a nonempty Project tag.
#
# Purpose:
#   - Resource identification
#   - Infrastructure accountability
#   - Cost allocation
#   - Resource inventory
#   - Security governance
#
# Compatible with OPA 1.x and Rego v1.
# ============================================================

package main

import rego.v1

# Generate a denial message for every S3 bucket
# that violates the Project tagging requirement.

deny contains msg if {
	# Iterate over the proposed Terraform resource changes.
	resource := input.resource_changes[_]

	# Only evaluate S3 bucket resources.
	resource.type == "aws_s3_bucket"

	# Ignore resources being removed.
	resource.change.after != null

	# Retrieve the proposed resource tags.
	tags := object.get(resource.change.after, "tags", {})

	# Check whether the Project tag is missing or empty.
	not valid_project_tag(tags)

	# Include the affected Terraform resource in the message.
	msg := sprintf(
		"S3 bucket %s must have a nonempty Project tag",
		[resource.address],
	)
}

# A valid Project tag must be a nonempty string.
valid_project_tag(tags) if {
	project := object.get(tags, "Project", "")
	is_string(project)
	trim_space(project) != ""
}
