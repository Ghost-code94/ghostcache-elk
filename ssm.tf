locals {
  elk_ssm_parameter_values = {
    INGEST_URL      = "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this.dns_name}/ingest"
    INGEST_USERNAME = "log_ingest"
    KIBANA_URL      = "${local.public_scheme}://${var.hostname != "" ? var.hostname : aws_lb.this.dns_name}"
  }

  elk_ssm_secure_parameter_values = {
    INGEST_PASSWORD = random_password.ingest.result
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
