"""Python mirror of policies/terraform.rego, used when the `opa` binary isn't installed.
Same input (terraform show -json), same messages. tests/ check that both agree."""
REQUIRED_TAGS = ["domain", "env", "owner", "classification"]
PAB_KEYS = ["block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets"]


def deny(plan):
    rc = plan.get("resource_changes", [])
    out = set()
    buckets = [r for r in rc if r["type"] == "aws_s3_bucket" and "create" in r["change"]["actions"]]
    for b in buckets:
        tags = (b["change"].get("after") or {}).get("tags") or {}
        for t in REQUIRED_TAGS:
            if not tags.get(t):
                out.add(f"{b['address']}: tag '{t}' is missing or empty")
        if not any(r["type"] == "aws_s3_bucket_server_side_encryption_configuration"
                   and r.get("module_address") == b.get("module_address") for r in rc):
            out.add(f"{b['address']}: no KMS encryption configuration (customer-managed key required)")
    for r in rc:
        after = r["change"].get("after") or {}
        if r["type"] == "aws_s3_bucket_public_access_block":
            for k in PAB_KEYS:
                if after.get(k) is not True:
                    out.add(f"{r['address']}: {k} must be true (no public data buckets)")
        if r["type"] == "aws_kms_key" and after.get("enable_key_rotation") is not True:
            out.add(f"{r['address']}: key rotation must be enabled")
        if r["type"] == "aws_s3_bucket" and "delete" in r["change"]["actions"] \
                and ((r["change"].get("before") or {}).get("tags") or {}).get("env") == "prod":
            out.add(f"{r['address']}: deleting a prod bucket needs a break-glass approval, not a plan")
    return sorted(out)
