# Phase 5 — Monitoring (Prometheus + Grafana + Alertmanager)

## Làm gì
Giám sát hệ thống: Prometheus thu thập metric, Grafana vẽ dashboard, Alertmanager cảnh báo.
Cài bằng `kube-prometheus-stack`, nối app qua **ServiceMonitor**.

## Khái niệm cốt lõi
- **Dây chuyền 4 vai:** app phơi `/metrics` → Prometheus *ghé lấy* (scrape) & lưu → Grafana
  vẽ → Alertmanager báo.
- **⭐ Mô hình PULL:** app KHÔNG tự gửi metric đi; **Prometheus chủ động ghé lấy**.
- **ServiceMonitor:** tờ khai "hãy scrape service này" (chuẩn Operator, không sửa config tay).
- **PromQL:** ngôn ngữ hỏi số (`rate()`, `sum by()`, `histogram_quantile()`).

## Prerequisites
- Cluster đang chạy + app đã expose `/metrics` (backend đã có sẵn).
- Backend Service có cổng đặt tên (`name: http`) để ServiceMonitor trỏ tới.

## Các bước setup
```bash
# 1. cài cả stack (Prometheus + Grafana + Alertmanager + exporters)
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitoring prometheus-community/kube-prometheus-stack \
  -n monitoring --create-namespace -f monitoring/values.yaml
kubectl get pods -n monitoring -w        # chờ tất cả Running

# 2. dạy Prometheus scrape app
kubectl apply -f monitoring/servicemonitor.yaml

# 3. dashboard app (Grafana sidecar tự nạp ConfigMap có nhãn grafana_dashboard=1)
kubectl apply -f monitoring/dashboard-configmap.yaml

# 4. luật cảnh báo
kubectl apply -f monitoring/alert-rules.yaml
```

> ⚠️ Trong `monitoring/values.yaml` phải có `serviceMonitorSelectorNilUsesHelmValues: false`
> nếu không Prometheus sẽ lặng lẽ bỏ qua ServiceMonitor tự viết.

## Truy cập
```bash
kubectl port-forward -n monitoring svc/monitoring-grafana 3000:80
#   → http://localhost:3000  (admin/admin) → Dashboards → "ShortLink — App Overview"
kubectl port-forward -n monitoring svc/monitoring-kube-prometheus-prometheus 9090:9090
#   → http://localhost:9090  → Status→Targets (backend UP), tab Alerts
```

## Verify (Definition of Done)
- [ ] `kubectl get pods -n monitoring` — mọi pod Running
- [ ] Prometheus Targets: `backend` **UP**
- [ ] Query ra số: `up{job="backend"}` = 1, `http_requests_total{job="backend"}`
- [ ] Grafana có dashboard với dữ liệu
- [ ] 2 alert `BackendDown`, `HighErrorRate` hiện Inactive

## PromQL hay dùng
```promql
sum by (handler) (rate(http_requests_total{job="backend"}[1m]))          # req/s theo endpoint
histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{job="backend"}[5m])))  # p95
count(up{job="backend"})                                                  # số pod (xem HPA)
```

## Chi tiết + giải thích YAML
- [`../monitoring/README.md`](../monitoring/README.md) · [`../monitoring/YAML-GIAI-THICH.md`](../monitoring/YAML-GIAI-THICH.md)

## CV
*Implemented observability on Kubernetes with Prometheus, Grafana, and Alertmanager:
instrumented app metrics via ServiceMonitor, dashboards & alert rules as code.*
