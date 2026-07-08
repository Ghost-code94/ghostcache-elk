locals {
  # AWS WAF IP sets reject 0.0.0.0/0, so represent all IPv4 as two /1 ranges.
  waf_all_ipv4_cidrs = ["0.0.0.0/1", "128.0.0.0/1"]
  waf_kibana_allowed_cidrs = distinct(flatten([
    for cidr in var.kibana_allowed_cidrs :
    cidr == "0.0.0.0/0" ? local.waf_all_ipv4_cidrs : [cidr]
  ]))
  waf_ingest_allowed_cidrs = distinct(flatten([
    for cidr in var.ingest_allowed_cidrs :
    cidr == "0.0.0.0/0" ? local.waf_all_ipv4_cidrs : [cidr]
  ]))
  waf_grafana_allowed_cidrs = distinct(flatten([
    for cidr in local.effective_grafana_allowed_cidrs :
    cidr == "0.0.0.0/0" ? local.waf_all_ipv4_cidrs : [cidr]
  ]))
  waf_frontend_telemetry_allowed_cidrs = distinct(flatten([
    for cidr in var.frontend_telemetry_allowed_cidrs :
    cidr == "0.0.0.0/0" ? local.waf_all_ipv4_cidrs : [cidr]
  ]))
}

resource "aws_wafv2_ip_set" "kibana" {
  count = local.elk_runtime_enabled && var.enable_waf ? 1 : 0

  name               = "${local.stack_name}-kibana"
  description        = "Networks allowed to access the Kibana user interface"
  scope              = "REGIONAL"
  ip_address_version = "IPV4"
  addresses          = local.waf_kibana_allowed_cidrs
}

resource "aws_wafv2_ip_set" "ingest" {
  count = local.elk_runtime_enabled && var.enable_waf ? 1 : 0

  name               = "${local.stack_name}-ingest"
  description        = "Networks allowed to submit logs to the ingestion endpoint"
  scope              = "REGIONAL"
  ip_address_version = "IPV4"
  addresses          = local.waf_ingest_allowed_cidrs
}

resource "aws_wafv2_ip_set" "grafana" {
  count = local.elk_runtime_enabled && var.enable_waf ? 1 : 0

  name               = "${local.stack_name}-grafana"
  description        = "Networks allowed to access the Grafana user interface"
  scope              = "REGIONAL"
  ip_address_version = "IPV4"
  addresses          = local.waf_grafana_allowed_cidrs
}

resource "aws_wafv2_ip_set" "frontend_telemetry" {
  count = local.elk_runtime_enabled && var.enable_waf ? 1 : 0

  name               = "${local.stack_name}-frontend-telemetry"
  description        = "Networks allowed to submit browser telemetry and OTLP HTTP traces"
  scope              = "REGIONAL"
  ip_address_version = "IPV4"
  addresses          = local.waf_frontend_telemetry_allowed_cidrs
}

resource "aws_wafv2_web_acl" "this" {
  count = local.elk_runtime_enabled && var.enable_waf ? 1 : 0

  name        = local.stack_name
  description = "Restricts ELK UI and ingestion access by path and source network"
  scope       = "REGIONAL"

  default_action {
    block {}
  }

  rule {
    name     = "AllowIngestion"
    priority = 10

    action {
      allow {}
    }

    statement {
      and_statement {
        statement {
          byte_match_statement {
            positional_constraint = "STARTS_WITH"
            search_string         = "/ingest"

            field_to_match {
              uri_path {}
            }

            text_transformation {
              priority = 0
              type     = "NONE"
            }
          }
        }

        statement {
          ip_set_reference_statement {
            arn = aws_wafv2_ip_set.ingest[0].arn
          }
        }
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${local.stack_name}-ingest"
      sampled_requests_enabled   = true
    }
  }

  rule {
    name     = "AllowBrowserTelemetry"
    priority = 15

    action {
      allow {}
    }

    statement {
      and_statement {
        statement {
          or_statement {
            statement {
              byte_match_statement {
                positional_constraint = "STARTS_WITH"
                search_string         = "/browser-telemetry"

                field_to_match {
                  uri_path {}
                }

                text_transformation {
                  priority = 0
                  type     = "NONE"
                }
              }
            }

            statement {
              byte_match_statement {
                positional_constraint = "STARTS_WITH"
                search_string         = "/otlp"

                field_to_match {
                  uri_path {}
                }

                text_transformation {
                  priority = 0
                  type     = "NONE"
                }
              }
            }
          }
        }

        statement {
          ip_set_reference_statement {
            arn = aws_wafv2_ip_set.frontend_telemetry[0].arn
          }
        }
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${local.stack_name}-frontend-telemetry"
      sampled_requests_enabled   = true
    }
  }

  rule {
    name     = "AllowKibana"
    priority = 20

    action {
      allow {}
    }

    statement {
      and_statement {
        statement {
          ip_set_reference_statement {
            arn = aws_wafv2_ip_set.kibana[0].arn
          }
        }

        statement {
          not_statement {
            statement {
              or_statement {
                statement {
                  byte_match_statement {
                    positional_constraint = "STARTS_WITH"
                    search_string         = "/ingest"

                    field_to_match {
                      uri_path {}
                    }

                    text_transformation {
                      priority = 0
                      type     = "NONE"
                    }
                  }
                }

                statement {
                  byte_match_statement {
                    positional_constraint = "STARTS_WITH"
                    search_string         = "/grafana"

                    field_to_match {
                      uri_path {}
                    }

                    text_transformation {
                      priority = 0
                      type     = "NONE"
                    }
                  }
                }

                statement {
                  byte_match_statement {
                    positional_constraint = "STARTS_WITH"
                    search_string         = "/browser-telemetry"

                    field_to_match {
                      uri_path {}
                    }

                    text_transformation {
                      priority = 0
                      type     = "NONE"
                    }
                  }
                }

                statement {
                  byte_match_statement {
                    positional_constraint = "STARTS_WITH"
                    search_string         = "/otlp"

                    field_to_match {
                      uri_path {}
                    }

                    text_transformation {
                      priority = 0
                      type     = "NONE"
                    }
                  }
                }
              }
            }
          }
        }
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${local.stack_name}-kibana"
      sampled_requests_enabled   = true
    }
  }

  rule {
    name     = "AllowGrafana"
    priority = 30

    action {
      allow {}
    }

    statement {
      and_statement {
        statement {
          ip_set_reference_statement {
            arn = aws_wafv2_ip_set.grafana[0].arn
          }
        }

        statement {
          byte_match_statement {
            positional_constraint = "STARTS_WITH"
            search_string         = "/grafana"

            field_to_match {
              uri_path {}
            }

            text_transformation {
              priority = 0
              type     = "NONE"
            }
          }
        }
      }
    }

    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "${local.stack_name}-grafana"
      sampled_requests_enabled   = true
    }
  }

  visibility_config {
    cloudwatch_metrics_enabled = true
    metric_name                = local.stack_name
    sampled_requests_enabled   = true
  }
}

resource "aws_wafv2_web_acl_association" "this" {
  count = local.elk_runtime_enabled && var.enable_waf ? 1 : 0

  resource_arn = aws_lb.this[0].arn
  web_acl_arn  = aws_wafv2_web_acl.this[0].arn
}
