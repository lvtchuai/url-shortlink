# Phase 2 — Terraform VPC trên AWS (Infrastructure as Code)

## Làm gì
Dựng mạng AWS (VPC + subnet + NAT + route table) **bằng code Terraform**, theo layout
production (`modules/` + `environments/`), với **remote state** trên S3 + DynamoDB.

![VPC thật trên AWS](aws-vpc.png)

## Khái niệm cốt lõi
- **IaC:** hạ tầng nằm trong Git, tạo/xóa bằng lệnh, tái lập được, `destroy` để khỏi tốn tiền.
- **Public vs Private subnet:** app/DB ở private (không IP public), chỉ LB/NAT ở public.
- **NAT Gateway:** cho private subnet gọi RA internet, internet KHÔNG vào được. Tốn tiền theo giờ.
- **Remote state (S3 + DynamoDB):** S3 lưu state (versioned, encrypted), DynamoDB khóa
  chống 2 người apply cùng lúc. Không để state local, không commit Git.
- **`single_nat_gateway`:** dev = 1 NAT (rẻ), prod = 1 NAT/AZ (HA, đắt).

## Prerequisites
```bash
terraform version               # 1.5+
aws sts get-caller-identity      # ⚠️ PHẢI là account cá nhân, không phải công ty
```

## Cấu trúc
```
infra/terraform/
├── modules/vpc/          # code VPC tái dùng (bọc module terraform-aws-modules/vpc/aws)
└── environments/dev/     # nơi chạy terraform: backend, providers, main, variables, tfvars
```

## Các bước setup

### 1. Tạo remote state (S3 + DynamoDB) — gần như free
```bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
REGION=ap-southeast-1
BUCKET=shortlink-tfstate-$ACCOUNT_ID

aws s3api create-bucket --bucket $BUCKET --region $REGION \
  --create-bucket-configuration LocationConstraint=$REGION
aws s3api put-bucket-versioning --bucket $BUCKET --versioning-configuration Status=Enabled
aws s3api put-public-access-block --bucket $BUCKET \
  --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
aws s3api put-bucket-encryption --bucket $BUCKET \
  --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'

aws dynamodb create-table --table-name terraform-locks \
  --attribute-definitions AttributeName=LockID,AttributeType=S \
  --key-schema AttributeName=LockID,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST --region $REGION
```

### 2. Trỏ Terraform vào S3 (sửa `environments/dev/backend.tf`, thay `<ACCOUNT_ID>`)
```hcl
terraform {
  backend "s3" {
    bucket         = "shortlink-tfstate-<ACCOUNT_ID>"
    key            = "dev/vpc/terraform.tfstate"
    region         = "ap-southeast-1"
    dynamodb_table = "terraform-locks"
    encrypt        = true
  }
}
```

### 3. init → plan → apply
```bash
cd infra/terraform/environments/dev
terraform init          # (dùng -migrate-state nếu chuyển từ local sang S3)
terraform validate      # free, không cần credentials
terraform plan          # free — XEM TRƯỚC sẽ tạo gì (~20 tài nguyên, toàn dấu +)
terraform apply         # TỐN TIỀN từ đây — gõ yes sau khi kiểm plan + account
```

### 4. Verify (bằng chứng cho CV)
```bash
terraform output > ../../../docs/terraform-vpc-output.txt
aws ec2 describe-vpcs      --filters "Name=tag:Project,Values=shortlink" --output table
aws ec2 describe-subnets   --filters "Name=tag:Project,Values=shortlink" --output table
aws ec2 describe-nat-gateways --filter "Name=tag:Project,Values=shortlink" --output table
```
Chụp AWS Console → VPC → Resource map (ảnh `docs/aws-vpc.png`).

### 5. ⚠️ Destroy NGAY (dừng tính tiền)
```bash
terraform destroy         # gõ yes
aws ec2 describe-nat-gateways --filter "Name=tag:Project,Values=shortlink" \
  --query "NatGateways[?State!='deleted'].NatGatewayId" --output text   # phải TRỐNG
```

## Definition of Done
- [ ] `plan` sạch (`~20 to add, 0 to change, 0 to destroy`)
- [ ] `apply` xong: thấy VPC + 4 subnet (2 AZ) + NAT trên AWS
- [ ] `destroy` xong: không còn NAT sống → hết tính tiền
- [ ] State nằm trên S3, khóa bằng DynamoDB

## Chi tiết code: [`../infra/terraform/TERRAFORM-GIAI-THICH.md`](../infra/terraform/TERRAFORM-GIAI-THICH.md)

## CV
*Provisioned production-grade AWS VPC as code with Terraform (reusable module + per-env
isolation, remote state on S3 + DynamoDB). Applied, verified, and destroyed same-session
for cost discipline.*
