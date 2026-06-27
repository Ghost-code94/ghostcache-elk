data "aws_caller_identity" "current" {}
data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  stack_name                   = "${var.name_prefix}-${var.environment}-elk"
  elk_runtime_enabled          = var.enable_runtime_gate
  tls_enabled                  = var.certificate_arn != ""
  public_scheme                = local.tls_enabled ? "https" : "http"
  default_kibana_url           = "http://localhost:5601"
  default_ingest_url           = "http://localhost:8080/ingest"
  default_ingest_user          = "log_ingest"
  default_kibana_user          = "elastic"
  default_placeholder_password = "disabled-until-runtime-enabled"

  common_tags = merge(
    {
      Environment = var.environment
      ManagedBy   = "terraform"
      Project     = "ghostcache"
      Service     = "observability"
    },
    var.tags
  )

  snapshot_bucket_name = var.snapshot_bucket_name != "" ? var.snapshot_bucket_name : "${local.stack_name}-snapshots-${data.aws_caller_identity.current.account_id}"

  kibana_url = local.elk_runtime_enabled ? "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this[0].dns_name}" : local.default_kibana_url
  ingest_url = local.elk_runtime_enabled ? "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this[0].dns_name}/ingest" : local.default_ingest_url

  compose_content = templatefile("${path.module}/templates/docker-compose.yml.tftpl", {
    elastic_stack_version = var.elastic_stack_version
    elastic_java_heap     = var.elastic_java_heap
    logstash_java_heap    = var.logstash_java_heap
    snapshot_bucket_name  = local.snapshot_bucket_name
  })

  logstash_pipeline_content = templatefile("${path.module}/templates/logstash.conf.tftpl", {
    environment = var.environment
  })
  nginx_content = file("${path.module}/templates/nginx.conf")
}
