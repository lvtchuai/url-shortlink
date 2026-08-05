# Env chỉ GỌI module và truyền giá trị của môi trường dev vào.
module "vpc" {
  source = "../../modules/vpc"

  name               = var.cluster_name
  vpc_cidr           = var.vpc_cidr
  az_count           = 2
  single_nat_gateway = var.single_nat_gateway # dev = true (1 NAT, rẻ)
}
