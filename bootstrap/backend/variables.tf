variable "aws_region" {
  description = "AWS region for the Terraform backend resources."
  type        = string
  default     = "us-east-1"
}

variable "name_prefix" {
  description = "Prefix used for backend resource names."
  type        = string
  default     = "ghostcache"

  validation {
    condition     = can(regex("^[a-z0-9-]+$", var.name_prefix))
    error_message = "name_prefix must contain only lowercase letters, numbers, and hyphens."
  }
}

variable "environment" {
  description = "Environment used in backend resource names."
  type        = string
  default     = "production"

  validation {
    condition     = can(regex("^[a-z0-9-]+$", var.environment))
    error_message = "environment must contain only lowercase letters, numbers, and hyphens."
  }
}

variable "state_bucket_name" {
  description = "Optional globally unique S3 bucket name for Terraform state. Defaults to an account-derived name."
  type        = string
  default     = ""
}

variable "lock_table_name" {
  description = "Optional DynamoDB table name for Terraform state locking. Defaults to an account-derived name."
  type        = string
  default     = ""
}

variable "tags" {
  description = "Additional tags applied to backend resources."
  type        = map(string)
  default     = {}
}
