# The backend as two Lambda functions sharing one zip
# (backend/scripts/build_lambda.py):
#
# - api:     FastAPI behind a function URL, which only CloudFront may call
# - refresh: rebuilds the unit database daily and uploads it to the data bucket
#
# Terraform creates the functions from the zip; after that CI deploys new code
# with `aws lambda update-function-code`, so code changes are ignored here.

variable "name" {
  type = string
}

variable "lambda_zip" {
  description = "Path to backend/build/lambda.zip. Build it before the first apply."
  type        = string
}

variable "data_bucket_arn" {
  type = string
}

variable "db_s3_uri" {
  description = "s3://bucket/prefix where the refresh job puts the database"
  type        = string
}

variable "db_s3_prefix" {
  type = string
}

variable "refresh_schedule" {
  type    = string
  default = "rate(1 day)"
}

locals {
  runtime      = "python3.12"
  architecture = "arm64"
  env = {
    W40K_DATA_DIR        = "/tmp/w40k" # the only writable disk on Lambda
    W40K_DB_S3_URI       = var.db_s3_uri
    W40K_REFRESH_ENABLED = "false" # the refresh function does this instead
  }
}

# --- Permissions --------------------------------------------------------------

data "aws_iam_policy_document" "assume_lambda" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "api" {
  name               = "${var.name}-api"
  assume_role_policy = data.aws_iam_policy_document.assume_lambda.json
}

resource "aws_iam_role" "refresh" {
  name               = "${var.name}-refresh"
  assume_role_policy = data.aws_iam_policy_document.assume_lambda.json
}

resource "aws_iam_role_policy_attachment" "logs" {
  for_each   = { api = aws_iam_role.api.name, refresh = aws_iam_role.refresh.name }
  role       = each.value
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# The API only reads the database; the refresh job reads and replaces it.
data "aws_iam_policy_document" "api_data" {
  statement {
    actions   = ["s3:GetObject"]
    resources = ["${var.data_bucket_arn}/${var.db_s3_prefix}*"]
  }
  statement {
    actions   = ["s3:ListBucket"] # so a missing object reads as 404, not 403
    resources = [var.data_bucket_arn]
  }
}

data "aws_iam_policy_document" "refresh_data" {
  source_policy_documents = [data.aws_iam_policy_document.api_data.json]
  statement {
    actions   = ["s3:PutObject"]
    resources = ["${var.data_bucket_arn}/${var.db_s3_prefix}*"]
  }
}

resource "aws_iam_role_policy" "api_data" {
  name   = "read-unit-db"
  role   = aws_iam_role.api.id
  policy = data.aws_iam_policy_document.api_data.json
}

resource "aws_iam_role_policy" "refresh_data" {
  name   = "write-unit-db"
  role   = aws_iam_role.refresh.id
  policy = data.aws_iam_policy_document.refresh_data.json
}

# --- Logs (kept two weeks rather than forever) --------------------------------

resource "aws_cloudwatch_log_group" "api" {
  name              = "/aws/lambda/${var.name}-api"
  retention_in_days = 14
}

resource "aws_cloudwatch_log_group" "refresh" {
  name              = "/aws/lambda/${var.name}-refresh"
  retention_in_days = 14
}

# --- Functions ----------------------------------------------------------------

resource "aws_lambda_function" "api" {
  function_name    = "${var.name}-api"
  role             = aws_iam_role.api.arn
  runtime          = local.runtime
  architectures    = [local.architecture]
  handler          = "w40k.aws.api.handler"
  filename         = var.lambda_zip
  source_code_hash = filebase64sha256(var.lambda_zip)
  memory_size      = 512
  timeout          = 25 # under CloudFront's 30 s origin timeout

  environment {
    variables = local.env
  }

  depends_on = [aws_cloudwatch_log_group.api, aws_iam_role_policy_attachment.logs]

  lifecycle {
    ignore_changes = [filename, source_code_hash] # CI deploys code
  }
}

resource "aws_lambda_function_url" "api" {
  function_name      = aws_lambda_function.api.function_name
  authorization_type = "AWS_IAM" # only CloudFront, which signs its requests, can call it
}

resource "aws_lambda_function" "refresh" {
  function_name    = "${var.name}-refresh"
  role             = aws_iam_role.refresh.arn
  runtime          = local.runtime
  architectures    = [local.architecture]
  handler          = "w40k.aws.refresh.handler"
  filename         = var.lambda_zip
  source_code_hash = filebase64sha256(var.lambda_zip)
  memory_size      = 1024 # parsing the whole export is the heaviest job
  timeout          = 300  # ~21 downloads a second apart, then the build

  environment {
    variables = local.env
  }

  depends_on = [aws_cloudwatch_log_group.refresh, aws_iam_role_policy_attachment.logs]

  lifecycle {
    ignore_changes = [filename, source_code_hash]
  }
}

# --- Daily refresh --------------------------------------------------------------

resource "aws_cloudwatch_event_rule" "refresh" {
  name                = "${var.name}-refresh"
  description         = "Rebuild the w40k-sim unit database if the Wahapedia export changed"
  schedule_expression = var.refresh_schedule
}

resource "aws_cloudwatch_event_target" "refresh" {
  rule  = aws_cloudwatch_event_rule.refresh.name
  arn   = aws_lambda_function.refresh.arn
  input = jsonencode({})
}

resource "aws_lambda_permission" "refresh_schedule" {
  statement_id  = "AllowDailySchedule"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.refresh.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.refresh.arn
}

# --- Outputs --------------------------------------------------------------------

output "api_function_name" {
  value = aws_lambda_function.api.function_name
}

output "api_function_arn" {
  value = aws_lambda_function.api.arn
}

output "api_function_url" {
  value = aws_lambda_function_url.api.function_url
}

output "refresh_function_name" {
  value = aws_lambda_function.refresh.function_name
}

output "refresh_function_arn" {
  value = aws_lambda_function.refresh.arn
}

output "function_arns" {
  value = [aws_lambda_function.api.arn, aws_lambda_function.refresh.arn]
}
