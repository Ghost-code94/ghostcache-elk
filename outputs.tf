output "kibana_url" {
  description = "Kibana URL. Uses the ALB DNS name when hostname is empty."
  value       = "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this.dns_name}"
}

output "ingest_url" {
  description = "Authenticated HTTP JSON ingestion endpoint."
  value       = "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this.dns_name}/ingest"
}

output "load_balancer_dns_name" {
  description = "Create a Cloudflare DNS record pointing the hostname to this ALB name."
  value       = aws_lb.this.dns_name
}

output "credentials_secret_arn" {
  description = "Secrets Manager ARN containing Elastic, Kibana system, and ingestion credentials."
  value       = aws_secretsmanager_secret.credentials.arn
}

output "instance_id" {
  description = "ELK host instance ID for SSM Session Manager."
  value       = aws_instance.elk.id
}

output "snapshot_bucket_name" {
  description = "S3 bucket reserved for Elasticsearch snapshots."
  value       = aws_s3_bucket.snapshots.bucket
}

output "ssm_parameter_names" {
  description = "SSM parameter names exported for downstream stacks such as REDIS."
  value = merge(
    local.elk_ssm_parameter_names,
    local.elk_ssm_secure_parameter_names
  )
}
