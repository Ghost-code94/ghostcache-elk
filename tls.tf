resource "aws_acm_certificate" "elk" {
  count = local.managed_acm_certificate_enabled ? 1 : 0

  domain_name       = trimspace(var.hostname)
  validation_method = "DNS"

  lifecycle {
    create_before_destroy = true
  }

  tags = {
    Name = trimspace(var.hostname)
  }
}

resource "cloudflare_record" "certificate_validation" {
  count = local.managed_acm_certificate_enabled ? 1 : 0

  zone_id = var.cloudflare_zone_id
  name    = trimsuffix(one(aws_acm_certificate.elk[0].domain_validation_options).resource_record_name, ".")
  type    = one(aws_acm_certificate.elk[0].domain_validation_options).resource_record_type
  content = trimsuffix(one(aws_acm_certificate.elk[0].domain_validation_options).resource_record_value, ".")
  ttl     = 60
  proxied = false

  lifecycle {
    precondition {
      condition     = trimspace(var.cloudflare_zone_id) != ""
      error_message = "cloudflare_zone_id is required to DNS-validate the managed ACM certificate."
    }
  }
}

resource "aws_acm_certificate_validation" "elk" {
  count = local.managed_acm_certificate_enabled ? 1 : 0

  certificate_arn         = aws_acm_certificate.elk[0].arn
  validation_record_fqdns = [one(aws_acm_certificate.elk[0].domain_validation_options).resource_record_name]

  depends_on = [cloudflare_record.certificate_validation]
}
