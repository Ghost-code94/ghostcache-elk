resource "aws_s3_bucket" "snapshots" {
  count         = local.elk_runtime_enabled ? 1 : 0
  bucket        = local.snapshot_bucket_name
  force_destroy = true

  tags = {
    Name = local.snapshot_bucket_name
  }
}

resource "aws_s3_bucket_versioning" "snapshots" {
  count  = local.elk_runtime_enabled ? 1 : 0
  bucket = aws_s3_bucket.snapshots[0].id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "snapshots" {
  count  = local.elk_runtime_enabled ? 1 : 0
  bucket = aws_s3_bucket.snapshots[0].id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "snapshots" {
  count  = local.elk_runtime_enabled ? 1 : 0
  bucket = aws_s3_bucket.snapshots[0].id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "snapshots" {
  count  = local.elk_runtime_enabled ? 1 : 0
  bucket = aws_s3_bucket.snapshots[0].id

  rule {
    id     = "expire-old-snapshots"
    status = "Enabled"

    filter {}

    expiration {
      days = var.snapshot_retention_days
    }

    noncurrent_version_expiration {
      noncurrent_days = var.snapshot_retention_days
    }
  }
}

resource "aws_s3_bucket" "dashboard_assets" {
  count         = local.elk_runtime_enabled ? 1 : 0
  bucket        = local.dashboard_assets_bucket_name
  force_destroy = true

  tags = {
    Name = local.dashboard_assets_bucket_name
  }
}

resource "aws_s3_bucket_versioning" "dashboard_assets" {
  count  = local.elk_runtime_enabled ? 1 : 0
  bucket = aws_s3_bucket.dashboard_assets[0].id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "dashboard_assets" {
  count  = local.elk_runtime_enabled ? 1 : 0
  bucket = aws_s3_bucket.dashboard_assets[0].id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "dashboard_assets" {
  count  = local.elk_runtime_enabled ? 1 : 0
  bucket = aws_s3_bucket.dashboard_assets[0].id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_object" "dashboard_assets" {
  for_each = local.elk_runtime_enabled ? local.dashboard_asset_files : {}

  bucket                 = aws_s3_bucket.dashboard_assets[0].id
  key                    = "${local.dashboard_assets_prefix}/${each.key}"
  source                 = each.value
  source_hash            = filemd5(each.value)
  content_type           = lookup(local.dashboard_asset_content_types, each.key, "application/octet-stream")
  server_side_encryption = "AES256"

  depends_on = [
    aws_s3_bucket_public_access_block.dashboard_assets,
    aws_s3_bucket_server_side_encryption_configuration.dashboard_assets
  ]
}

resource "aws_s3_object" "runtime_assets" {
  for_each = local.elk_runtime_enabled ? local.runtime_asset_contents : {}

  bucket                 = aws_s3_bucket.dashboard_assets[0].id
  key                    = "${local.dashboard_assets_prefix}/${each.key}"
  content                = each.value
  source_hash            = sha256(each.value)
  content_type           = lookup(local.runtime_asset_content_types, each.key, "application/octet-stream")
  server_side_encryption = "AES256"

  depends_on = [
    aws_s3_bucket_public_access_block.dashboard_assets,
    aws_s3_bucket_server_side_encryption_configuration.dashboard_assets
  ]
}
