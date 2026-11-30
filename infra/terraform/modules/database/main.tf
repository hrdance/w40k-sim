# Private bucket holding the built unit database (and the Wahapedia stamp it
# came from). The data isn't ours to redistribute, so nothing here is public.

variable "bucket_name" {
  type = string
}

resource "aws_s3_bucket" "data" {
  bucket        = var.bucket_name
  force_destroy = true # contents are rebuilt by the refresh job anyway
}

resource "aws_s3_bucket_public_access_block" "data" {
  bucket                  = aws_s3_bucket.data.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

output "bucket_name" {
  value = aws_s3_bucket.data.bucket
}

output "bucket_arn" {
  value = aws_s3_bucket.data.arn
}
