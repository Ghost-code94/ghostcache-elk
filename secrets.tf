resource "random_password" "elastic" {
  count            = local.elk_runtime_enabled ? 1 : 0
  length           = 32
  special          = true
  override_special = "_-"
}

resource "random_password" "kibana_system" {
  count            = local.elk_runtime_enabled ? 1 : 0
  length           = 32
  special          = true
  override_special = "_-"
}

resource "random_password" "ingest" {
  count            = local.elk_runtime_enabled ? 1 : 0
  length           = 32
  special          = true
  override_special = "_-"
}

resource "random_password" "kibana_security_key" {
  count   = local.elk_runtime_enabled ? 1 : 0
  length  = 48
  special = false
}

resource "random_password" "kibana_saved_objects_key" {
  count   = local.elk_runtime_enabled ? 1 : 0
  length  = 48
  special = false
}

resource "random_password" "kibana_reporting_key" {
  count   = local.elk_runtime_enabled ? 1 : 0
  length  = 48
  special = false
}

resource "random_password" "grafana_admin" {
  count            = local.elk_runtime_enabled ? 1 : 0
  length           = 32
  special          = true
  override_special = "_-"
}

resource "aws_secretsmanager_secret" "credentials" {
  count                   = local.elk_runtime_enabled ? 1 : 0
  name                    = "${local.stack_name}/credentials"
  recovery_window_in_days = 0

  tags = {
    Name = "${local.stack_name}-credentials"
  }
}

resource "aws_secretsmanager_secret_version" "credentials" {
  count     = local.elk_runtime_enabled ? 1 : 0
  secret_id = aws_secretsmanager_secret.credentials[0].id
  secret_string = jsonencode({
    elastic_username         = "elastic"
    elastic_password         = random_password.elastic[0].result
    kibana_system_username   = "kibana_system"
    kibana_system_password   = random_password.kibana_system[0].result
    ingest_username          = "log_ingest"
    ingest_password          = random_password.ingest[0].result
    kibana_security_key      = random_password.kibana_security_key[0].result
    kibana_saved_objects_key = random_password.kibana_saved_objects_key[0].result
    kibana_reporting_key     = random_password.kibana_reporting_key[0].result
    grafana_admin_username   = local.default_grafana_user
    grafana_admin_password   = random_password.grafana_admin[0].result
  })
}
