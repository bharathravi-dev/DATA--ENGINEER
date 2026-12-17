# Policy as code for FoodRun's data platform (lesson 03).
# Input: `terraform show -json tfplan`. Output: a set of deny messages; an empty set means the plan may be applied.
package foodrun.terraform

required_tags := {"domain", "env", "owner", "classification"}

buckets contains r if {
	some r in input.resource_changes
	r.type == "aws_s3_bucket"
	"create" in r.change.actions
}

deny contains msg if {
	some r in buckets
	some t in required_tags
	not non_empty(r.change.after.tags, t)
	msg := sprintf("%s: tag '%s' is missing or empty", [r.address, t])
}

deny contains msg if {
	some r in input.resource_changes
	r.type == "aws_s3_bucket_public_access_block"
	some k in ["block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets"]
	r.change.after[k] != true
	msg := sprintf("%s: %s must be true (no public data buckets)", [r.address, k])
}

deny contains msg if {
	some b in buckets
	not has_sibling(b, "aws_s3_bucket_server_side_encryption_configuration")
	msg := sprintf("%s: no KMS encryption configuration (customer-managed key required)", [b.address])
}

deny contains msg if {
	some r in input.resource_changes
	r.type == "aws_kms_key"
	r.change.after.enable_key_rotation != true
	msg := sprintf("%s: key rotation must be enabled", [r.address])
}

deny contains msg if {
	some r in input.resource_changes
	r.type == "aws_s3_bucket"
	"delete" in r.change.actions
	r.change.before.tags.env == "prod"
	msg := sprintf("%s: deleting a prod bucket needs a break-glass approval, not a plan", [r.address])
}

non_empty(tags, t) if {
	tags[t] != ""
}

has_sibling(b, typ) if {
	some r in input.resource_changes
	r.type == typ
	r.module_address == b.module_address
}
