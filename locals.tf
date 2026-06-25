data "aws_caller_identity" "current" {}
data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  stack_name    = "${var.name_prefix}-${var.environment}-elk"
  tls_enabled   = var.certificate_arn != ""
  public_scheme = local.tls_enabled ? "https" : "http"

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
