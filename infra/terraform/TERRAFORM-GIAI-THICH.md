# Phase 2 — Hiểu sâu code Terraform (đọc kỹ trước khi `apply`)

> ⭐ = phần BẮT BUỘC nắm chắc (hay bị hỏi phỏng vấn / dễ gây sự cố nếu hiểu sai).
> Các phần còn lại: hiểu để đọc được code là đủ.

---

## 1. ⭐ Mô hình tư duy Terraform (nền tảng của mọi thứ)

Terraform là **Infrastructure as Code**: bạn *mô tả hạ tầng mong muốn* bằng file, Terraform
tạo/sửa/xóa tài nguyên thật trên cloud cho khớp.

**Giống Kubernetes ở chỗ declarative** — bạn khai báo *cái gì* muốn có, không viết *các bước*.
Nhưng khác K8s ở 3 điểm cốt lõi phải nhớ:

| Khái niệm | Ý nghĩa |
|---|---|
| **Provider** | "Trình điều khiển" nói chuyện với 1 nền tảng (AWS, GCP, Cloudflare...). Ta dùng provider `aws`. |
| **Resource / Module** | Đơn vị hạ tầng (1 VPC, 1 subnet...). Module = gói nhiều resource tái dùng. |
| ⭐ **State** | File Terraform ghi lại "hiện đang quản lý những gì". Đây là thứ QUAN TRỌNG NHẤT và nguy hiểm nhất — mục 7. |

**Vòng đời (4 lệnh phải thuộc):**
```
terraform init      # tải provider + module về (1 lần đầu / khi đổi module)
terraform plan      # XEM TRƯỚC sẽ tạo/sửa/xóa gì — KHÔNG đụng gì thật, KHÔNG tốn tiền
terraform apply     # thực thi thay đổi (tạo tài nguyên thật -> bắt đầu tính tiền)
terraform destroy   # xóa sạch mọi thứ đã tạo (để không tốn tiền)
```
> ⭐ **Luật vàng: LUÔN đọc `plan` trước khi `apply`.** Plan là "bản nháp" cho bạn duyệt.
> Người đi làm không bao giờ apply mù.

---

## 2. ⭐ Cấu trúc thư mục: modules vs environments

```
infra/terraform/
├── modules/vpc/        ← ĐỊNH NGHĨA "cách dựng một VPC" (tái dùng, không biết dev/prod)
└── environments/dev/   ← NƠI CHẠY terraform: truyền giá trị dev + có state riêng
```

**Vì sao tách như vậy — 3 lý do phải nói được:**
1. **Tái sử dụng:** viết VPC 1 lần trong `modules/`, cả dev lẫn prod gọi lại — không copy-paste.
2. ⭐ **Blast radius (bán kính sát thương) nhỏ:** mỗi env có **state riêng**. Chạy `apply`
   trong `dev/` KHÔNG THỂ vô tình sửa/xóa hạ tầng `prod/`. Đây là lý do an toàn số 1.
3. **Cấu hình theo môi trường:** dev dùng 1 NAT (rẻ), prod dùng 3 NAT (HA) — cùng module,
   khác `terraform.tfvars`.

**Nhược điểm (nói thật khi phỏng vấn):** có lặp code giữa `dev/main.tf` và `prod/main.tf`.
Giải pháp nâng cao: Terragrunt, hoặc workspaces. Nhưng layout này là chuẩn phổ biến nhất.

---

## 3. ⭐ Nơi đặt provider — điểm hay sai

Quy tắc: **MODULE khai báo *cần* provider gì, nhưng ENV mới *cấu hình* provider.**

```hcl
# modules/vpc/versions.tf  -> chỉ KHAI BÁO cần aws ~>5, KHÔNG có region
required_providers { aws = { source = "hashicorp/aws", version = "~> 5.0" } }

# environments/dev/providers.tf  -> CẤU HÌNH thật: region, default_tags
provider "aws" {
  region = var.region
  default_tags { tags = { Project = "shortlink", ... } }
}
```
**Vì sao?** Module phải "trung lập" để dùng ở nhiều region/account. Nếu nhét `region` vào
module thì mất tính tái dùng. Đây là câu hỏi phỏng vấn kinh điển.

> ⭐ **`default_tags`**: mọi tài nguyên Terraform tạo đều tự gắn các tag này. Cực giá trị:
> lọc hóa đơn AWS theo project, biết cái gì của ai, dọn dẹp dễ. Luôn dùng.

---

## 4. ⭐ Dòng chảy dữ liệu: variables → tfvars → module → outputs

Đây là "mạch máu" của cấu hình. Nắm được là hiểu toàn bộ cách Terraform nhận & trả giá trị.

```
terraform.tfvars           variables.tf              module "vpc"            outputs.tf
(giá trị THẬT)      →    (khai báo biến +     →    (dùng var.x gọi   →    (trả kết quả ra:
region="ap-.."           kiểu + default)           module con)             vpc_id, subnet_ids)
```

| File | Vai trò | Ví dụ |
|---|---|---|
| `variables.tf` | **Khai báo** biến: tên, kiểu, mô tả, default | `variable "vpc_cidr" { type = string }` |
| `terraform.tfvars` | **Gán giá trị thật** cho biến (tự động nạp) | `vpc_cidr = "10.0.0.0/16"` |
| `main.tf` | **Dùng** biến qua `var.<tên>` | `vpc_cidr = var.vpc_cidr` |
| `outputs.tf` | **Xuất** kết quả để env khác/người xem dùng | `output "vpc_id" {...}` |

> ⭐ **Vì sao tách `tfvars` khỏi `variables.tf`?** Để đổi giá trị (region, CIDR) mà KHÔNG
> sửa code. Mỗi env một `tfvars` khác nhau, dùng chung code. Giống `values.yaml` của Helm.

> ⭐ **Outputs quan trọng vì sao?** Phase sau (EKS) cần biết `private_subnet_ids` của VPC.
> VPC "bàn giao" thông tin qua `output`. Không có output → module sau không lấy được ID.

---

## 5. Giải phẫu `modules/vpc/main.tf` (từng khối)

### a) `data` source — ĐỌC thông tin có sẵn trên AWS (không tạo gì)
```hcl
data "aws_availability_zones" "available" {
  state = "available"
}
```
- `data` = "hỏi AWS", khác `resource` = "tạo trên AWS". Ở đây: hỏi region này có những AZ nào.
- ⭐ Lợi ích: **không hardcode** `ap-southeast-1a`. Đổi region là code tự lấy đúng AZ.

### b) `locals` — biến tính toán nội bộ
```hcl
locals {
  azs             = slice(data.aws_availability_zones.available.names, 0, var.az_count)
  private_subnets = [for k, v in local.azs : cidrsubnet(var.vpc_cidr, 4, k)]
  public_subnets  = [for k, v in local.azs : cidrsubnet(var.vpc_cidr, 4, k + 8)]
}
```
- `locals` = giá trị trung gian, tính 1 lần dùng nhiều nơi (khác `variable` do người ngoài truyền vào).
- `slice(..., 0, 2)` = lấy 2 AZ đầu.
- ⭐ `cidrsubnet(cidr, 4, k)` = **tự chia mạng con**. Từ `10.0.0.0/16` cộng 4 bit → các `/20`:
  - private: `10.0.0.0/20`, `10.0.16.0/20`
  - public : `10.0.128.0/20`, `10.0.144.0/20` (dùng `k+8` để không đè lên private)
- Không cần tự tính IP bằng tay — hàm lo hết. Hiểu ý tưởng là đủ.

### c) Gọi module cộng đồng — ⭐ điểm mấu chốt
```hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"
  ...
}
```
> ⭐ **KHÔNG ai tự viết tay VPC ở production.** Module `terraform-aws-modules/vpc/aws` là
> chuẩn cộng đồng (hàng triệu lượt dùng), đã lo route table, IGW, NAT, association...
> Việc của bạn là *cấu hình* nó đúng, không phải viết lại từ đầu. Đây là tư duy đúng:
> **đứng trên vai người khổng lồ**, giống dùng thư viện trong lập trình.

### d) ⭐ Các tham số production đáng nhớ nhất
```hcl
private_subnets = ...   # app + DB ở đây — KHÔNG có IP public (an toàn)
public_subnets  = ...   # chỉ Load Balancer + NAT

enable_nat_gateway = true
single_nat_gateway = var.single_nat_gateway   # ⭐ CÔNG TẮC TIỀN BẠC

public_subnet_tags  = { "kubernetes.io/role/elb"          = "1" }
private_subnet_tags = { "kubernetes.io/role/internal-elb" = "1" }
```

| Điểm | ⭐ Phải nắm |
|---|---|
| **Public vs Private subnet** | App/DB LUÔN ở private, không phơi IP public. Chỉ LB ở public. Đây là điểm phân biệt "học" vs "production". |
| **NAT Gateway** | Cho private subnet **gọi RA** internet (kéo image, update OS), nhưng internet **KHÔNG vào được**. |
| **`single_nat_gateway`** | `true` = 1 NAT dùng chung (rẻ, ~$32/tháng, cho dev). `false` = 1 NAT/AZ (chịu lỗi, ~3× tiền, cho prod). **Đây là thứ tốn tiền âm thầm nhất trong VPC.** |
| **Tag `kubernetes.io/role/*`** | "Keo dán" VPC ↔ EKS. Nhờ tag này EKS biết đặt Load Balancer công khai vào public subnet, LB nội bộ vào private. Thiếu tag → EKS không tạo được LB đúng chỗ. |

---

## 6. ⭐ Ràng buộc phiên bản — vì sao ghim version

```hcl
required_version = ">= 1.5"          # Terraform CLI
version = "~> 5.0"                    # provider aws / module: 5.x mới nhất, KHÔNG lên 6.0
```
- ⭐ **Ghim version để tái lập được (reproducible).** Không ghim → 6 tháng sau đồng nghiệp
  chạy ra provider phiên bản khác, hành vi lệch, hạ tầng "trôi". Production luôn ghim.
- `~> 5.0` nghĩa: cho phép `5.1, 5.99` nhưng chặn `6.0` (bản có thể phá vỡ tương thích).

---

## 7. ⭐⭐ STATE — phần NGUY HIỂM NHẤT, phải hiểu trước khi apply

### State là gì
Sau `apply`, Terraform ghi 1 file `terraform.tfstate` — **bản đồ "resource trong code ↔
tài nguyên thật trên AWS"**. Lần sau chạy, Terraform so state với code để biết cần
tạo/sửa/xóa gì.

### ⭐ Vì sao state nguy hiểm
- **Chứa dữ liệu nhạy cảm** (có thể có mật khẩu, key) → KHÔNG commit vào Git.
- **Mất state = Terraform "quên" nó đã tạo gì** → không quản lý/destroy được nữa (phải dọn tay).
- **2 người chạy cùng lúc** → state hỏng, hạ tầng loạn.

### Local state (đang dùng — chỉ cho HỌC)
```hcl
# environments/dev/backend.tf
terraform { backend "local" { path = "terraform.tfstate" } }
```
State nằm trên máy bạn. Ổn khi học một mình. **KHÔNG dùng cho team/production.**

### ⭐ Remote state chuẩn production (đổi sang khi apply thật)
```hcl
terraform {
  backend "s3" {
    bucket         = "shortlink-tfstate-<account-id>"  # S3 lưu state (bền, có version)
    key            = "dev/vpc/terraform.tfstate"
    region         = "ap-southeast-1"
    dynamodb_table = "terraform-locks"                 # ⭐ KHÓA: chặn 2 người apply cùng lúc
    encrypt        = true
  }
}
```
| Thành phần | Vai trò |
|---|---|
| **S3 bucket** | Lưu state tập trung, bật versioning để khôi phục nếu hỏng |
| ⭐ **DynamoDB table** | **State locking** — khi ai đang apply, người khác bị chặn → không giẫm chân |
| `encrypt = true` | Mã hóa state (vì có thể chứa secret) |

> ⭐ Câu phỏng vấn chắc chắn gặp: *"Terraform state để đâu, làm sao nhiều người làm chung
> không xung đột?"* → **S3 (lưu) + DynamoDB (khóa)**, không để local, không commit Git.

**Ta sẽ tạo S3 + DynamoDB ở bước ngay trước khi `apply` thật** (gần như miễn phí).

---

## 8. ⭐ An toàn chi phí & tài khoản (đọc trước khi apply)

- Trước `apply`: `aws sts get-caller-identity` → chắc chắn đúng account, không đụng công ty.
- VPC + subnet + route table: gần như **free**.
- ⭐ **NAT Gateway tốn tiền dù không dùng** (~$0.045/giờ). Đây là chi phí chính của Phase 2.
- ⭐ **`terraform destroy` NGAY khi học xong.** Đặt báo thức. Bật **AWS Budgets** cảnh báo >$10.
- `.gitignore` PHẢI có: `*.tfstate`, `*.tfstate.*`, `.terraform/`, `*.tfvars` (nếu chứa secret).

---

## 9. Checklist "đã hiểu" trước khi apply
- [ ] Giải thích được `plan` vs `apply` vs `destroy`
- [ ] ⭐ Vì sao tách `modules/` và `environments/` (3 lý do, nhất là blast radius)
- [ ] ⭐ Vì sao provider cấu hình ở env, không ở module
- [ ] Dòng chảy `variables → tfvars → var.x → outputs`
- [ ] Public vs private subnet khác gì; NAT làm gì; `single_nat_gateway` ảnh hưởng tiền
- [ ] Tag `kubernetes.io/role/*` để làm gì
- [ ] ⭐⭐ State là gì, vì sao nguy hiểm, vì sao production dùng S3 + DynamoDB
- [ ] Biết NAT tốn tiền và phải `destroy` sau khi xong

Trả lời trơn tru hết mục ⭐ là bạn đã sẵn sàng `apply` một cách có trách nhiệm.

---

## 10. CV
*Designed production-grade AWS network with Terraform: reusable VPC module, per-environment
isolation (dev/prod) with separate remote state (S3 + DynamoDB locking), public/private
subnets across multi-AZ, and cost-aware NAT configuration.*
