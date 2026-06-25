check "resource_name_length" {
  assert {
    condition     = length(local.stack_name) <= 48
    error_message = "name_prefix and environment produce resource names that are too long; keep the combined stack name at 48 characters or fewer."
  }
}

