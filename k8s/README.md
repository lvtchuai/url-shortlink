# Phase 3 — Kubernetes: Hướng dẫn cặn kẽ

> Mục tiêu tài liệu này: bạn **hiểu tại sao** mỗi thứ tồn tại và **làm được bằng tay**,
> không chỉ copy lệnh. Đọc từ trên xuống lần đầu; các lần sau dùng như tra cứu.

---

## 0. Phase 3 giải quyết vấn đề gì?

Ở Phase 1, `docker-compose up` chạy app trên **một máy**. Vấn đề khi đi thật:

| Câu hỏi thực tế | docker-compose | Kubernetes |
|---|---|---|
| 1 container chết lúc 3h sáng thì sao? | Nằm chết luôn | K8s tự khởi động lại |
| Tải tăng gấp 10 lần? | Bạn phải tự sửa tay | HPA tự thêm pod |
| Deploy bản mới mà không downtime? | Khó | Rolling update sẵn có |
| Chạy trên nhiều máy? | Không | Đây là việc của K8s |

**Kubernetes = hệ điều hành cho cụm máy chủ.** Bạn *khai báo* trạng thái mong muốn
("tôi muốn 2 bản backend luôn chạy"), K8s *liên tục* làm cho thực tế khớp mong muốn đó.
Đây gọi là **declarative** — bạn mô tả *cái gì*, không phải *làm thế nào*.

---

## 1. Mô hình tư duy: các khái niệm K8s trong project này

Hình dung theo lớp, từ nhỏ đến lớn:

```
Container (image bạn build)
   └─ Pod            ← đơn vị nhỏ nhất K8s chạy; bọc 1 (hoặc vài) container
        └─ Deployment    ← quản lý nhiều Pod giống nhau: giữ đúng số lượng, tự thay pod chết, rolling update
             └─ Service      ← 1 địa chỉ mạng ổn định để gọi tới nhóm Pod (vì Pod sinh/tử liên tục, IP đổi)
                  └─ HPA         ← tự tăng/giảm số Pod trong Deployment theo tải
```

Các khái niệm dùng trong chart này:

| Khái niệm | Là gì | Dùng ở đâu trong project |
|---|---|---|
| **Pod** | Vỏ chạy container; đơn vị nhỏ nhất | Mỗi bản backend/frontend/redis là 1 pod |
| **Deployment** | Quản lý N pod stateless giống nhau | `backend`, `frontend`, `redis` |
| **Service** | Tên + IP ảo ổn định, load-balance tới các pod | `backend:8000`, `frontend:80`, `redis:6379`, `postgres:5432` |
| **HPA** | Horizontal Pod Autoscaler — tự đổi số pod theo CPU | Trên `backend`, 2→8 pod |
| **StatefulSet** | Như Deployment nhưng cho app *có trạng thái* (DB) | `postgres` (cần danh tính + ổ đĩa cố định) |
| **PVC** | PersistentVolumeClaim — xin ổ đĩa bền, pod chết dữ liệu còn | Ổ đĩa của postgres |
| **Secret** | Lưu dữ liệu nhạy cảm (mật khẩu), tách khỏi code | `shortlink-db` chứa mật khẩu DB |
| **Ingress** | Cửa vào HTTP từ ngoài, định tuyến theo host/path | Cổng vào (bật khi lên AWS ALB) |
| **Namespace** | "Thư mục" logic ngăn cách tài nguyên | Nên để app ở namespace `shortlink` riêng |

> **Vì sao Service quan trọng:** Pod là *phù du* — khi HPA scale hay pod chết, IP đổi
> liên tục. Không ai gọi thẳng IP pod. Ta gọi *Service* (`http://backend:8000`) — K8s tự
> phân giải tên đó ra các pod đang sống và chia tải. Đây là lý do trong chart các Service
> được đặt **tên cố định** (`backend`, `redis`, `postgres`) để frontend và biến môi trường
> trỏ tới được.

---

## 2. Kiến trúc app trên Kubernetes

```
                       ┌──────── Kubernetes cluster ─────────┐
  bạn ──port-forward──▶│  Service: frontend (80)             │
                       │        │ load-balance                │
                       │        ▼                             │
                       │   [frontend pod] [frontend pod]      │  ← nginx, proxy /api
                       │        │ gọi http://backend:8000     │
                       │        ▼                             │
                       │  Service: backend (8000) ◀── HPA ────┤  2→8 pod theo CPU
                       │        │                             │
                       │   [backend pod] × N                  │
                       │      │           │                   │
                       │      ▼           ▼                   │
                       │ Service:redis  Service:postgres      │
                       │  [redis pod]   [postgres pod + PVC]  │
                       └──────────────────────────────────────┘
```

Luồng: bạn → frontend Service → 1 frontend pod (nginx) → gọi `backend:8000` →
backend Service chia tải tới 1 backend pod → pod đó đọc/ghi `redis` + `postgres`.

---

## 3. Các file trong Helm chart (và vì sao Helm)

**Vì sao Helm mà không phải `kubectl apply` từng file YAML?**
Helm là "trình quản lý gói" cho K8s: gom nhiều file YAML thành 1 *chart*, cho phép
tham số hóa qua `values.yaml` (đổi replicas, image tag... không sửa template), và
`install / upgrade / rollback / uninstall` như một khối.

```
k8s/helm/
├── Chart.yaml            # metadata: tên, version chart
├── values.yaml           # THAM SỐ mặc định — nơi bạn chỉnh replicas, resources, HPA...
└── templates/            # khuôn YAML, điền giá trị từ values.yaml bằng {{ ... }}
    ├── secret.yaml       # mật khẩu DB + DATABASE_URL/REDIS_URL (không hardcode vào Deployment)
    ├── backend.yaml      # Deployment + Service + HPA của backend
    ├── frontend.yaml     # Deployment + Service của frontend
    ├── redis.yaml        # Deployment + Service của redis
    ├── postgres.yaml     # StatefulSet + Service (bọc trong {{ if postgres.enabled }})
    └── ingress.yaml      # Ingress (bọc trong {{ if ingress.enabled }})
```

**Điểm thiết kế quan trọng — đọc kỹ:**
- `resources.requests.cpu` trên backend là **bắt buộc** để HPA hoạt động (mục 6 giải thích).
- Mật khẩu nằm trong **Secret**, Deployment tham chiếu qua `secretKeyRef` — không viết
  mật khẩu thẳng vào Deployment. Đây là thói quen đúng ngay từ local.
- `postgres.enabled` cho phép **tắt Postgres in-cluster** khi lên AWS để dùng RDS —
  cùng một chart chạy được cả local lẫn cloud, chỉ đổi giá trị.

---

## 4. QUY TRÌNH DEPLOY — từng bước, kèm lý do

### Bước 1 — Tạo cluster local

**minikube** (đã kiểm chứng chạy tốt trên máy bạn):
```bash
minikube start
minikube addons enable metrics-server     # HPA cần (xem bước 3)
kubectl config current-context            # PHẢI là "minikube", KHÔNG phải context EKS
```
> ⚠️ Máy bạn có sẵn context EKS thật (`dev-eks-cluster`). Luôn kiểm tra context trước
> mọi lệnh để **không lỡ tay deploy lên cloud** (tốn tiền / ảnh hưởng hệ thống thật).

Thay thế bằng **kind**: `kind create cluster --name shortlink`.

### Bước 2 — Build và NẠP image vào cluster

```bash
# từ thư mục gốc project
docker compose build
minikube image load url-shortener-devops-backend:latest
minikube image load url-shortener-devops-frontend:latest
# (kind thì dùng: kind load docker-image <image> --name shortlink)
```

**Vì sao phải "load"?** Image bạn build nằm trong Docker trên máy bạn. Cluster
minikube/kind chạy trong một máy ảo/container *riêng*, không thấy Docker của bạn. Phải
"nạp" image vào trong cluster. Trên AWS (Phase 4) không cần bước này — pod kéo image từ
**ECR** (registry), và `imagePullPolicy: IfNotPresent` trong chart đảm bảo local dùng
image đã nạp thay vì cố kéo từ mạng.

### Bước 3 — metrics-server (bộ đo lường cho HPA)

Với minikube đã bật ở bước 1. Nếu cluster khác (kind), cài tay:
```bash
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl patch deployment metrics-server -n kube-system --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
```
**Vì sao cần:** HPA quyết định dựa trên CPU hiện tại của pod. Ai đo CPU đó? →
`metrics-server`. Không có nó, HPA hiện `<unknown>` và **không bao giờ scale**.

### Bước 4 — Deploy bằng Helm

```bash
helm upgrade --install shortlink ./k8s/helm
```
- `install` nếu chưa có, `upgrade` nếu đã có → **một lệnh duy nhất** dùng mãi.
- Sau này đổi bất cứ gì trong `values.yaml`, chạy lại đúng lệnh này để áp thay đổi.
- (Khuyến nghị gọn gàng: thêm `-n shortlink --create-namespace` để app ở namespace riêng.)

Xem trước YAML sẽ sinh ra mà **không** deploy (rất hữu ích để học/soát lỗi):
```bash
helm template shortlink ./k8s/helm | less
```

### Bước 5 — Kiểm tra hệ thống lên đúng

```bash
kubectl get pods                       # tất cả phải Running, cột READY 1/1
kubectl get svc                        # thấy backend, frontend, redis, postgres
kubectl get hpa                        # TARGETS phải hiện % (vd 6%/60%), KHÔNG phải <unknown>
kubectl rollout status deployment/backend   # chờ tới khi "successfully rolled out"
```

### Bước 6 — Mở app

```bash
kubectl port-forward svc/frontend 8080:80    # mở http://localhost:8080
# tab khác (để short_url http://localhost:8000/xxx redirect được):
kubectl port-forward svc/backend 8000:8000
```
**port-forward là gì:** tạo đường hầm tạm từ cổng trên máy bạn vào Service trong cluster —
cách nhanh nhất để truy cập app local mà chưa cần Ingress/LoadBalancer.

---

## 5. Cơ chế HPA — hiểu để giải thích khi phỏng vấn

Vòng lặp HPA (mặc định mỗi 15 giây):

```
1. metrics-server đo CPU thực tế của mỗi backend pod
2. HPA controller so với "requests" đã khai báo (100m) để ra % sử dụng
3. Tính số pod mong muốn theo CÔNG THỨC:

     desiredReplicas = ceil( currentReplicas × (CPU hiện tại / CPU mục tiêu) )

4. Điều chỉnh Deployment về số pod đó (trong khoảng min=2, max=8)
```

**Ví dụ đúng bằng số ta đã chạy thật:**
- Đang 2 pod, CPU đo được **210%**, mục tiêu **60%**.
- desired = ceil( 2 × (210 / 60) ) = ceil(7.0) = **7 pod** → khớp đúng thực tế!
- Khi lên 7 pod, tải chia đều → CPU tụt còn ~114% → tiếp tục nhích lên 8 (max).

**Vì sao `resources.requests.cpu` là bắt buộc:** "% CPU" của HPA = CPU thực tế ÷
`requests`. Không khai báo `requests` thì không có mẫu số → HPA không tính được → `<unknown>`.

**Vì sao scale-DOWN chậm:** mặc định HPA chờ **5 phút** ổn định trước khi giảm pod
(`stabilizationWindowSeconds`). Lý do: tránh "giật cục" (scale lên/xuống liên tục khi
tải dao động). Scale lên thì nhanh, scale xuống thì thận trọng — đây là chủ ý thiết kế.

---

## 6. Demo autoscaling (bản nhanh — bản đẹp bằng k6 ở Phase 6)

```bash
# Cửa sổ 1 — theo dõi:
kubectl get hpa backend --watch

# Cửa sổ 2 — bắn tải từ trong cluster:
kubectl run loadgen --image=busybox --restart=Never -- /bin/sh -c \
  'for i in 1 2 3 4 5 6 7 8; do (while true; do wget -q -O- http://backend:8000/healthz >/dev/null 2>&1; done) & done; wait'

# Xem pod tăng 2 → 8, sau đó dừng tải:
kubectl delete pod loadgen --now
```
Cách đọc `kubectl get hpa`: cột `TARGETS` = CPU hiện tại / mục tiêu; `REPLICAS` = số pod
đang chạy. Thấy TARGETS vọt lên rồi REPLICAS tăng theo = HPA đang làm việc.

---

## 7. Thao tác vận hành hằng ngày (kubectl bạn sẽ dùng nhiều nhất)

```bash
# XEM
kubectl get pods                          # danh sách pod + trạng thái
kubectl get pods -w                       # theo dõi realtime
kubectl describe pod <tên-pod>            # chi tiết + sự kiện (vàng khi debug)
kubectl logs <tên-pod>                    # log của pod
kubectl logs -f deploy/backend            # log realtime của deployment
kubectl exec -it <tên-pod> -- sh          # chui vào trong pod

# THAY ĐỔI
kubectl scale deployment/backend --replicas=5      # scale tay (HPA sẽ ghi đè lại)
helm upgrade shortlink ./k8s/helm --set backend.replicas=3   # đổi qua Helm
kubectl rollout restart deployment/backend         # khởi động lại toàn bộ pod

# ROLLBACK (khi deploy hỏng) — kỹ năng cốt lõi
helm history shortlink                     # xem các bản đã deploy
helm rollback shortlink <REVISION>         # quay về bản trước — "cầm máu" nhanh
```

> Câu phỏng vấn kinh điển: *"Deploy bản mới bị lỗi, xử lý sao?"*
> → `helm rollback shortlink <revision cũ>` để khôi phục ngay, rồi mới điều tra.

---

## 8. Xử lý lỗi thường gặp (troubleshooting)

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý |
|---|---|---|
| Pod `ImagePullBackOff` | Cluster không tìm thấy image | Chạy lại `minikube image load ...`; kiểm tra `imagePullPolicy: IfNotPresent` |
| Pod `CrashLoopBackOff` | Container chạy rồi chết liên tục | `kubectl logs <pod>` xem lỗi (thường do sai env / DB chưa lên) |
| Pod `Pending` mãi | Thiếu CPU/RAM hoặc PVC chưa gắn được | `kubectl describe pod <pod>` xem phần Events |
| HPA `TARGETS <unknown>` | Chưa có metrics-server, hoặc thiếu `resources.requests` | Bật metrics-server; kiểm tra requests trong values.yaml |
| `readiness probe failed` | `/readyz` fail vì DB/Redis chưa sẵn sàng | Bình thường lúc mới khởi động; nếu kéo dài, kiểm tra postgres/redis pod |
| App không mở được | Chưa port-forward, hoặc nhầm cổng | `kubectl port-forward svc/frontend 8080:80` |

**Quy trình debug chuẩn khi 1 pod có vấn đề:**
```bash
kubectl get pods                 # 1. pod nào lỗi, trạng thái gì?
kubectl describe pod <pod>       # 2. đọc mục Events ở cuối — thường nói rõ nguyên nhân
kubectl logs <pod>               # 3. đọc log ứng dụng
kubectl logs <pod> --previous    # 4. nếu đã restart, xem log lần chết trước
```

---

## 9. Definition of Done — Phase 3 coi như xong khi:

- [ ] `kubectl get pods` — backend×2, frontend×2, redis, postgres đều `Running` (READY 1/1)
- [ ] `kubectl get hpa` — TARGETS hiện `%` CPU, không phải `<unknown>`
- [ ] Mở được app qua `port-forward`, tạo + mở được link ngắn
- [ ] Bắn tải thấy pod tự tăng (2 → nhiều hơn), dừng tải thấy tự giảm về 2
- [ ] Giải thích được: Deployment vs Service vs HPA khác nhau chỗ nào, công thức HPA

**CV:** *Deployed and autoscaled Kubernetes workloads with Helm and Horizontal Pod
Autoscaler (verified 2→8 pods under load).*

---

## 10. Dọn dẹp

```bash
helm uninstall shortlink          # gỡ app, giữ cluster
kubectl delete pod loadgen --now  # nếu còn sót load generator
minikube stop                     # tắt cluster (giữ dữ liệu, bật lại nhanh)
minikube delete                   # xoá hẳn cluster
```

---

## 11. Khi lên AWS (Phase 2 + 4) — cùng chart, chỉ đổi giá trị

- Tắt Postgres in-cluster, dùng RDS: `--set postgres.enabled=false` + trỏ `DATABASE_URL` sang RDS.
- Bật cửa vào qua ALB: `--set ingress.enabled=true`.
- Đổi image từ `url-shortener-devops-*` sang URL ECR (Phase 4 CI/CD lo phần build & push).
- `helm upgrade` trỏ vào EKS thay vì minikube (đổi kube context).

> Đây chính là sức mạnh của cách làm này: **một Helm chart chạy được cả local lẫn
> production**, chỉ khác ở `values`. Không viết lại gì.
