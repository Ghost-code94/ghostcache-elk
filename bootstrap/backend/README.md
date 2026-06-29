# Terraform backend bootstrap

This stack creates the dedicated AWS backend for the main ELK Terraform:

- one encrypted, versioned, private S3 bucket for state.

## Usage

```bash
cd bootstrap/backend
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform apply
```

Then use the outputs to initialize the main ELK stack:

```bash
cd ../..
terraform init \
  -backend-config="bucket=REPLACE_BUCKET" \
  -backend-config="key=ghostcache/elk/terraform.tfstate" \
  -backend-config="region=us-east-1" \
  -backend-config="encrypt=true" \
  -backend-config="use_lockfile=true"
```
