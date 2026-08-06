# EKS + ECR — Deploy thật & Lessons Learned

> Ghi lại quá trình deploy app lên **EKS thật** (image từ **ECR**) và **3 sự cố cloud thật**
> đã xử lý — loại vấn đề minikube không bao giờ dạy. Đây là material kể chuyện khi phỏng vấn.

## Bối cảnh
Sau khi VPC + EKS + ECR được dựng bằng Terraform (`modules/vpc`, `modules/eks`, `ecr.tf`),
app được deploy lên EKS bằng Helm với image kéo từ ECR. Postgres chạy in-cluster
(StatefulSet + PVC). Toàn bộ apply → verify → destroy trong một phiên để kiểm soát chi phí.

## Quy trình deploy (tóm tắt)
```bash
# 1. build image cho ĐÚNG kiến trúc node EKS rồi push ECR
docker build --platform linux/amd64 -t $ECR/shortlink-backend:v1 apps/backend
docker push $ECR/shortlink-backend:v1        # (tương tự frontend)

# 2. trỏ kubectl vào EKS
aws eks update-kubeconfig --name shortlink-eks --region ap-southeast-1

# 3. deploy bằng Helm, override image sang ECR
helm upgrade --install shortlink ./k8s/helm \
  --set backend.image.repository=$ECR/shortlink-backend  --set backend.image.tag=v1 \
  --set frontend.image.repository=$ECR/shortlink-frontend --set frontend.image.tag=v1
```

---

## Sự cố #1 — Image sai kiến trúc (Apple Silicon → EKS amd64)
- **Triệu chứng:** pod `CrashLoopBackOff`, log `exec format error`.
- **Nguyên nhân:** build trên Mac ARM64 ra image arm64, nhưng node EKS `t3.small` là amd64.
- **Fix:** build với `docker build --platform linux/amd64 ...`.
- **Bài học:** luôn build image cho kiến trúc *đích* (node), không phải máy dev.

## Sự cố #2 — EKS không có dynamic storage sẵn
- **Triệu chứng:** `postgres-0` kẹt `Pending`; PVC `data-postgres-0` `Pending`.
- **Nguyên nhân:** EKS **không cài sẵn EBS CSI driver** → không ai cấp phát ổ đĩa EBS →
  PVC không bind (minikube có provisioner sẵn nên không gặp).
- **Fix:**
  1. Gắn `AmazonEBSCSIDriverPolicy` vào node role.
  2. Cài addon `aws-ebs-csi-driver`.
  3. Tạo `StorageClass` mặc định (`provisioner: ebs.csi.aws.com`, `type: gp3`).
  4. Xóa PVC/pod cũ để tạo lại theo StorageClass mới.
- **Bài học:** trên cloud, **dynamic volume provisioning phải tự bật** (CSI driver). Đây là
  thứ managed local cluster che mất.

## Sự cố #3 — Postgres không init trên EBS volume mới
- **Triệu chứng:** `postgres-0` chuyển sang `CrashLoopBackOff`; log
  `initdb: directory "/var/lib/postgresql/data" ... contains a lost+found directory`.
- **Nguyên nhân:** ổ EBS mới (ext4) luôn có `lost+found` → thư mục data "không rỗng" →
  Postgres từ chối khởi tạo.
- **Fix:** đặt `PGDATA=/var/lib/postgresql/data/pgdata` (ghi vào thư mục con, tránh `lost+found`).
- **Bài học:** khi mount block volume vào thư mục data của DB, dùng **subdirectory** cho data.

## Sự cố #4 (teardown) — `terraform destroy` kẹt DependencyViolation
- **Triệu chứng:** không xóa được subnet/security group (`DependencyViolation`); node role
  không xóa được (`DeleteConflict`).
- **Nguyên nhân:** những thứ tạo **ngoài Terraform** giữ tài nguyên: policy gắn tay vào node
  role, ENI/Load Balancer sót lại sau khi xóa cluster.
- **Fix:**
  1. `helm uninstall` + `kubectl delete pvc --all` (để CSI xóa EBS volume).
  2. `aws iam detach-role-policy` gỡ policy gắn tay khỏi node role.
  3. Xóa ENI/ELB mồ côi (hoặc chờ vài phút rồi `terraform destroy` lại).
- **Bài học:** thứ tạo ngoài IaC phải dọn ngoài IaC. Kiểm ENI/ELB/EIP mồ côi sau khi teardown.

---

## Điều rút ra tổng quát
Managed local cluster (minikube) che rất nhiều thứ: storage provisioning, kiến trúc image,
init trên block volume, và dọn dẹp tài nguyên phụ thuộc. **Chỉ khi chạm cloud thật mới lộ ra
— và biết xử lý chúng chính là khác biệt giữa "học tool" và "vận hành được".**

## Kiểm tra teardown sạch (không sót tiền)
```bash
aws eks list-clusters --region ap-southeast-1                     # trống
aws ec2 describe-nat-gateways --filter "Name=tag:Project,Values=shortlink" \
  --query "NatGateways[?State!='deleted'].NatGatewayId" --output text   # trống
aws ec2 describe-addresses --query "Addresses[?AssociationId==null]" --output text  # trống (EIP)
aws ec2 describe-volumes --filters "Name=status,Values=available" \
  --query "Volumes[].VolumeId" --output text                      # trống (EBS mồ côi)
```

## CV
*Deployed a containerized app to a real AWS EKS cluster with images from ECR; diagnosed and
resolved production storage issues (EBS CSI driver, PVC provisioning, Postgres-on-EBS init)
and ensured a clean, orphan-free teardown.*
