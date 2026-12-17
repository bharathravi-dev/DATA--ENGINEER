package foodrun.terraform_test

import data.foodrun.terraform

bucket(tags) := {"address": "module.x.aws_s3_bucket.this", "module_address": "module.x", "type": "aws_s3_bucket",
	"change": {"actions": ["create"], "after": {"tags": tags}}}

sse := {"address": "module.x.aws_s3_bucket_server_side_encryption_configuration.this[0]", "module_address": "module.x",
	"type": "aws_s3_bucket_server_side_encryption_configuration", "change": {"actions": ["create"], "after": {}}}

good_tags := {"domain": "orders", "env": "prod", "owner": "orders-team", "classification": "internal"}

test_compliant_bucket_passes if {
	count(terraform.deny) == 0 with input as {"resource_changes": [bucket(good_tags), sse]}
}

test_empty_owner_denied if {
	tags := object.union(good_tags, {"owner": ""})
	terraform.deny["module.x.aws_s3_bucket.this: tag 'owner' is missing or empty"] with input as {"resource_changes": [bucket(tags), sse]}
}

test_missing_encryption_denied if {
	terraform.deny["module.x.aws_s3_bucket.this: no KMS encryption configuration (customer-managed key required)"] with input as {"resource_changes": [bucket(good_tags)]}
}

test_prod_delete_denied if {
	r := {"address": "module.x.aws_s3_bucket.this", "module_address": "module.x", "type": "aws_s3_bucket",
		"change": {"actions": ["delete"], "before": {"tags": good_tags}, "after": null}}
	count(terraform.deny) == 1 with input as {"resource_changes": [r]}
}
