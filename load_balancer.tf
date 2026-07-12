resource "aws_lb" "this" {
  count              = local.elk_runtime_enabled ? 1 : 0
  name               = substr("${local.stack_name}-alb", 0, 32)
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb[0].id]
  subnets            = local.resolved_public_subnet_ids

  enable_deletion_protection = var.enable_alb_deletion_protection

  tags = {
    Name = "${local.stack_name}-alb"
  }
}

resource "aws_lb_target_group" "proxy" {
  count       = local.elk_runtime_enabled ? 1 : 0
  name        = substr("${local.stack_name}-proxy", 0, 32)
  port        = 8080
  protocol    = "HTTP"
  target_type = "instance"
  vpc_id      = local.resolved_vpc_id

  health_check {
    enabled             = true
    path                = "/healthz"
    matcher             = "200"
    healthy_threshold   = 2
    unhealthy_threshold = 3
    interval            = 30
    timeout             = 5
  }

  deregistration_delay = 30

  tags = {
    Name = "${local.stack_name}-proxy"
  }
}

resource "aws_lb_target_group_attachment" "proxy" {
  count            = local.elk_runtime_enabled ? 1 : 0
  target_group_arn = aws_lb_target_group.proxy[0].arn
  target_id        = aws_instance.elk[0].id
  port             = 8080
}

resource "aws_lb_listener" "http" {
  count = local.elk_runtime_enabled && !local.tls_enabled ? 1 : 0

  load_balancer_arn = aws_lb.this[0].arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.proxy[0].arn
  }
}

resource "aws_lb_listener" "https" {
  count = local.elk_runtime_enabled && local.tls_enabled ? 1 : 0

  load_balancer_arn = aws_lb.this[0].arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  certificate_arn   = local.effective_certificate_arn

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.proxy[0].arn
  }

  lifecycle {
    precondition {
      condition     = var.hostname != ""
      error_message = "hostname is required when certificate_arn enables HTTPS."
    }
    precondition {
      condition     = trimspace(local.effective_certificate_arn) != ""
      error_message = "An effective ACM certificate ARN is required for the HTTPS listener."
    }
  }
}
