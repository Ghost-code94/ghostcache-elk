# Terraform backend bootstrap

This stack creates the dedicated AWS backend for the main ELK Terraform:

- one encrypted, versioned, private S3 bucket for state;
- one DynamoDB table for state locking.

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
  -backend-config="dynamodb_table=REPLACE_LOCK_TABLE"
```

## Why a lock table exists

Terraform state is a single shared document. If two applies run at the same
time, each process can read the same old state, make different changes, and
then overwrite each other.

The DynamoDB table prevents that. Before Terraform modifies remote state, it
tries to create a lock row in the table. If another run already holds the
lock, the new run waits or fails instead of corrupting state.

In practical terms, the lock table protects you from:

- a manual local `terraform apply` colliding with a GitHub Actions apply;
- two GitHub workflow runs overlapping;
- interrupted runs leaving uncertainty about whether state is safe to write.

The lock table does not store your infrastructure state itself. The state lives
in S3. The DynamoDB table only coordinates exclusive write access to that
state.
