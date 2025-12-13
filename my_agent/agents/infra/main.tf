provider "aws" {
  region = "us-east-1"
}

resource "aws_s3_bucket" "target_bucket" {
  bucket        = "amitukai-11112025"
  force_destroy = true
}