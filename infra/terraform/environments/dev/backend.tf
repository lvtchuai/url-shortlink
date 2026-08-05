# State LOCAL cho giai đoạn học (miễn phí, không cần S3).
# Khi apply thật lên AWS -> đổi block này sang S3 + DynamoDB (tôi hướng dẫn ở bước sau).
terraform {
  backend "local" {
    path = "terraform.tfstate"
  }
}

