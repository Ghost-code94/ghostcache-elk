# Ghostcache self-hosted ELK on AWS

Terraform for a self-hosted Elasticsearch, Logstash, and Kibana deployment on
AWS.

## Architecture

```text
Internet log shippers, browser clients, app services, and operators
                 |
          HTTP 80 or HTTPS 443
                 |
        AWS Application Load Balancer + WAF
                 |
          private EC2 instance
          |                   |
   Nginx proxy :8080    OTLP :4317/:4318 from VPC services
          |                   |
  UI, /ingest, /browser-telemetry, /otlp, /jaeger
          |                   |
  Kibana, Grafana, Logstash, frontend telemetry, OTel Collector, Jaeger
          |                   |
       Elasticsearch <--------+
          |
  Prometheus and Alertmanager scrape metrics and send alerts
```

The deployment includes:

- a dedicated VPC with two public and two private subnets;
- one NAT gateway for private-host image pulls and AWS API access;
- one private Amazon Linux 2023 EC2 instance;
- Docker Compose running Elasticsearch, Kibana, Logstash, Nginx, Prometheus,
  Alertmanager, Grafana, Jaeger, OpenTelemetry Collector, and the frontend
  telemetry collector;
- an internet-facing ALB that works over HTTP without external DNS or
  certificates;
- optional HTTPS using an existing ACM certificate;
- an AWS WAF policy enforcing separate source networks for Kibana, Grafana,
  `/ingest`, browser telemetry, and browser OTLP traces;
- Basic authentication on `POST /ingest`;
- CORS-restricted browser telemetry endpoints at `/browser-telemetry` and
  `/otlp/v1/traces`;
- private OTLP gRPC and HTTP listener ports for services inside the VPC;
- Elasticsearch, Kibana, and Grafana authentication;
- generated credentials stored in AWS Secrets Manager;
- downstream observability endpoint contracts exported to AWS SSM Parameter
  Store;
- encrypted gp3 storage;
- SSM Session Manager administration without SSH;
- an encrypted S3 snapshot repository and daily Snapshot Lifecycle Management
  policy.

## Deployment profile

This is intentionally a single-node initial deployment. It is appropriate for
early production monitoring where cost and operational simplicity matter more
than zero-downtime observability.

It is not highly available. The application remains available if ELK is down,
because monitoring is not placed in the request path. Log shippers must buffer
and retry.

Before treating this as a critical production logging platform, move to:

- three dedicated Elasticsearch nodes across Availability Zones;
- separate Kibana and Logstash instances or ECS services;
- automated Snapshot Lifecycle Management to S3;
- tested restore procedures;
- redundant NAT gateways or VPC endpoints;
- a deployment mechanism that replaces hosts without replacing data.

## Prerequisites

- Terraform 1.8.5 or later;
- AWS credentials with permissions for VPC, EC2, ALB, IAM, S3, Secrets
  Manager, WAF, and Route53 if enabled.

No REDIS Terraform state, pre-existing VPC, DNS zone, certificate, SSH key, or
manually created secret is required. With only AWS credentials and the required
CIDR variables, the stack applies using the generated ALB HTTP endpoint.

When you want ELK to run inside the REDIS AWS network instead of creating a
dedicated VPC, set `use_redis_network_from_ssm=true` and point
`redis_network_name_prefix` / `redis_network_environment` at the REDIS SSM
contract. In that mode ELK reads:

- `/<redis_network_name_prefix>/<redis_network_environment>/runtime/network/VPC_ID`
- `/<redis_network_name_prefix>/<redis_network_environment>/runtime/network/PRIVATE_SUBNET_IDS`
- `/<redis_network_name_prefix>/<redis_network_environment>/runtime/network/PUBLIC_SUBNET_IDS`

and deploys the ELK host into the first REDIS public subnet so bootstrap does
not depend on a REDIS NAT gateway being present.

## Deploy

```bash
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars.

terraform init
terraform plan
terraform apply
```

If you want a dedicated AWS remote backend first, bootstrap it from
[`bootstrap/backend`](</Users/ghost/Founder/ghostcacheApp/ghostcache-elk/bootstrap/backend/README.md>).
That creates a separate S3 state bucket for this repo.

The default standalone endpoint is HTTP so the stack can be created without an
external certificate or DNS dependency. Do not send production credentials or
logs over that endpoint. For production ingestion, provide `certificate_arn`
and `hostname`; Terraform will switch the ALB listener and outputs to HTTPS.

If HTTPS is terminated outside this Terraform-managed ALB, for example by
Cloudflare in front of an HTTP origin, set `hostname` and
`public_url_scheme = "https"` so `FRONTEND_TELEMETRY_URL` and
`OTLP_HTTP_ENDPOINT` are exported as browser-safe HTTPS URLs. Without that, an
HTTPS frontend will block browser telemetry as mixed content.

Terraform can manage the Cloudflare DNS record for you. Set `hostname`,
`create_cloudflare_record = true`, and `cloudflare_zone_id`; Terraform will
create or update the CNAME to the current ALB DNS name after every rebuild.
When Cloudflare DNS management is enabled and `certificate_arn` is empty,
Terraform also requests an ACM certificate for `hostname`, creates the
Cloudflare DNS validation record, and serves the ALB over HTTPS so Cloudflare
Full/Strict mode can reach the origin. The managed certificate and its
Cloudflare validation record are intentionally kept outside the runtime gate so
runtime teardown does not force ACM to revalidate on every rebuild. If
Cloudflare proxying causes ingestion constraints, set
`cloudflare_record_proxied = false` or use a separate ingestion hostname.

The GitHub Actions plan, apply, and destroy workflows read the Cloudflare DNS
settings from SSM under `/<name_prefix>/<environment>/elk/`: `HOSTNAME`,
`PUBLIC_URL_SCHEME`, `CREATE_CLOUDFLARE_RECORD`, `CLOUDFLARE_ZONE_ID`,
`CLOUDFLARE_RECORD_PROXIED`, and SecureString `CLOUDFLARE_API_TOKEN`.

When Cloudflare proxying is enabled, AWS WAF sees Cloudflare egress addresses,
not the original client address. In that configuration, allow the relevant
Cloudflare address ranges in WAF and enforce operator identity with Cloudflare
Access. For the simplest first deployment, use a DNS-only hostname and narrow
operator CIDRs.

## Credentials

Terraform outputs the Secrets Manager ARN, not the passwords. Retrieve them
with:

```bash
aws secretsmanager get-secret-value \
  --secret-id "$(terraform output -raw credentials_secret_arn)" \
  --query SecretString \
  --output text | jq
```

Use:

- `elastic_username` and `elastic_password` to sign in to Kibana;
- `ingest_username` and `ingest_password` for `/ingest`.

The stack also exports the ingestion endpoint and credentials into AWS Systems
Manager Parameter Store so downstream Terraform stacks can import them. The
parameter names are:

- `/${name_prefix}/${environment}/elk/INGEST_URL`
- `/${name_prefix}/${environment}/elk/INGEST_USERNAME`
- `/${name_prefix}/${environment}/elk/INGEST_PASSWORD`
- `/${name_prefix}/${environment}/elk/KIBANA_URL`
- `/${name_prefix}/${environment}/elk/GRAFANA_URL`
- `/${name_prefix}/${environment}/elk/GRAFANA_USERNAME`
- `/${name_prefix}/${environment}/elk/GRAFANA_PASSWORD`
- `/${name_prefix}/${environment}/elk/FRONTEND_TELEMETRY_URL`
- `/${name_prefix}/${environment}/elk/OTLP_HTTP_ENDPOINT`
- `/${name_prefix}/${environment}/elk/OTLP_GRPC_ENDPOINT`
- `/${name_prefix}/${environment}/elk/JAEGER_URL`

Alertmanager reads Slack webhook URLs from SecureString SSM parameters during
host bootstrap. Create these parameters before applying or restarting the
runtime host:

- `/${name_prefix}/${environment}/elk/ALERTMANAGER_SLACK_WARNING_WEBHOOK_URL`
- `/${name_prefix}/${environment}/elk/ALERTMANAGER_SLACK_CRITICAL_WEBHOOK_URL`

Example:

```bash
aws ssm put-parameter \
  --name "/ghostcache/production/elk/ALERTMANAGER_SLACK_WARNING_WEBHOOK_URL" \
  --type SecureString \
  --value "REPLACE_WITH_SLACK_WEBHOOK_URL" \
  --overwrite
```

When the ELK runtime gate is enabled from GitHub Actions, the workflow also
expects SSM parameters to hold the current Kibana and ingest CIDR allowlists:

- `/${name_prefix}/${environment}/elk/KIBANA_ALLOWED_CIDRS`
- `/${name_prefix}/${environment}/elk/INGEST_ALLOWED_CIDRS`

## Application telemetry integration

The stack exports the same telemetry contract that worked locally, but with
production URLs resolved through the ALB and the ELK host private IP:

- frontend logs and browser metrics post to `FRONTEND_TELEMETRY_URL`, exposed as
  `/browser-telemetry` through Nginx;
- frontend browser traces post to `OTLP_HTTP_ENDPOINT`, exposed as
  `/otlp/v1/traces` through Nginx and the OTel Collector HTTP receiver;
- API, session manager, cached data manager, avatar processor, image processor,
  audio transcoder, video transcoder, mindmap ops, and OpenAI Codex traces
  should use `OTLP_GRPC_ENDPOINT` from inside the VPC, or `OTLP_HTTP_ENDPOINT`
  when the service emits OTLP HTTP;
- operators can inspect traces in `JAEGER_URL`; Jaeger stores spans in
  Elasticsearch.

The frontend telemetry collector forwards browser log events into Logstash for
Kibana and exposes browser metrics on `/metrics` for Prometheus. The OTel
Collector receives OTLP over HTTP and gRPC, stamps the deployment environment,
and exports traces to Jaeger. Prometheus scrapes the frontend collector, the
OTel Collector, and the service targets imported from the REDIS SSM metrics
contract.

When `use_redis_network_from_ssm=true`, the stack auto-discovers these REDIS
runtime metrics parameters when present:

- `GHOSTCACHE_API_PROMETHEUS_TARGET`
- `GHOSTCACHE_SESSION_MANAGER_PROMETHEUS_TARGET`
- `GHOSTCACHE_CACHED_DATA_MANAGER_PROMETHEUS_TARGET`
- `GHOSTCACHE_VIDEO_TRANSCODER_PROMETHEUS_TARGET`
- `GHOSTCACHE_AVATAR_PROCESSOR_PROMETHEUS_TARGET`
- `GHOSTCACHE_IMAGE_PROCESSOR_PROMETHEUS_TARGET`
- `GHOSTCACHE_AUDIO_TRANSCODER_PROMETHEUS_TARGET`
- `GHOSTCACHE_MINDMAP_OPS_PROMETHEUS_TARGET`
- `GHOSTCACHE_OPENAI_CODEX_PROMETHEUS_TARGET`

If REDIS has not published one of those parameters yet, set the matching
`prometheus_*_scrape_targets` variable with one or more `host:port` targets.

## Sending a test event

```bash
curl -u 'log_ingest:REPLACE_PASSWORD' \
  -H 'Content-Type: application/json' \
  -d '{
    "@timestamp": "2026-06-25T12:00:00Z",
    "service.name": "ghostcache-api",
    "service.environment": "production",
    "log.level": "info",
    "message": "ELK ingestion test"
  }' \
  "$(terraform output -raw ingest_url)"
```

## Fly integration

Deploy one Fly organization log shipper using Vector. Configure its HTTP sink
to:

```text
https://<hostname>/ingest
```

Use Basic authentication from the ingestion credentials. Configure disk
buffering and retries. Preserve the API's existing JSON document rather than
wrapping it in another `message` field.

## AWS ECS integration

The REDIS Terraform currently sends ECS stdout to CloudWatch Logs. Keep that as
the durable first hop. Add either:

1. a CloudWatch Logs subscription to a Lambda/Firehose delivery path that
   posts to `/ingest`; or
2. FireLens with Fluent Bit configured for the authenticated HTTPS endpoint.

The first option preserves CloudWatch as a fallback and is the recommended
initial path.

## Cloudflare integration

Cloudflare Logpush can target an authenticated HTTP receiver depending on the
account plan. Prefer a separate ingestion credential and data stream for edge
logs. Never include cookies, authorization headers, runtime-gate secrets, or
request bodies.

## Dashboard provisioning

Grafana and Kibana dashboards are provisioned automatically from Terraform-managed assets. Terraform uploads the runtime config and dashboard artifacts under the dedicated dashboard assets S3 bucket, the EC2 bootstrap syncs them into `/opt/ghostcache-elk`, and Docker Compose mounts them into Prometheus, Grafana, and the Kibana dashboard importer. This keeps EC2 `user_data` below the AWS 16 KB limit.

- Grafana dashboards are file-provisioned from `/opt/ghostcache-elk/config/grafana/dashboards`.
- Prometheus recording and alerting rules are mounted from `/opt/ghostcache-elk/config/prometheus/rules`.
- Alertmanager routes Prometheus alerts to Slack using webhook URLs read from SecureString SSM parameters.
- Kibana saved objects are imported by the `kibana-dashboards` Compose service using `overwrite=true`.
- A `ghostcache-elk-dashboard-provision.timer` systemd timer periodically syncs updated dashboard assets from S3 and reprovisions only when files change.

## Operations

Connect with SSM:

```bash
aws ssm start-session --target "$(terraform output -raw instance_id)"
```

On the host:

```bash
cd /opt/ghostcache-elk
sudo docker compose ps
sudo docker compose logs --tail=200
```

The bootstrap registers the S3 repository and a daily Snapshot Lifecycle
Management policy. Snapshot setup retries independently and does not prevent
Kibana from starting. A tested restore procedure is still required before
relying on the stack for long-term retention.

## Security notes

- Keep `kibana_allowed_cidrs` restricted to operator networks.
- Keep WAF enabled when `frontend_telemetry_allowed_cidrs` is broad; the ALB
  security group cannot path-filter public browser telemetry from operator UI
  paths by itself.
- Restrict `ingest_allowed_cidrs` when shipper egress addresses are stable.
- Authentication remains mandatory even when CIDRs are restricted.
- Do not expose Elasticsearch port 9200.
- Do not put ELK into the application request path.
- Terraform state contains generated secret values; use an encrypted remote
  backend with tightly scoped access.

## Apply and destroy behavior

- ALB deletion protection defaults to `false`, allowing normal destroy.
- The snapshot bucket uses `force_destroy`, so retained objects do not block
  teardown.
- The generated Secrets Manager secret is deleted immediately on destroy, so
  its deterministic name does not block a subsequent apply.
- No DNS record or certificate is created unless explicitly requested.
- All remaining runtime downloads are automatic: Amazon Linux packages, the
  checksum-verified Docker Compose plugin, and pinned container images.
