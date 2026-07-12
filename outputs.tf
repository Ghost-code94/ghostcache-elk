output "kibana_url" {
  description = "Kibana URL. Uses the ALB DNS name when hostname is empty."
  value       = local.kibana_url
}

output "grafana_url" {
  description = "Grafana URL served behind the shared ALB."
  value       = local.grafana_url
}

output "ingest_url" {
  description = "Authenticated HTTP JSON ingestion endpoint."
  value       = local.ingest_url
}

output "frontend_telemetry_url" {
  description = "Public browser telemetry endpoint base URL."
  value       = local.frontend_telemetry_url
}

output "otlp_http_endpoint" {
  description = "Public OTLP HTTP traces endpoint for browser telemetry."
  value       = local.otlp_http_endpoint
}

output "otlp_grpc_endpoint" {
  description = "Private OTLP gRPC endpoint for services in the observability VPC."
  value       = local.otlp_grpc_endpoint
}

output "jaeger_url" {
  description = "Jaeger trace UI URL served through the shared ALB."
  value       = local.jaeger_url
}

output "load_balancer_dns_name" {
  description = "ALB DNS name used as the target for managed Route53 or Cloudflare records."
  value       = try(aws_lb.this[0].dns_name, null)
}

output "acm_certificate_arn" {
  description = "ACM certificate ARN used for the ELK hostname when HTTPS is enabled."
  value       = local.tls_enabled ? local.effective_certificate_arn : null
}

output "cloudflare_record_name" {
  description = "Stable Cloudflare hostname managed for the ELK ALB when enabled."
  value       = var.create_cloudflare_record ? var.hostname : null
}

output "credentials_secret_arn" {
  description = "Secrets Manager ARN containing Elastic, Kibana system, and ingestion credentials."
  value       = try(aws_secretsmanager_secret.credentials[0].arn, null)
}

output "instance_id" {
  description = "ELK host instance ID for SSM Session Manager."
  value       = try(aws_instance.elk[0].id, null)
}

output "snapshot_bucket_name" {
  description = "S3 bucket reserved for Elasticsearch snapshots."
  value       = try(aws_s3_bucket.snapshots[0].bucket, null)
}

output "ssm_parameter_names" {
  description = "SSM parameter names exported for downstream stacks such as REDIS."
  value = merge(
    local.elk_ssm_parameter_names,
    local.elk_ssm_secure_parameter_names,
    {
      ALERTMANAGER_SLACK_WARNING_WEBHOOK_URL  = local.alertmanager_slack_warning_webhook_ssm_parameter_name
      ALERTMANAGER_SLACK_CRITICAL_WEBHOOK_URL = local.alertmanager_slack_critical_webhook_ssm_parameter_name
    }
  )
}
