terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

# CẤU HÌNH provider ở đây (env), KHÔNG ở module.
provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project   = "shortlink"
      ManagedBy = "terraform"
      Env       = var.environment
    }
  }
}
