data "aws_iam_policy_document" "ec2_assume_role" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "host" {
  count              = local.elk_runtime_enabled ? 1 : 0
  name               = "${local.stack_name}-host"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume_role.json
}

resource "aws_iam_role_policy_attachment" "ssm" {
  count      = local.elk_runtime_enabled ? 1 : 0
  role       = aws_iam_role.host[0].name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

data "aws_iam_policy_document" "host" {
  count = local.elk_runtime_enabled ? 1 : 0

  statement {
    sid = "ReadCredentials"
    actions = [
      "secretsmanager:GetSecretValue"
    ]
    resources = [aws_secretsmanager_secret.credentials[0].arn]
  }

  statement {
    sid = "ReadAlertmanagerSlackWebhookParameters"
    actions = [
      "ssm:GetParameter"
    ]
    resources = [
      "arn:aws:ssm:${var.aws_region}:${data.aws_caller_identity.current.account_id}:parameter/${trimprefix(local.alertmanager_slack_warning_webhook_ssm_parameter_name, "/")}",
      "arn:aws:ssm:${var.aws_region}:${data.aws_caller_identity.current.account_id}:parameter/${trimprefix(local.alertmanager_slack_critical_webhook_ssm_parameter_name, "/")}"
    ]
  }

  statement {
    sid = "SnapshotRepository"
    actions = [
      "s3:ListBucket",
      "s3:GetBucketLocation",
      "s3:ListBucketMultipartUploads"
    ]
    resources = [aws_s3_bucket.snapshots[0].arn]
  }

  statement {
    sid = "SnapshotObjects"
    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:DeleteObject",
      "s3:AbortMultipartUpload",
      "s3:ListMultipartUploadParts"
    ]
    resources = ["${aws_s3_bucket.snapshots[0].arn}/*"]
  }

  statement {
    sid = "ReadDashboardAssetBucket"
    actions = [
      "s3:ListBucket",
      "s3:GetBucketLocation"
    ]
    resources = [aws_s3_bucket.dashboard_assets[0].arn]
  }

  statement {
    sid = "ReadDashboardAssetObjects"
    actions = [
      "s3:GetObject"
    ]
    resources = ["${aws_s3_bucket.dashboard_assets[0].arn}/*"]
  }
}

resource "aws_iam_role_policy" "host" {
  count  = local.elk_runtime_enabled ? 1 : 0
  name   = "ELKHostAccess"
  role   = aws_iam_role.host[0].id
  policy = data.aws_iam_policy_document.host[0].json
}

resource "aws_iam_instance_profile" "host" {
  count = local.elk_runtime_enabled ? 1 : 0
  name  = "${local.stack_name}-host"
  role  = aws_iam_role.host[0].name
}
