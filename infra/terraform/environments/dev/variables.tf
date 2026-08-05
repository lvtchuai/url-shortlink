variable "region" {
  type    = string
  default = "ap-southeast-1"
}
variable "environment" {
  type    = string
  default = "dev"
}
variable "vpc_cidr" {
  type    = string
  default = "10.0.0.0/16"
}
variable "cluster_name" {
  type    = string
  default = "shortlink-eks"
}
variable "single_nat_gateway" {
  type    = bool
  default = true
}
