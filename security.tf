resource "aws_security_group" "alb" {
  count       = local.elk_runtime_enabled ? 1 : 0
  name        = "${local.stack_name}-alb"
  description = "Public access to Kibana and the authenticated log ingestion endpoint"
  vpc_id      = local.resolved_vpc_id

  dynamic "ingress" {
    for_each = toset(distinct(concat(var.kibana_allowed_cidrs, local.effective_grafana_allowed_cidrs, var.ingest_allowed_cidrs, var.frontend_telemetry_allowed_cidrs)))
    content {
      description = local.tls_enabled ? "HTTPS clients" : "HTTP clients"
      from_port   = local.tls_enabled ? 443 : 80
      to_port     = local.tls_enabled ? 443 : 80
      protocol    = "tcp"
      cidr_blocks = [ingress.value]
    }
  }

  egress {
    from_port   = 8080
    to_port     = 8080
    protocol    = "tcp"
    cidr_blocks = [local.resolved_vpc_cidr]
  }

  tags = {
    Name = "${local.stack_name}-alb"
  }
}

resource "aws_security_group" "host" {
  count       = local.elk_runtime_enabled ? 1 : 0
  name        = "${local.stack_name}-host"
  description = "ELK host access from the ALB and optional administrative CIDRs"
  vpc_id      = local.resolved_vpc_id

  ingress {
    description     = "Reverse proxy from ALB"
    from_port       = 8080
    to_port         = 8080
    protocol        = "tcp"
    security_groups = [aws_security_group.alb[0].id]
  }

  ingress {
    description = "Reverse proxy from shared VPC ingress"
    from_port   = 8080
    to_port     = 8080
    protocol    = "tcp"
    cidr_blocks = [local.resolved_vpc_cidr]
  }

  ingress {
    description = "OTLP gRPC from services in the VPC"
    from_port   = 4317
    to_port     = 4317
    protocol    = "tcp"
    cidr_blocks = [local.resolved_vpc_cidr]
  }

  ingress {
    description = "OTLP HTTP from services in the VPC"
    from_port   = 4318
    to_port     = 4318
    protocol    = "tcp"
    cidr_blocks = [local.resolved_vpc_cidr]
  }

  dynamic "ingress" {
    for_each = toset(var.ssh_allowed_cidrs)
    content {
      description = "Optional SSH administration"
      from_port   = 22
      to_port     = 22
      protocol    = "tcp"
      cidr_blocks = [ingress.value]
    }
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "${local.stack_name}-host"
  }
}
