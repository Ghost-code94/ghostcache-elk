resource "random_password" "elastic" {
  length           = 32
  special          = true
  override_special = "_-"
}

resource "random_password" "kibana_system" {
  length           = 32
  special          = true
  override_special = "_-"
}

resource "random_password" "ingest" {
  length           = 32
  special          = true
  override_special = "_-"
}

resource "random_password" "kibana_security_key" {
  length  = 48
  special = false
}

resource "random_password" "kibana_saved_objects_key" {
  length  = 48
  special = false
}

resource "random_password" "kibana_reporting_key" {
  length  = 48
  special = false
}

resource "aws_secretsmanager_secret" "credentials" {
  name                    = "${local.stack_name}/credentials"
  recovery_window_in_days = 0

  tags = {
    Name = "${local.stack_name}-credentials"
  }
}

resource "aws_secretsmanager_secret_version" "credentials" {
  secret_id = aws_secretsmanager_secret.credentials.id
  secret_string = jsonencode({
    elastic_username         = "elastic"
    elastic_password         = random_password.elastic.result
    kibana_system_username   = "kibana_system"
    kibana_system_password   = random_password.kibana_system.result
    ingest_username          = "log_ingest"
    ingest_password          = random_password.ingest.result
    kibana_security_key      = random_password.kibana_security_key.result
    kibana_saved_objects_key = random_password.kibana_saved_objects_key.result
    kibana_reporting_key     = random_password.kibana_reporting_key.result
  })
}
