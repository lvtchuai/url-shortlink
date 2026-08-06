terraform {
  backend "s3" {
    bucket         = "shortlink-tfstate-342996267691"
    key            = "dev/vpc/terraform.tfstate"
    region         = "ap-southeast-1"
    dynamodb_table = "terraform-locks"
    encrypt        = true
  }
}