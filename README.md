# ShortLink — DevOps Portfolio Project

> URL shortener 3 tầng (React + FastAPI + PostgreSQL + Redis) chạy trên **AWS EKS**,
> dựng hạ tầng bằng **Terraform**, tự động deploy bằng **GitHub Actions**,
> giám sát bằng **Prometheus + Grafana**, và **tự động scale (HPA)** khi tải cao.
>
> Đây không phải app — app chỉ là cái cớ để khoe **toàn bộ vòng đời DevOps**.

---

## 0. Project này chứng minh điều gì (các dòng CV bạn kiếm được)

Làm xong, bạn có quyền viết những dòng này lên CV — **và demo được khi phỏng vấn**:

- Containerized a multi-service app (React + FastAPI) with optimized multi-stage Docker builds
- Provisioned AWS VPC, EKS, RDS infrastructure as code using Terraform
- Deployed and **autoscaled** Kubernetes workloads with Horizontal Pod Autoscaler
- Built a full CI/CD pipeline (test → build → push ECR → deploy EKS) with GitHub Actions
- Implemented observability with Prometheus, Grafana dashboards, and Alertmanager alerting
- Load-tested with k6 and demonstrated pods autoscaling 2 → 8 under load

> **Vũ khí bí mật:** một video/GIF 30 giây cho thấy Grafana khi bạn bắn tải — số pod
> tự nhảy từ 2 lên 8 rồi tự giảm về. Gắn link video này vào CV. Rất ít junior có.

---

## 1. Kiến trúc

```
                    ┌──────────────── AWS VPC (Terraform) ────────────────┐
                    │  Public subnets (2 AZ)                              │
  Internet ──▶ ALB ─┤     │  NAT Gateway                                  │
                    │     ▼                                               │
                    │  Private subnets (2 AZ)                             │
                    │  ┌──────────── EKS Cluster ──────────────────────┐  │
                    │  │  frontend  Deployment  ◀── HPA (CPU-based)    │  │
                    │  │  backend   Deployment  ◀── HPA (CPU-based)    │  │
                    │  │  redis     Deployment  (cache)                │  │
                    │  │  ── monitoring namespace ──                   │  │
                    │  │  Prometheus + Grafana + Alertmanager          │  │
                    │  └───────────────────────────────────────────────┘  │
                    │  RDS PostgreSQL (managed, private subnet)           │
                    └─────────────────────────────────────────────────────┘
        ▲
        │ push code → test → build image → push ECR → kubectl apply
   GitHub Actions
```

**Luồng dữ liệu app:** User tạo link → backend lưu Postgres + cache Redis → khi ai bấm
link rút gọn, backend đọc Redis (nhanh) → redirect. Redirect là endpoint dễ bắn tải →
dùng để demo autoscaling.

---

## 2. Tech stack

| Lớp | Công nghệ | Ghi chú |
|---|---|---|
| Frontend | React + Vite, Nginx (serve static) | Build ra static, đóng trong Nginx image |
| Backend | **Python FastAPI**, Uvicorn | Expose `/metrics` cho Prometheus qua `prometheus-fastapi-instrumentator` |
| Database | PostgreSQL (local: container, cloud: RDS) | |
| Cache | Redis | Có metric riêng để monitor |
| Container | Docker (multi-stage) + docker-compose | Phase 1 |
| IaC | Terraform | Phase 2 — dựng VPC, EKS, RDS, ECR |
| Orchestration | Kubernetes (EKS) + Helm | Phase 3 |
| CI/CD | GitHub Actions + Amazon ECR | Phase 4 |
| Observability | Prometheus + Grafana + Alertmanager (kube-prometheus-stack) | Phase 5 |
| Load test | k6 | Phase 6 — tạo tải để demo HPA |

---

## 3. Công cụ cần cài trước (prerequisites)

Cài và kiểm tra version:

```bash
docker --version              # 24+
kubectl version --client      # 1.29+
helm version                  # 3.14+
terraform --version           # 1.7+
aws --version                 # 2.x  (rồi chạy: aws configure)
kind --version                # 0.22+  (K8s local để dev miễn phí)
k6 version                    # cho load test (cài ở Phase 6)
```

> **macOS:** `brew install docker kubectl helm terraform awscli kind k6`

---

## 4. Cấu trúc repo (mục tiêu — bạn sẽ fill dần theo phase)

```
shortlink/
├── apps/
│   ├── frontend/          # React + Vite + Dockerfile
│   └── backend/           # FastAPI + Dockerfile
├── infra/
│   └── terraform/         # VPC, EKS, RDS, ECR modules
├── k8s/
│   └── helm/              # Helm chart cho app (Deployment, Service, HPA, Ingress)
├── monitoring/            # values cho kube-prometheus-stack + dashboard JSON
├── loadtest/             # script k6
├── .github/workflows/    # ci.yml, cd.yml
├── docker-compose.yml    # chạy cả stack ở local
└── docs/                 # sơ đồ, ảnh demo, ghi chú
```

---

## 5. QUY TẮC VÀNG khi làm — làm đúng cách người đi làm

Project này còn để **luyện quy trình**, không chỉ tool. Với **mỗi phase**:

1. Tạo 1 issue/ticket (dùng GitHub Issues): `Phase 1: Dockerize app`
2. Tạo branch: `git checkout -b feature/phase-1-dockerize`
3. Commit có ý nghĩa, gắn số issue: `git commit -m "phase-1: multi-stage Dockerfile for backend (#1)"`
4. Mở **Pull Request**, tự review lại diff của mình trước khi merge
5. Để CI (Phase 4 trở đi) chạy xanh rồi mới merge vào `main`
6. **Không bao giờ** `git push origin main` trực tiếp

> Khi phỏng vấn kể được "em làm project này qua Git flow chuẩn, mỗi tính năng 1 PR" —
> đó là điểm cộng lớn, vì nó cho thấy bạn hiểu *cách vận hành*, không chỉ tool.

---

# LỘ TRÌNH BUILD THEO PHASE

Mỗi phase có: **Mục tiêu → Việc làm → Lệnh → Definition of Done (DoD) → dòng CV.**
Làm tuần tự. Đừng nhảy phase — mỗi phase dựa trên phase trước.

---

## Phase 0 — App chạy được ở local (nền móng)

**Mục tiêu:** có FE + BE + DB chạy được bằng tay, trước khi đóng gói.

**Việc làm:**
- `apps/backend`: FastAPI với 3 endpoint:
  - `POST /shorten` — nhận URL dài, trả về mã ngắn (lưu Postgres, cache Redis)
  - `GET /{code}` — tra Redis → Postgres → HTTP 302 redirect
  - `GET /healthz` — health check (K8s cần), `GET /metrics` — cho Prometheus
- `apps/frontend`: React 1 trang: ô nhập URL + nút "Shorten" + hiện link kết quả.
- Postgres + Redis: tạm chạy bằng Docker container để dev.

**DoD:** mở trình duyệt, dán URL, bấm Shorten, ra link ngắn, bấm link → redirect đúng.

> Backend chỉ ~150 dòng. Đừng cầu kỳ — mục tiêu là hạ tầng, không phải app.

---

## Phase 1 — Dockerize (yêu cầu #1)

**Mục tiêu:** đóng gói FE + BE thành image tối ưu, chạy cả stack bằng 1 lệnh.

**Việc làm & khái niệm cốt lõi — multi-stage build:**
tách "môi trường build" (nặng) khỏi "image chạy" (nhẹ) → image nhỏ, an toàn.

`apps/backend/Dockerfile`:
```dockerfile
# ---- build stage ----
FROM python:3.12-slim AS builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---- runtime stage ----
FROM python:3.12-slim
WORKDIR /app
COPY --from=builder /install /usr/local
COPY . .
# Không chạy bằng root (bảo mật)
RUN useradd -m appuser
USER appuser
EXPOSE 8000
HEALTHCHECK CMD curl -f http://localhost:8000/healthz || exit 1
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

`apps/frontend/Dockerfile` (build React rồi serve bằng Nginx):
```dockerfile
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=builder /app/dist /usr/share/nginx/html
EXPOSE 80
```

`docker-compose.yml` — dựng cả frontend + backend + postgres + redis để chạy local:
```bash
docker compose up --build
# mở http://localhost:3000
```

**DoD:**
- `docker compose up --build` dựng nguyên stack, app hoạt động y hệt Phase 0.
- Image frontend ~76MB (Nginx alpine + static). Image backend ~300MB — bình thường
  với Python; multi-stage vẫn giúp không mang trình biên dịch/tool build ra image chạy.
  (Muốn nhỏ hơn nữa: đổi sang `python:3.12-alpine` hoặc thư viện `psycopg` v3.)
- Kiểm tra không chạy bằng root: `docker compose exec backend whoami` → `appuser`.

**CV:** *Containerized a multi-service app with optimized multi-stage Docker builds.*

---

## Phase 2 — Hạ tầng bằng Terraform: VPC + nền tảng (yêu cầu #2)

**Mục tiêu:** dựng mạng AWS (VPC) và các thành phần quản lý (RDS, ECR, EKS) **bằng code**.

**Khái niệm:** *Infrastructure as Code* — hạ tầng nằm trong Git, tạo/xóa bằng lệnh,
tái lập được, và `destroy` để **không tốn tiền khi không dùng**.

**Việc làm** (`infra/terraform/`):
- Dùng module cộng đồng để đỡ phải viết tay:
  - `terraform-aws-modules/vpc/aws` — VPC 2 AZ, public + private subnet, NAT.
  - `terraform-aws-modules/eks/aws` — EKS cluster + managed node group.
  - `terraform-aws-modules/rds/aws` — PostgreSQL trong private subnet.
  - `aws_ecr_repository` — nơi lưu Docker image cho backend & frontend.
- Lưu **state** trên S3 + khóa bằng DynamoDB (chuẩn team, không để state ở máy).
- **Không hardcode** password RDS — dùng `variables` + AWS Secrets Manager.

**Lệnh:**
```bash
cd infra/terraform
terraform init
terraform plan      # xem trước sẽ tạo gì — LUÔN đọc plan trước khi apply
terraform apply     # dựng thật (mất ~15-20 phút cho EKS)
# ... dùng xong:
terraform destroy   # xóa sạch để khỏi tốn tiền
```

**DoD:**
- `terraform plan` chạy sạch, không lỗi.
- Sau `apply`: thấy VPC, EKS cluster, RDS, 2 ECR repo trên AWS Console.
- `aws eks update-kubeconfig --name shortlink --region <region>` → `kubectl get nodes` thấy node.

**CV:** *Provisioned AWS VPC, EKS, and RDS infrastructure as code using Terraform.*

> **Kỷ luật tiền bạc:** dev toàn bộ manifest/Helm/pipeline ở Phase 3-5 trên `kind`
> (local, miễn phí). Chỉ `terraform apply` lên AWS lúc quay demo, xong `destroy` ngay.

---

## Phase 3 — Kubernetes + Autoscaling (yêu cầu #3)

**Mục tiêu:** chạy app trên K8s, và **tự động scale** khi tải cao.

**Việc làm** (`k8s/helm/`): viết Helm chart gồm:
- `Deployment` cho frontend & backend (khai báo `resources.requests/limits` CPU/mem —
  bắt buộc để HPA hoạt động).
- `Service` + `Ingress` (qua AWS ALB) để lộ app ra ngoài.
- `HorizontalPodAutoscaler` cho backend:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: backend
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: backend
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60   # CPU > 60% thì thêm pod
```

**Lệnh:**
```bash
# Dev local trước cho khỏi tốn tiền:
kind create cluster --name shortlink
helm install shortlink ./k8s/helm
kubectl get pods,svc,hpa

# Cần metrics-server để HPA đọc được CPU (local):
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
```

**DoD:**
- `kubectl get pods` — tất cả `Running`.
- `kubectl get hpa` — cột TARGETS hiện % CPU (không phải `<unknown>`).
- Tự tay tăng tải nhẹ → thấy `kubectl get hpa` tăng replica.

**CV:** *Deployed and autoscaled Kubernetes workloads on EKS with Horizontal Pod Autoscaler.*

---

## Phase 4 — CI/CD pipeline (yêu cầu #4)

**Mục tiêu:** push code → tự động test → build image → đẩy ECR → deploy EKS.

**Việc làm** (`.github/workflows/`):
- `ci.yml` (chạy trên mọi PR): lint + `pytest` + `docker build` (chưa deploy).
- `cd.yml` (chạy khi merge vào `main`): build → push ECR → `helm upgrade` lên EKS.
- Dùng **OIDC** để GitHub Actions lấy quyền AWS **không cần lưu access key** (chuẩn bảo mật).

Khung `cd.yml`:
```yaml
name: CD
on:
  push:
    branches: [main]
jobs:
  deploy:
    runs-on: ubuntu-latest
    permissions:
      id-token: write   # cho OIDC
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.AWS_ROLE_ARN }}
          aws-region: ${{ vars.AWS_REGION }}
      - uses: aws-actions/amazon-ecr-login@v2
      - name: Build & push
        run: |
          docker build -t $ECR/backend:${{ github.sha }} apps/backend
          docker push $ECR/backend:${{ github.sha }}
      - name: Deploy
        run: |
          aws eks update-kubeconfig --name shortlink
          helm upgrade shortlink ./k8s/helm --set backend.image.tag=${{ github.sha }}
```

**DoD:**
- Mở 1 PR → thấy CI chạy, xanh mới merge được (bật branch protection cho `main`).
- Merge vào `main` → CD tự chạy → `kubectl get pods` thấy pod mới với image tag = commit SHA.
- Deploy tự động, **không cần bạn chạy lệnh tay**.

**CV:** *Built a full CI/CD pipeline (test → build → push → deploy) with GitHub Actions and OIDC.*

---

## Phase 5 — Monitoring & Alerting (yêu cầu #5)

**Mục tiêu:** nhìn được sức khỏe hệ thống, và được cảnh báo khi có sự cố.

**Việc làm** (`monitoring/`): cài **kube-prometheus-stack** (gói sẵn Prometheus +
Grafana + Alertmanager) bằng Helm:

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm install monitoring prometheus-community/kube-prometheus-stack \
  -n monitoring --create-namespace -f monitoring/values.yaml
```

- Backend đã expose `/metrics` (Phase 0) → thêm `ServiceMonitor` để Prometheus tự scrape.
- Grafana dashboard theo dõi: request/giây, latency p95, error rate, CPU/mem theo pod,
  **số replica hiện tại** (để thấy HPA hoạt động), Redis hit rate.
- Alertmanager: cảnh báo khi error rate > 5% hoặc pod restart liên tục.

**DoD:**
- `kubectl port-forward svc/monitoring-grafana 3000:80 -n monitoring` → mở Grafana thấy metric app.
- Tạo lỗi giả (tắt Redis) → thấy alert bắn ra.

**CV:** *Implemented observability with Prometheus, Grafana dashboards, and Alertmanager alerting.*

---

## Phase 6 — Load test & DEMO autoscaling (vũ khí CV)

**Mục tiêu:** chứng minh HPA hoạt động thật, quay lại làm bằng chứng.

**Việc làm** (`loadtest/`): script k6 bắn tải tăng dần vào endpoint redirect:
```javascript
import http from 'k6/http';
export const options = {
  stages: [
    { duration: '1m', target: 50 },   // tăng dần
    { duration: '3m', target: 500 },  // tải cao — HPA phải scale
    { duration: '1m', target: 0 },    // hạ tải — HPA phải scale về
  ],
};
export default function () {
  http.get('https://<your-domain>/abc123');
}
```

**Cách quay demo:**
1. Mở 2 màn hình: Grafana (panel số replica + CPU) và `watch kubectl get hpa,pods`.
2. Chạy `k6 run loadtest/script.js`.
3. Quay lại cảnh: pod tăng **2 → 8** khi tải cao, rồi tự giảm về **2** khi hết tải.
4. Xuất GIF/video, để trong `docs/`, gắn link vào CV & README.

**DoD:** có 1 video/GIF cho thấy đường replica đi lên rồi đi xuống theo tải.

**CV:** *Load-tested with k6 and demonstrated Kubernetes HPA scaling pods 2 → 8 under load.*

---

## 6. Quản lý chi phí (đọc kỹ — cho sinh viên)

EKS control plane ~$0.10/giờ + node EC2. Để giữ chi phí thấp:

- **Dev mọi thứ trên `kind` (local, $0)** — Phase 1,3,4,5 làm được hết ở local.
- Chỉ `terraform apply` lên AWS khi cần **quay demo Phase 6 / chụp ảnh CV**.
- **`terraform destroy` ngay khi xong.** Đặt báo thức nhắc mình.
- Bật **AWS Budgets** cảnh báo khi vượt $10.
- Dùng node nhỏ (`t3.small`), 2 node là đủ.

> Kỷ luật apply/destroy giữ tổng chi phí thường dưới ~$10–20 cho cả project.

---

## 7. Cách trình bày trên CV & phỏng vấn

**Trên CV** — 1 dòng tiêu đề + link GitHub + link video demo:
> **ShortLink — Cloud-Native URL Shortener** · [GitHub] · [Demo video]
> React/FastAPI trên AWS EKS; Terraform IaC; GitHub Actions CI/CD; Prometheus/Grafana;
> HPA autoscaling 2→8 verified by k6 load test.

**Câu hỏi phỏng vấn sẽ hỏi — chuẩn bị trả lời:**
- "Nếu deploy bản mới bị lỗi, em rollback thế nào?" → `helm rollback` / giữ image tag cũ.
- "Vì sao dùng multi-stage build?" → image nhỏ, ít lỗ hổng, không mang tool build ra prod.
- "HPA scale dựa trên gì?" → CPU utilization; cần `resources.requests` mới tính được %.
- "State của Terraform để đâu?" → S3 + DynamoDB lock, không để local.
- "Làm sao secret không lộ?" → Secrets Manager + OIDC, không hardcode, không commit key.

---

## 8. Thứ tự làm gợi ý (nếu mỗi ngày làm ~2-3 tiếng)

| Tuần | Phase |
|---|---|
| Tuần 1 | Phase 0 + 1 (app + docker) |
| Tuần 2 | Phase 3 trên `kind` (K8s local, chưa tốn tiền) |
| Tuần 3 | Phase 4 (CI/CD) + Phase 2 (Terraform) |
| Tuần 4 | Phase 5 (monitoring) + Phase 6 (demo) + viết README kể chuyện |

---

## Bước tiếp theo

Xong playbook này. Khi bạn sẵn sàng, nói tôi **"scaffold Phase 0 + 1"** — tôi sẽ dựng
code app FastAPI + React + Dockerfile + docker-compose để bạn chạy được cả stack ở local
ngay hôm nay, rồi đi tiếp từng phase.
