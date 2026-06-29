output "state_bucket_name" {
  description = "S3 bucket name for Terraform state."
  value       = aws_s3_bucket.state.bucket
}

output "backend_config" {
  description = "Values to use in terraform init -backend-config for the main ELK stack."
  value = {
    bucket       = aws_s3_bucket.state.bucket
    key          = "ghostcache/elk/terraform.tfstate"
    region       = var.aws_region
    encrypt      = true
    use_lockfile = true
  }
}
