data "aws_caller_identity" "current" {}
data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  stack_name                      = "${var.name_prefix}-${var.environment}-elk"
  elk_runtime_enabled             = var.enable_runtime_gate
  use_existing_network            = local.elk_runtime_enabled && var.use_redis_network_from_ssm
  create_dedicated_network        = local.elk_runtime_enabled && !var.use_redis_network_from_ssm
  tls_enabled                     = var.certificate_arn != ""
  public_scheme                   = local.tls_enabled ? "https" : "http"
  default_kibana_url              = "http://localhost:5601"
  default_grafana_url             = "http://localhost:3000/grafana/"
  default_ingest_url              = "http://localhost:8080/ingest"
  default_ingest_user             = "log_ingest"
  default_kibana_user             = "elastic"
  default_grafana_user            = "admin"
  default_placeholder_password    = "disabled-until-runtime-enabled"
  effective_grafana_allowed_cidrs = length(var.grafana_allowed_cidrs) > 0 ? var.grafana_allowed_cidrs : var.kibana_allowed_cidrs
  redis_network_parameter_names = {
    VPC_ID             = "/${var.redis_network_name_prefix}/${var.redis_network_environment}/runtime/network/VPC_ID"
    PRIVATE_SUBNET_IDS = "/${var.redis_network_name_prefix}/${var.redis_network_environment}/runtime/network/PRIVATE_SUBNET_IDS"
    PUBLIC_SUBNET_IDS  = "/${var.redis_network_name_prefix}/${var.redis_network_environment}/runtime/network/PUBLIC_SUBNET_IDS"
  }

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

  kibana_url  = local.elk_runtime_enabled ? "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this[0].dns_name}" : local.default_kibana_url
  grafana_url = local.elk_runtime_enabled ? "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this[0].dns_name}/grafana/" : local.default_grafana_url
  ingest_url  = local.elk_runtime_enabled ? "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this[0].dns_name}/ingest" : local.default_ingest_url

  compose_content = templatefile("${path.module}/templates/docker-compose.yml.tftpl", {
    elastic_stack_version     = var.elastic_stack_version
    elastic_java_heap         = var.elastic_java_heap
    logstash_java_heap        = var.logstash_java_heap
    snapshot_bucket_name      = local.snapshot_bucket_name
    prometheus_retention_time = var.prometheus_retention_time
  })

  logstash_pipeline_content = templatefile("${path.module}/templates/logstash.conf.tftpl", {
    environment = var.environment
  })
  nginx_content = file("${path.module}/templates/nginx.conf")
  prometheus_content = templatefile("${path.module}/templates/prometheus.yml.tftpl", {
    additional_scrape_targets = var.prometheus_additional_scrape_targets
  })
  grafana_datasources_content = file("${path.module}/templates/grafana-datasources.yml")

  resolved_vpc_id             = local.use_existing_network ? data.aws_ssm_parameter.redis_network["VPC_ID"].value : aws_vpc.this[0].id
  resolved_private_subnet_ids = local.use_existing_network ? split(",", data.aws_ssm_parameter.redis_network["PRIVATE_SUBNET_IDS"].value) : aws_subnet.private[*].id
  resolved_public_subnet_ids  = local.use_existing_network ? split(",", data.aws_ssm_parameter.redis_network["PUBLIC_SUBNET_IDS"].value) : aws_subnet.public[*].id
  resolved_vpc_cidr           = local.use_existing_network ? data.aws_vpc.existing[0].cidr_block : var.vpc_cidr
  resolved_host_subnet_id     = local.use_existing_network ? local.resolved_public_subnet_ids[0] : local.resolved_private_subnet_ids[0]
}
