provider "aws" {
  region = var.aws_region

  default_tags {
    tags = local.common_tags
  }
}

provider "cloudflare" {
  api_token = trimspace(var.cloudflare_api_token) != "" ? var.cloudflare_api_token : null
}

