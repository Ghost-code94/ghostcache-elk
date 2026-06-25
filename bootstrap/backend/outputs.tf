output "state_bucket_name" {
  description = "S3 bucket name for Terraform state."
  value       = aws_s3_bucket.state.bucket
}

output "lock_table_name" {
  description = "DynamoDB table name for Terraform state locking."
  value       = aws_dynamodb_table.locks.name
}

output "backend_config" {
  description = "Values to use in terraform init -backend-config for the main ELK stack."
  value = {
    bucket         = aws_s3_bucket.state.bucket
    key            = "ghostcache/elk/terraform.tfstate"
    region         = var.aws_region
    encrypt        = true
    dynamodb_table = aws_dynamodb_table.locks.name
  }
}
