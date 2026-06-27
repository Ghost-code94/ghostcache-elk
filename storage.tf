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
