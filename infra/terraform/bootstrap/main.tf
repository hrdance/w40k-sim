# One-off setup, applied by hand with local state (it creates the bucket the
# other environments keep their state in). Also holds account-wide settings.
#
#   cd infra/terraform/bootstrap
#   terraform init
#   terraform apply -var budget_email=you@example.com

terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = "eu-west-2"
  default_tags {
    tags = { project = "w40k-sim", managed-by = "terraform" }
  }
}

variable "budget_email" {
  description = "Where budget alerts are emailed. Not committed: pass it with -var or TF_VAR_budget_email."
  type        = string
}

variable "monthly_budget_usd" {
  description = "Monthly spend for the whole account (all projects) before alerts are sent. AWS Budgets works in USD."
  type        = number
  default     = 15
}

data "aws_caller_identity" "current" {}

# --- Terraform state ---------------------------------------------------------

resource "aws_s3_bucket" "state" {
  bucket = "w40k-sim-tfstate-${data.aws_caller_identity.current.account_id}"

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id
  versioning_configuration {
    status = "Enabled" # lets a bad state write be rolled back
  }
}

resource "aws_s3_bucket_public_access_block" "state" {
  bucket                  = aws_s3_bucket.state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# --- Cost alerts (whole account) --------------------------------------------

resource "aws_budgets_budget" "monthly" {
  name         = "monthly-cost"
  budget_type  = "COST"
  limit_amount = tostring(var.monthly_budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.budget_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.budget_email]
  }
}

output "state_bucket" {
  value = aws_s3_bucket.state.bucket
}
