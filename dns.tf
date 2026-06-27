resource "aws_route53_record" "this" {
  count = local.elk_runtime_enabled && var.create_route53_record ? 1 : 0

  zone_id = var.route53_zone_id
  name    = var.hostname
  type    = "A"

  alias {
    name                   = aws_lb.this[0].dns_name
    zone_id                = aws_lb.this[0].zone_id
    evaluate_target_health = true
  }

  lifecycle {
    precondition {
      condition     = var.route53_zone_id != ""
      error_message = "route53_zone_id is required when create_route53_record is true."
    }
    precondition {
      condition     = var.hostname != ""
      error_message = "hostname is required when create_route53_record is true."
    }
  }
}
