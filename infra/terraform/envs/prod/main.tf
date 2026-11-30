# w40k-sim production: https://w40k.harry.dance
#
# Shares the harry.dance Route 53 zone and the *.harry.dance certificate with
# the other site on the domain. Both are only read here, never managed, so
# this can't change anything belonging to the other site.
#
# Build the Lambda zip first (backend/: uv run python scripts/build_lambda.py), then:
#   cd infra/terraform/envs/prod
#   terraform init
#   terraform plan -out tfplan
#   terraform apply tfplan

terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }

  backend "s3" {
    bucket       = "w40k-sim-tfstate-339435132390" # from ../../bootstrap
    key          = "prod/terraform.tfstate"
    region       = "eu-west-2"
    use_lockfile = true
  }
}

provider "aws" {
  region = "eu-west-2"
  default_tags {
    tags = { project = "w40k-sim", env = "prod", managed-by = "terraform" }
  }
}

# CloudFront certificates live in us-east-1, whatever region the site is in.
provider "aws" {
  alias  = "us_east_1"
  region = "us-east-1"
  default_tags {
    tags = { project = "w40k-sim", env = "prod", managed-by = "terraform" }
  }
}

data "aws_caller_identity" "current" {}

locals {
  name        = "w40k-sim"
  domain      = "w40k.harry.dance"
  zone        = "harry.dance"
  github_repo = "hrdance/w40k-sim"
  # How GitHub names this repo in OIDC tokens: owner@owner-id/repo@repo-id
  github_subject_repo = "hrdance@98894713/w40k-sim@1475952924"
  account_id          = data.aws_caller_identity.current.account_id
  db_prefix           = "unit-db/"
}

data "aws_route53_zone" "main" {
  name = local.zone
}

data "aws_acm_certificate" "wildcard" {
  provider    = aws.us_east_1
  domain      = local.zone # the cert for harry.dance + *.harry.dance
  statuses    = ["ISSUED"]
  most_recent = true
}

module "data" {
  source      = "../../modules/database"
  bucket_name = "${local.name}-data-${local.account_id}"
}

module "api" {
  source          = "../../modules/api"
  name            = local.name
  lambda_zip      = "${path.root}/../../../../backend/build/lambda.zip"
  data_bucket_arn = module.data.bucket_arn
  db_s3_prefix    = local.db_prefix
  db_s3_uri       = "s3://${module.data.bucket_name}/${trimsuffix(local.db_prefix, "/")}"
}

module "frontend" {
  source            = "../../modules/frontend"
  domain            = local.domain
  zone_id           = data.aws_route53_zone.main.zone_id
  certificate_arn   = data.aws_acm_certificate.wildcard.arn
  bucket_name       = "${local.name}-web-${local.account_id}"
  api_function_name = module.api.api_function_name
  api_function_url  = module.api.api_function_url
}

output "url" {
  value = "https://${local.domain}"
}

output "web_bucket" {
  value = module.frontend.bucket_name
}

output "distribution_id" {
  value = module.frontend.distribution_id
}

output "api_function" {
  value = module.api.api_function_name
}

output "refresh_function" {
  value = module.api.refresh_function_name
}
