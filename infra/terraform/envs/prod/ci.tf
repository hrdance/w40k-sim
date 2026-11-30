# The role GitHub Actions uses to deploy code (.github/workflows/deploy.yml).
# It signs in with GitHub's OIDC token, so there are no stored AWS keys. Only
# the main branch of this repo can use it, and it can only update the two
# functions, upload the frontend and clear the CloudFront cache. Changing the
# infrastructure itself is still done by hand with `terraform apply`.

# Created by hand for the account; shared with the other site's deploy role.
data "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com"
}

data "aws_iam_policy_document" "deploy_trust" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [data.aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:${local.github_repo}:ref:refs/heads/main"]
    }
  }
}

data "aws_iam_policy_document" "deploy" {
  statement {
    sid       = "UpdateFunctionCode"
    actions   = ["lambda:UpdateFunctionCode", "lambda:GetFunction"]
    resources = module.api.function_arns
  }
  statement {
    sid       = "ListWebBucket"
    actions   = ["s3:ListBucket"]
    resources = [module.frontend.bucket_arn]
  }
  statement {
    sid       = "WriteWebFiles"
    actions   = ["s3:PutObject", "s3:DeleteObject", "s3:GetObject"]
    resources = ["${module.frontend.bucket_arn}/*"]
  }
  statement {
    sid       = "InvalidateCache"
    actions   = ["cloudfront:CreateInvalidation", "cloudfront:GetInvalidation"]
    resources = [module.frontend.distribution_arn]
  }
}

resource "aws_iam_role" "deploy" {
  name                 = "${local.name}-deploy"
  description          = "GitHub Actions deploy for ${local.github_repo} (main)"
  assume_role_policy   = data.aws_iam_policy_document.deploy_trust.json
  max_session_duration = 3600
}

resource "aws_iam_role_policy" "deploy" {
  name   = "deploy-code"
  role   = aws_iam_role.deploy.id
  policy = data.aws_iam_policy_document.deploy.json
}

output "deploy_role_arn" {
  value = aws_iam_role.deploy.arn
}
