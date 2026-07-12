check "resource_name_length" {
  assert {
    condition     = length(local.stack_name) <= 48
    error_message = "name_prefix and environment produce resource names that are too long; keep the combined stack name at 48 characters or fewer."
  }
}

check "public_https_url_has_hostname" {
  assert {
    condition     = !(local.elk_runtime_enabled && local.requested_public_url_scheme == "https" && trimspace(var.hostname) == "")
    error_message = "public_url_scheme=https requires hostname so exported HTTPS telemetry URLs resolve to a real public name."
  }
}

check "https_frontend_origins_need_https_telemetry" {
  assert {
    condition = (
      !local.elk_runtime_enabled ||
      local.public_scheme == "https" ||
      length([for origin in var.frontend_telemetry_allowed_origins : origin if startswith(lower(origin), "https://")]) == 0
    )
    error_message = "frontend_telemetry_allowed_origins contains HTTPS origins, but ELK exports HTTP browser telemetry URLs. Provide certificate_arn or set public_url_scheme=https behind an external TLS proxy."
  }
}

check "single_public_dns_provider" {
  assert {
    condition     = !(var.create_route53_record && var.create_cloudflare_record)
    error_message = "Enable only one ELK public DNS manager: create_route53_record or create_cloudflare_record."
  }
}

check "cloudflare_proxied_record_exports_https" {
  assert {
    condition     = !(local.elk_runtime_enabled && var.create_cloudflare_record && var.cloudflare_record_proxied && local.public_scheme != "https")
    error_message = "Cloudflare proxied ELK DNS should export HTTPS URLs. Provide certificate_arn or set public_url_scheme=https."
  }
}
