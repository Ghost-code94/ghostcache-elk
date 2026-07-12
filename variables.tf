variable "aws_region" {
  description = "AWS region for the ELK deployment."
  type        = string
  default     = "us-east-1"
}

variable "name_prefix" {
  description = "Prefix used for resource names."
  type        = string
  default     = "ghostcache"

  validation {
    condition     = can(regex("^[a-z0-9-]+$", var.name_prefix))
    error_message = "name_prefix must contain only lowercase letters, numbers, and hyphens."
  }
}

variable "environment" {
  description = "Deployment environment."
  type        = string
  default     = "production"

  validation {
    condition     = can(regex("^[a-z0-9-]+$", var.environment))
    error_message = "environment must contain only lowercase letters, numbers, and hyphens."
  }
}

variable "enable_runtime_gate" {
  description = "Whether to create the ELK runtime infrastructure. When false, placeholder SSM parameters are still maintained for downstream stacks."
  type        = bool
  default     = true
}

variable "use_redis_network_from_ssm" {
  description = "Deploy the ELK runtime into the REDIS-managed VPC and subnets resolved from SSM instead of creating a dedicated VPC."
  type        = bool
  default     = false
}

variable "redis_network_name_prefix" {
  description = "Name prefix used by the REDIS stack when publishing network IDs to SSM."
  type        = string
  default     = "ghostcache"
}

variable "redis_network_environment" {
  description = "Environment used by the REDIS stack when publishing network IDs to SSM."
  type        = string
  default     = "dev"
}

variable "vpc_cidr" {
  description = "CIDR for the dedicated observability VPC."
  type        = string
  default     = "10.60.0.0/16"
}

variable "public_subnet_cidrs" {
  description = "Two public subnet CIDRs for the ALB and NAT gateway."
  type        = list(string)
  default     = ["10.60.1.0/24", "10.60.2.0/24"]

  validation {
    condition     = length(var.public_subnet_cidrs) == 2
    error_message = "Exactly two public subnet CIDRs are required."
  }
}

variable "private_subnet_cidrs" {
  description = "Two private subnet CIDRs for the ELK host."
  type        = list(string)
  default     = ["10.60.11.0/24", "10.60.12.0/24"]

  validation {
    condition     = length(var.private_subnet_cidrs) == 2
    error_message = "Exactly two private subnet CIDRs are required."
  }
}

variable "instance_type" {
  description = "x86_64 EC2 instance type for the single-node ELK host."
  type        = string
  default     = "m7i.large"

  validation {
    condition     = !can(regex("^[a-z]+[0-9]+g\\.", var.instance_type))
    error_message = "The bootstrap and pinned AMI are x86_64; choose a non-Graviton instance type."
  }
}

variable "root_volume_size_gib" {
  description = "Encrypted gp3 root volume size. Elasticsearch data is stored here."
  type        = number
  default     = 200

  validation {
    condition     = var.root_volume_size_gib >= 100
    error_message = "Use at least 100 GiB for an ELK deployment."
  }
}

variable "root_volume_iops" {
  description = "gp3 provisioned IOPS."
  type        = number
  default     = 3000
}

variable "root_volume_throughput" {
  description = "gp3 throughput in MiB/s."
  type        = number
  default     = 125
}

variable "elastic_stack_version" {
  description = "Pinned Elasticsearch, Kibana, and Logstash image version."
  type        = string
  default     = "8.19.4"
}

variable "elastic_java_heap" {
  description = "Elasticsearch JVM heap. Keep this at or below half of instance memory."
  type        = string
  default     = "2g"
}

variable "logstash_java_heap" {
  description = "Logstash JVM heap."
  type        = string
  default     = "1g"
}

variable "certificate_arn" {
  description = "Optional ACM certificate ARN. When empty, the standalone stack uses HTTP."
  type        = string
  default     = ""
}

variable "hostname" {
  description = "Optional public hostname, for example elk.ghostcache.app. The ALB DNS name is used when empty."
  type        = string
  default     = ""
}

variable "public_url_scheme" {
  description = "Optional scheme to publish in SSM endpoint URLs. Leave empty to derive it from certificate_arn. Set to https when TLS is terminated by an external proxy in front of the ELK ALB."
  type        = string
  default     = ""

  validation {
    condition     = contains(["", "http", "https"], lower(trimspace(var.public_url_scheme)))
    error_message = "public_url_scheme must be empty, http, or https."
  }
}

variable "create_route53_record" {
  description = "Create a Route53 alias record. Leave false when DNS is managed by Cloudflare."
  type        = bool
  default     = false
}

variable "route53_zone_id" {
  description = "Route53 hosted zone ID when create_route53_record is true."
  type        = string
  default     = ""
}

variable "create_cloudflare_record" {
  description = "Create a Cloudflare CNAME record from hostname to the ELK ALB DNS name."
  type        = bool
  default     = false
}

variable "cloudflare_zone_id" {
  description = "Cloudflare zone ID that owns hostname when create_cloudflare_record is true."
  type        = string
  default     = ""
}

variable "cloudflare_api_token" {
  description = "Cloudflare API token. Leave empty to use CLOUDFLARE_API_TOKEN from the environment."
  type        = string
  default     = ""
  sensitive   = true
}

variable "cloudflare_record_proxied" {
  description = "Whether Cloudflare should proxy the ELK hostname. Keep true when Cloudflare terminates HTTPS for an HTTP ELK ALB origin."
  type        = bool
  default     = true
}

variable "kibana_allowed_cidrs" {
  description = "IPv4 CIDRs allowed to reach Kibana through the ALB."
  type        = list(string)

  validation {
    condition     = alltrue([for cidr in var.kibana_allowed_cidrs : can(cidrnetmask(cidr))])
    error_message = "Every Kibana access CIDR must be a valid IPv4 CIDR."
  }
}

variable "ingest_allowed_cidrs" {
  description = "IPv4 CIDRs allowed to POST logs to /ingest. Authentication is also required."
  type        = list(string)

  validation {
    condition     = alltrue([for cidr in var.ingest_allowed_cidrs : can(cidrnetmask(cidr))])
    error_message = "Every ingestion CIDR must be a valid IPv4 CIDR."
  }
}

variable "grafana_allowed_cidrs" {
  description = "Optional IPv4 CIDRs allowed to reach Grafana through the ALB. Defaults to kibana_allowed_cidrs when empty."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for cidr in var.grafana_allowed_cidrs : can(cidrnetmask(cidr))])
    error_message = "Every Grafana access CIDR must be a valid IPv4 CIDR."
  }
}

variable "frontend_telemetry_allowed_cidrs" {
  description = "IPv4 CIDRs allowed to submit browser telemetry to /browser-telemetry and /otlp. Use 0.0.0.0/0 for public browser clients, preferably with HTTPS enabled."
  type        = list(string)
  default     = ["0.0.0.0/0"]

  validation {
    condition     = alltrue([for cidr in var.frontend_telemetry_allowed_cidrs : can(cidrnetmask(cidr))])
    error_message = "Every frontend telemetry access CIDR must be a valid IPv4 CIDR."
  }
}

variable "frontend_telemetry_allowed_origins" {
  description = "Browser origins allowed to POST frontend telemetry and OTLP HTTP traces through the public ELK proxy."
  type        = list(string)
  default     = ["https://ghostcache.app", "https://www.ghostcache.app", "https://aws-dev.ghostcache.app", "http://localhost:3000", "http://127.0.0.1:3000"]

  validation {
    condition     = length(var.frontend_telemetry_allowed_origins) > 0
    error_message = "At least one frontend telemetry allowed origin is required."
  }
}

variable "otel_collector_version" {
  description = "Pinned OpenTelemetry Collector Contrib image version."
  type        = string
  default     = "0.114.0"
}

variable "jaeger_version" {
  description = "Pinned Jaeger all-in-one image version used for trace storage and query UI."
  type        = string
  default     = "1.62.0"
}

variable "ssh_allowed_cidrs" {
  description = "Optional IPv4 CIDRs allowed to SSH to the host. Prefer SSM and leave empty."
  type        = list(string)
  default     = []
}

variable "ssh_key_name" {
  description = "Optional EC2 key pair name. Prefer SSM Session Manager."
  type        = string
  default     = null
}

variable "snapshot_bucket_name" {
  description = "Optional globally unique S3 bucket name for Elasticsearch snapshots. Defaults to an account-derived name."
  type        = string
  default     = ""
}

variable "snapshot_retention_days" {
  description = "Days before S3 snapshot objects expire."
  type        = number
  default     = 30
}

variable "prometheus_retention_time" {
  description = "Prometheus local retention period."
  type        = string
  default     = "7d"
}

variable "alertmanager_version" {
  description = "Pinned Prometheus Alertmanager container image tag."
  type        = string
  default     = "v0.28.1"
}

variable "alertmanager_slack_warning_webhook_ssm_parameter_name" {
  description = "SecureString SSM parameter name containing the Slack webhook URL for warning alerts. Defaults to /<name_prefix>/<environment>/elk/ALERTMANAGER_SLACK_WARNING_WEBHOOK_URL."
  type        = string
  default     = ""
}

variable "alertmanager_slack_critical_webhook_ssm_parameter_name" {
  description = "SecureString SSM parameter name containing the Slack webhook URL for critical alerts. Defaults to /<name_prefix>/<environment>/elk/ALERTMANAGER_SLACK_CRITICAL_WEBHOOK_URL."
  type        = string
  default     = ""
}

variable "prometheus_additional_scrape_targets" {
  description = "Additional host:port Prometheus scrape targets reachable from the observability host. These are scraped as the ghostcache-api job for backwards compatibility."
  type        = list(string)
  default     = []
}

variable "prometheus_session_manager_scrape_targets" {
  description = "Session manager host:port Prometheus scrape targets reachable from the observability host."
  type        = list(string)
  default     = []
}

variable "prometheus_cached_data_manager_scrape_targets" {
  description = "Cached data manager host:port Prometheus scrape targets reachable from the observability host."
  type        = list(string)
  default     = []
}

variable "prometheus_video_transcoder_scrape_targets" {
  description = "Video transcoder host:port Prometheus scrape targets reachable from the observability host."
  type        = list(string)
  default     = []
}

variable "prometheus_avatar_processor_scrape_targets" {
  description = "Avatar processor host:port Prometheus scrape targets reachable from the observability host."
  type        = list(string)
  default     = []
}

variable "prometheus_image_processor_scrape_targets" {
  description = "Image processor host:port Prometheus scrape targets reachable from the observability host."
  type        = list(string)
  default     = []
}

variable "prometheus_audio_transcoder_scrape_targets" {
  description = "Audio transcoder host:port Prometheus scrape targets reachable from the observability host."
  type        = list(string)
  default     = []
}

variable "prometheus_mindmap_ops_scrape_targets" {
  description = "Mindmap ops host:port Prometheus scrape targets reachable from the observability host."
  type        = list(string)
  default     = []
}

variable "prometheus_openai_codex_scrape_targets" {
  description = "OpenAI Codex gateway host:port Prometheus scrape targets reachable from the observability host."
  type        = list(string)
  default     = []
}

variable "enable_alb_deletion_protection" {
  description = "Protect the public ALB from accidental Terraform deletion."
  type        = bool
  default     = false
}

variable "enable_waf" {
  description = "Use AWS WAF to enforce separate source CIDRs for Kibana, Grafana, log ingestion, browser telemetry, and browser OTLP traces."
  type        = bool
  default     = true
}

variable "tags" {
  description = "Additional tags applied to resources."
  type        = map(string)
  default     = {}
}
