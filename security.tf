resource "aws_security_group" "alb" {
  name        = "${local.stack_name}-alb"
  description = "Public access to Kibana and the authenticated log ingestion endpoint"
  vpc_id      = aws_vpc.this.id

  dynamic "ingress" {
    for_each = toset(distinct(concat(var.kibana_allowed_cidrs, var.ingest_allowed_cidrs)))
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
    cidr_blocks = [var.vpc_cidr]
  }

  tags = {
    Name = "${local.stack_name}-alb"
  }
}

resource "aws_security_group" "host" {
  name        = "${local.stack_name}-host"
  description = "ELK host access from the ALB and optional administrative CIDRs"
  vpc_id      = aws_vpc.this.id

  ingress {
    description     = "Reverse proxy from ALB"
    from_port       = 8080
    to_port         = 8080
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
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
