# Phase 3 — Kubernetes + Helm + HPA (autoscaling)

## Làm gì
Chạy app trên Kubernetes bằng **Helm chart**, và **tự động scale** backend theo tải với
**Horizontal Pod Autoscaler** (2 → 8 pod). Làm trên **minikube** (local, miễn phí).

## Khái niệm cốt lõi
- **Declarative:** khai báo trạng thái mong muốn (2 pod), K8s tự giữ đúng; pod chết tự tạo lại.
- **Deployment / Service / HPA:** Deployment giữ pod · Service = địa chỉ mạng ổn định ·
  HPA tự đổi số pod theo CPU.
- **3 sợi dây phải khớp:** Deployment selector = pod labels · Service selector = pod labels ·
  HPA target = tên Deployment.
- **Công thức HPA:** `desired = ceil(current × CPU_hiện / CPU_mục_tiêu)`.
- **`resources.requests.cpu` BẮT BUỘC** (không có → HPA `<unknown>`, không scale).
- **Probe:** liveness (chết → tạo lại) vs readiness (chưa sẵn sàng → ngừng gửi traffic).

## Prerequisites
```bash
minikube version && kubectl version --client && helm version
```

## Các bước setup
```bash
# 1. tạo cluster + metrics-server (HPA cần để đọc CPU)
minikube start
minikube addons enable metrics-server
kubectl config current-context          # PHẢI là minikube (không phải EKS công ty)

# 2. nạp image vào cluster (cluster không thấy image máy bạn)
docker compose build
minikube image load url-shortener-devops-backend:latest
minikube image load url-shortener-devops-frontend:latest

# 3. deploy bằng Helm (idempotent: cài hoặc cập nhật)
helm upgrade --install shortlink ./k8s/helm

# 4. kiểm tra
kubectl get pods,svc,hpa
```

## Verify (Definition of Done)
- [ ] `kubectl get pods` — backend×2, frontend×2, redis, postgres đều `Running`
- [ ] `kubectl get hpa` — cột TARGETS hiện `cpu: X%/60%` (không phải `<unknown>`)
- [ ] Mở app: `kubectl port-forward svc/frontend 8080:80` → http://localhost:8080
- [ ] Bắn tải → pod tự tăng (xem Phase 6)

## Demo autoscaling nhanh
```bash
kubectl run loadgen --image=busybox --restart=Never -- /bin/sh -c \
  'for i in $(seq 1 12); do (while true; do wget -q -O- http://backend:8000/healthz >/dev/null 2>&1; done) & done; wait'
kubectl get hpa backend --watch          # thấy replicas 2 -> 8
kubectl delete pod loadgen --now         # dừng
```

## Vận hành hằng ngày
```bash
kubectl describe pod <pod>     # debug: đọc mục Events
kubectl logs -f <pod>          # xem log
helm rollback shortlink <rev>  # cầm máu khi deploy hỏng
```

## Chi tiết + cheat-sheet phỏng vấn
- [`../k8s/README.md`](../k8s/README.md) · [`../k8s/PHASE3-CHEATSHEET.md`](../k8s/PHASE3-CHEATSHEET.md)

## CV
*Deployed a multi-service app to Kubernetes via a Helm chart and configured Horizontal Pod
Autoscaler (verified 2→8 pods under load).*
