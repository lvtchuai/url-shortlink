variable "name" {
  description = "Tiền tố tên cho VPC"
  type        = string
}

variable "vpc_cidr" {
  description = "Dải IP của VPC"
  type        = string
}

variable "az_count" {
  description = "Số Availability Zone sử dụng"
  type        = number
  default     = 2
}

variable "single_nat_gateway" {
  description = "true = 1 NAT dùng chung (rẻ, cho dev); false = 1 NAT/AZ (HA, cho prod)"
  type        = bool
  default     = true
}
