data "aws_ami" "amazon_linux_2023" {
  count       = local.elk_runtime_enabled ? 1 : 0
  most_recent = true
  owners      = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-2023.*-x86_64"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

resource "aws_instance" "elk" {
  count                  = local.elk_runtime_enabled ? 1 : 0
  ami                    = data.aws_ami.amazon_linux_2023[0].id
  instance_type          = var.instance_type
  subnet_id              = local.resolved_host_subnet_id
  vpc_security_group_ids = [aws_security_group.host[0].id]
  iam_instance_profile   = aws_iam_instance_profile.host[0].name
  key_name               = var.ssh_key_name

  user_data_replace_on_change = true
  user_data = templatefile("${path.module}/templates/user-data.sh.tftpl", {
    aws_region                                             = var.aws_region
    credentials_secret_arn                                 = aws_secretsmanager_secret.credentials[0].arn
    dashboard_assets_bucket                                = aws_s3_bucket.dashboard_assets[0].bucket
    dashboard_assets_prefix                                = local.dashboard_assets_prefix
    alertmanager_slack_warning_webhook_ssm_parameter_name  = local.alertmanager_slack_warning_webhook_ssm_parameter_name
    alertmanager_slack_critical_webhook_ssm_parameter_name = local.alertmanager_slack_critical_webhook_ssm_parameter_name
  })

  root_block_device {
    encrypted   = true
    volume_type = "gp3"
    volume_size = var.root_volume_size_gib
    iops        = var.root_volume_iops
    throughput  = var.root_volume_throughput

    tags = {
      Name = "${local.stack_name}-data"
    }
  }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 2
  }

  monitoring = true

  tags = {
    Name = local.stack_name
  }

  depends_on = [
    aws_secretsmanager_secret_version.credentials,
    aws_iam_role_policy.host,
    aws_iam_role_policy_attachment.ssm,
    aws_s3_object.dashboard_assets,
    aws_s3_object.runtime_assets
  ]
}
