locals {
  elk_ssm_parameter_values = {
    INGEST_URL             = local.ingest_url
    INGEST_USERNAME        = local.default_ingest_user
    KIBANA_URL             = local.kibana_url
    KIBANA_USERNAME        = local.default_kibana_user
    GRAFANA_URL            = local.grafana_url
    GRAFANA_USERNAME       = local.default_grafana_user
    FRONTEND_TELEMETRY_URL = local.frontend_telemetry_url
    OTLP_HTTP_ENDPOINT     = local.otlp_http_endpoint
    OTLP_GRPC_ENDPOINT     = local.otlp_grpc_endpoint
    JAEGER_URL             = local.jaeger_url
    HOST_SECURITY_GROUP_ID = local.elk_runtime_enabled ? aws_security_group.host[0].id : local.default_placeholder_password
  }

  elk_ssm_secure_parameter_values = {
    INGEST_PASSWORD  = local.elk_runtime_enabled ? random_password.ingest[0].result : local.default_placeholder_password
    KIBANA_PASSWORD  = local.elk_runtime_enabled ? random_password.elastic[0].result : local.default_placeholder_password
    GRAFANA_PASSWORD = local.elk_runtime_enabled ? random_password.grafana_admin[0].result : local.default_placeholder_password
  }

  elk_ssm_parameter_names = {
    for key in keys(local.elk_ssm_parameter_values) :
    key => "/${var.name_prefix}/${var.environment}/elk/${key}"
  }

  elk_ssm_secure_parameter_names = {
    for key in keys(local.elk_ssm_secure_parameter_values) :
    key => "/${var.name_prefix}/${var.environment}/elk/${key}"
  }
}

resource "aws_ssm_parameter" "elk" {
  for_each = local.elk_ssm_parameter_values

  name        = local.elk_ssm_parameter_names[each.key]
  description = "Ghostcache ELK exported parameter ${each.key}"
  type        = "String"
  value       = each.value
  tier        = "Standard"

  tags = merge(local.common_tags, {
    Name = local.elk_ssm_parameter_names[each.key]
  })
}

resource "aws_ssm_parameter" "elk_secure" {
  for_each = local.elk_ssm_secure_parameter_values

  name        = local.elk_ssm_secure_parameter_names[each.key]
  description = "Ghostcache ELK exported secure parameter ${each.key}"
  type        = "SecureString"
  value       = each.value
  tier        = "Standard"

  tags = merge(local.common_tags, {
    Name = local.elk_ssm_secure_parameter_names[each.key]
  })
}
