data "aws_caller_identity" "current" {}
data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  stack_name                                             = "${var.name_prefix}-${var.environment}-elk"
  elk_runtime_enabled                                    = var.enable_runtime_gate
  use_existing_network                                   = local.elk_runtime_enabled && var.use_redis_network_from_ssm
  create_dedicated_network                               = local.elk_runtime_enabled && !var.use_redis_network_from_ssm
  managed_acm_certificate_enabled                        = local.elk_runtime_enabled && trimspace(var.certificate_arn) == "" && trimspace(var.hostname) != "" && var.create_cloudflare_record
  tls_enabled                                            = trimspace(var.certificate_arn) != "" || local.managed_acm_certificate_enabled
  effective_certificate_arn                              = trimspace(var.certificate_arn) != "" ? trimspace(var.certificate_arn) : try(aws_acm_certificate_validation.elk[0].certificate_arn, "")
  requested_public_url_scheme                            = lower(trimspace(var.public_url_scheme))
  public_scheme                                          = local.requested_public_url_scheme != "" ? local.requested_public_url_scheme : (local.tls_enabled ? "https" : "http")
  default_kibana_url                                     = "http://localhost:5601"
  default_grafana_url                                    = "http://localhost:3000/grafana/"
  default_ingest_url                                     = "http://localhost:8080/ingest"
  default_frontend_telemetry_url                         = "http://localhost:9103"
  default_otlp_http_endpoint                             = "http://localhost:4318/v1/traces"
  default_otlp_grpc_endpoint                             = "http://localhost:4317"
  default_jaeger_url                                     = "http://localhost:16686"
  default_ingest_user                                    = "log_ingest"
  default_kibana_user                                    = "elastic"
  default_grafana_user                                   = "admin"
  default_placeholder_password                           = "disabled-until-runtime-enabled"
  alertmanager_slack_warning_webhook_ssm_parameter_name  = var.alertmanager_slack_warning_webhook_ssm_parameter_name != "" ? var.alertmanager_slack_warning_webhook_ssm_parameter_name : "/${var.name_prefix}/${var.environment}/elk/ALERTMANAGER_SLACK_WARNING_WEBHOOK_URL"
  alertmanager_slack_critical_webhook_ssm_parameter_name = var.alertmanager_slack_critical_webhook_ssm_parameter_name != "" ? var.alertmanager_slack_critical_webhook_ssm_parameter_name : "/${var.name_prefix}/${var.environment}/elk/ALERTMANAGER_SLACK_CRITICAL_WEBHOOK_URL"
  effective_grafana_allowed_cidrs                        = length(var.grafana_allowed_cidrs) > 0 ? var.grafana_allowed_cidrs : var.kibana_allowed_cidrs
  redis_network_parameter_names = {
    VPC_ID             = "/${var.redis_network_name_prefix}/${var.redis_network_environment}/runtime/network/VPC_ID"
    PRIVATE_SUBNET_IDS = "/${var.redis_network_name_prefix}/${var.redis_network_environment}/runtime/network/PRIVATE_SUBNET_IDS"
    PUBLIC_SUBNET_IDS  = "/${var.redis_network_name_prefix}/${var.redis_network_environment}/runtime/network/PUBLIC_SUBNET_IDS"
  }
  redis_metrics_parameter_path = "/${var.redis_network_name_prefix}/${var.redis_network_environment}/runtime/metrics"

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

  dashboard_assets_bucket_name = "${substr(local.stack_name, 0, 42)}-assets-${data.aws_caller_identity.current.account_id}"
  dashboard_assets_prefix      = "dashboard-assets"
  dashboard_asset_files = {
    "config/alertmanager.yml"                                            = "${path.module}/templates/alertmanager.yml"
    "config/prometheus/rules/ghostcache.yml"                             = "${path.module}/templates/prometheus-rules.yml"
    "config/grafana/provisioning/dashboards/dashboards.yml"              = "${path.module}/templates/grafana/provisioning/dashboards/dashboards.yml"
    "config/grafana/dashboards/ghostcache-api-golden-signals.json"       = "${path.module}/templates/grafana/dashboards/ghostcache-api-golden-signals.json"
    "config/grafana/dashboards/ghostcache-api-overview.json"             = "${path.module}/templates/grafana/dashboards/ghostcache-api-overview.json"
    "config/grafana/dashboards/ghostcache-cache-session-signals.json"    = "${path.module}/templates/grafana/dashboards/ghostcache-cache-session-signals.json"
    "config/grafana/dashboards/ghostcache-frontend-browser-signals.json" = "${path.module}/templates/grafana/dashboards/ghostcache-frontend-browser-signals.json"
    "config/grafana/dashboards/ghostcache-jvm-runtime.json"              = "${path.module}/templates/grafana/dashboards/ghostcache-jvm-runtime.json"
    "config/grafana/dashboards/ghostcache-logs-overview.json"            = "${path.module}/templates/grafana/dashboards/ghostcache-logs-overview.json"
    "config/grafana/dashboards/ghostcache-manager-grpc-signals.json"     = "${path.module}/templates/grafana/dashboards/ghostcache-manager-grpc-signals.json"
    "config/grafana/dashboards/ghostcache-manager-runtime.json"          = "${path.module}/templates/grafana/dashboards/ghostcache-manager-runtime.json"
    "config/grafana/dashboards/ghostcache-manager-slo-error-budget.json" = "${path.module}/templates/grafana/dashboards/ghostcache-manager-slo-error-budget.json"
    "config/grafana/dashboards/ghostcache-media-services-signals.json"   = "${path.module}/templates/grafana/dashboards/ghostcache-media-services-signals.json"
    "config/grafana/dashboards/ghostcache-mindmap-codex-signals.json"    = "${path.module}/templates/grafana/dashboards/ghostcache-mindmap-codex-signals.json"
    "config/grafana/dashboards/ghostcache-route-performance.json"        = "${path.module}/templates/grafana/dashboards/ghostcache-route-performance.json"
    "config/grafana/dashboards/ghostcache-slo-error-budget.json"         = "${path.module}/templates/grafana/dashboards/ghostcache-slo-error-budget.json"
    "config/kibana/create-dashboards.sh"                                 = "${path.module}/templates/kibana/create-dashboards.sh"
    "config/kibana/ghostcache-dashboards.ndjson"                         = "${path.module}/templates/kibana/ghostcache-dashboards.ndjson"
  }
  dashboard_asset_content_types = {
    "config/alertmanager.yml"                                            = "application/x-yaml"
    "config/prometheus/rules/ghostcache.yml"                             = "application/x-yaml"
    "config/grafana/provisioning/dashboards/dashboards.yml"              = "application/x-yaml"
    "config/grafana/dashboards/ghostcache-api-golden-signals.json"       = "application/json"
    "config/grafana/dashboards/ghostcache-api-overview.json"             = "application/json"
    "config/grafana/dashboards/ghostcache-cache-session-signals.json"    = "application/json"
    "config/grafana/dashboards/ghostcache-frontend-browser-signals.json" = "application/json"
    "config/grafana/dashboards/ghostcache-jvm-runtime.json"              = "application/json"
    "config/grafana/dashboards/ghostcache-logs-overview.json"            = "application/json"
    "config/grafana/dashboards/ghostcache-manager-grpc-signals.json"     = "application/json"
    "config/grafana/dashboards/ghostcache-manager-runtime.json"          = "application/json"
    "config/grafana/dashboards/ghostcache-manager-slo-error-budget.json" = "application/json"
    "config/grafana/dashboards/ghostcache-media-services-signals.json"   = "application/json"
    "config/grafana/dashboards/ghostcache-mindmap-codex-signals.json"    = "application/json"
    "config/grafana/dashboards/ghostcache-route-performance.json"        = "application/json"
    "config/grafana/dashboards/ghostcache-slo-error-budget.json"         = "application/json"
    "config/kibana/create-dashboards.sh"                                 = "text/x-shellscript"
    "config/kibana/ghostcache-dashboards.ndjson"                         = "application/x-ndjson"
  }

  kibana_url             = local.elk_runtime_enabled ? "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this[0].dns_name}" : local.default_kibana_url
  grafana_url            = local.elk_runtime_enabled ? "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this[0].dns_name}/grafana/" : local.default_grafana_url
  ingest_url             = local.elk_runtime_enabled ? "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this[0].dns_name}/ingest" : local.default_ingest_url
  frontend_telemetry_url = local.elk_runtime_enabled ? "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this[0].dns_name}/browser-telemetry" : local.default_frontend_telemetry_url
  otlp_http_endpoint     = local.elk_runtime_enabled ? "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this[0].dns_name}/otlp/v1/traces" : local.default_otlp_http_endpoint
  otlp_grpc_endpoint     = local.elk_runtime_enabled ? "http://${aws_instance.elk[0].private_ip}:4317" : local.default_otlp_grpc_endpoint
  jaeger_url             = local.elk_runtime_enabled ? "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this[0].dns_name}/jaeger/" : local.default_jaeger_url

  compose_content = templatefile("${path.module}/templates/docker-compose.yml.tftpl", {
    elastic_stack_version                  = var.elastic_stack_version
    alertmanager_version                   = var.alertmanager_version
    elastic_java_heap                      = var.elastic_java_heap
    logstash_java_heap                     = var.logstash_java_heap
    snapshot_bucket_name                   = local.snapshot_bucket_name
    prometheus_retention_time              = var.prometheus_retention_time
    otel_collector_version                 = var.otel_collector_version
    jaeger_version                         = var.jaeger_version
    environment                            = var.environment
    frontend_telemetry_allowed_origins_csv = join(",", var.frontend_telemetry_allowed_origins)
  })

  logstash_pipeline_content = templatefile("${path.module}/templates/logstash.conf.tftpl", {
    environment = var.environment
  })
  otel_collector_config_content = templatefile("${path.module}/templates/otel-collector/config.yaml.tftpl", {
    environment                        = var.environment
    frontend_telemetry_allowed_origins = var.frontend_telemetry_allowed_origins
  })
  nginx_content = file("${path.module}/templates/nginx.conf")
  prometheus_content = templatefile("${path.module}/templates/prometheus.yml.tftpl", {
    additional_scrape_targets          = local.effective_prometheus_additional_scrape_targets
    session_manager_scrape_targets     = local.effective_prometheus_session_manager_scrape_targets
    cached_data_manager_scrape_targets = local.effective_prometheus_cached_data_manager_scrape_targets
    video_transcoder_scrape_targets    = local.effective_prometheus_video_transcoder_scrape_targets
    avatar_processor_scrape_targets    = local.effective_prometheus_avatar_processor_scrape_targets
    image_processor_scrape_targets     = local.effective_prometheus_image_processor_scrape_targets
    audio_transcoder_scrape_targets    = local.effective_prometheus_audio_transcoder_scrape_targets
    mindmap_ops_scrape_targets         = local.effective_prometheus_mindmap_ops_scrape_targets
    openai_codex_scrape_targets        = local.effective_prometheus_openai_codex_scrape_targets
  })
  grafana_datasources_content = file("${path.module}/templates/grafana-datasources.yml")
  runtime_asset_contents = {
    "docker-compose.yml"                   = local.compose_content
    "config/logstash.conf"                 = local.logstash_pipeline_content
    "config/nginx.conf"                    = local.nginx_content
    "config/prometheus.yml"                = local.prometheus_content
    "config/grafana-datasources.yml"       = local.grafana_datasources_content
    "config/otel-collector/config.yaml"    = local.otel_collector_config_content
    "config/frontend-telemetry/Dockerfile" = file("${path.module}/templates/frontend-telemetry/Dockerfile")
    "config/frontend-telemetry/server.py"  = file("${path.module}/templates/frontend-telemetry/server.py")
  }
  runtime_asset_content_types = {
    "docker-compose.yml"                   = "application/x-yaml"
    "config/logstash.conf"                 = "text/plain"
    "config/nginx.conf"                    = "text/plain"
    "config/prometheus.yml"                = "application/x-yaml"
    "config/grafana-datasources.yml"       = "application/x-yaml"
    "config/otel-collector/config.yaml"    = "application/x-yaml"
    "config/frontend-telemetry/Dockerfile" = "text/plain"
    "config/frontend-telemetry/server.py"  = "text/x-python"
  }

  dedicated_vpc_id             = try(aws_vpc.this[0].id, null)
  dedicated_private_subnet_ids = aws_subnet.private[*].id
  dedicated_public_subnet_ids  = aws_subnet.public[*].id
  existing_vpc_id              = try(data.aws_ssm_parameter.redis_network["VPC_ID"].value, null)
  existing_private_subnet_ids  = try(split(",", data.aws_ssm_parameter.redis_network["PRIVATE_SUBNET_IDS"].value), [])
  existing_public_subnet_ids   = try(split(",", data.aws_ssm_parameter.redis_network["PUBLIC_SUBNET_IDS"].value), [])
  existing_vpc_cidr            = try(data.aws_vpc.existing[0].cidr_block, null)
  existing_runtime_metrics_parameter_values = try(zipmap(
    [for name in data.aws_ssm_parameters_by_path.redis_metrics[0].names : basename(name)],
    data.aws_ssm_parameters_by_path.redis_metrics[0].values
  ), {})

  resolved_vpc_id             = local.use_existing_network ? local.existing_vpc_id : local.dedicated_vpc_id
  resolved_private_subnet_ids = local.use_existing_network ? local.existing_private_subnet_ids : local.dedicated_private_subnet_ids
  resolved_public_subnet_ids  = local.use_existing_network ? local.existing_public_subnet_ids : local.dedicated_public_subnet_ids
  resolved_vpc_cidr           = local.use_existing_network ? local.existing_vpc_cidr : var.vpc_cidr
  resolved_host_subnet_id     = local.use_existing_network ? try(local.existing_public_subnet_ids[0], null) : try(local.dedicated_private_subnet_ids[0], null)
  effective_prometheus_additional_scrape_targets = distinct(compact(concat(
    var.prometheus_additional_scrape_targets,
    local.use_existing_network ? [lookup(local.existing_runtime_metrics_parameter_values, "GHOSTCACHE_API_PROMETHEUS_TARGET", "")] : []
  )))
  effective_prometheus_session_manager_scrape_targets = distinct(compact(concat(
    var.prometheus_session_manager_scrape_targets,
    local.use_existing_network ? [lookup(local.existing_runtime_metrics_parameter_values, "GHOSTCACHE_SESSION_MANAGER_PROMETHEUS_TARGET", "")] : []
  )))
  effective_prometheus_cached_data_manager_scrape_targets = distinct(compact(concat(
    var.prometheus_cached_data_manager_scrape_targets,
    local.use_existing_network ? [lookup(local.existing_runtime_metrics_parameter_values, "GHOSTCACHE_CACHED_DATA_MANAGER_PROMETHEUS_TARGET", "")] : []
  )))
  effective_prometheus_video_transcoder_scrape_targets = distinct(compact(concat(
    var.prometheus_video_transcoder_scrape_targets,
    local.use_existing_network ? [lookup(local.existing_runtime_metrics_parameter_values, "GHOSTCACHE_VIDEO_TRANSCODER_PROMETHEUS_TARGET", "")] : []
  )))
  effective_prometheus_avatar_processor_scrape_targets = distinct(compact(concat(
    var.prometheus_avatar_processor_scrape_targets,
    local.use_existing_network ? [lookup(local.existing_runtime_metrics_parameter_values, "GHOSTCACHE_AVATAR_PROCESSOR_PROMETHEUS_TARGET", "")] : []
  )))
  effective_prometheus_image_processor_scrape_targets = distinct(compact(concat(
    var.prometheus_image_processor_scrape_targets,
    local.use_existing_network ? [lookup(local.existing_runtime_metrics_parameter_values, "GHOSTCACHE_IMAGE_PROCESSOR_PROMETHEUS_TARGET", "")] : []
  )))
  effective_prometheus_audio_transcoder_scrape_targets = distinct(compact(concat(
    var.prometheus_audio_transcoder_scrape_targets,
    local.use_existing_network ? [lookup(local.existing_runtime_metrics_parameter_values, "GHOSTCACHE_AUDIO_TRANSCODER_PROMETHEUS_TARGET", "")] : []
  )))
  effective_prometheus_mindmap_ops_scrape_targets = distinct(compact(concat(
    var.prometheus_mindmap_ops_scrape_targets,
    local.use_existing_network ? [lookup(local.existing_runtime_metrics_parameter_values, "GHOSTCACHE_MINDMAP_OPS_PROMETHEUS_TARGET", "")] : []
  )))
  effective_prometheus_openai_codex_scrape_targets = distinct(compact(concat(
    var.prometheus_openai_codex_scrape_targets,
    local.use_existing_network ? [lookup(local.existing_runtime_metrics_parameter_values, "GHOSTCACHE_OPENAI_CODEX_PROMETHEUS_TARGET", "")] : []
  )))
}
