# Phase 5 — Monitoring (Prometheus + Grafana): Hướng dẫn cho người mới

> Mục tiêu: bạn hiểu **dây chuyền giám sát** hoạt động ra sao và tự dựng lại được.
> Đọc từ trên xuống. Mọi bước dưới đây đã được chạy thật và verify.

---

## 0. Vấn đề: làm sao biết hệ thống đang khỏe hay ốm?

Khi app chạy trên nhiều pod/nhiều máy, bạn KHÔNG thể SSH vào từng cái để xem. Cần một
nơi tập trung trả lời: *bao nhiêu request/giây? chậm không? lỗi không? mấy pod đang chạy?*
→ Đó là **observability (khả năng quan sát)**.

---

## 1. Dây chuyền 4 vai — nhớ cái này là hiểu tất cả

```
  App (backend)          Prometheus              Grafana            Alertmanager
  phơi số ở /metrics  →  ghé lấy (scrape) &  →   vẽ biểu đồ    ⟶   gửi cảnh báo khi
  rồi ngồi im            lưu theo thời gian      từ số đó           số vượt ngưỡng
```

| Vai | Nhiệm vụ |
|---|---|
| **Metric** | Một con số theo thời gian (req/s, CPU, số pod...) |
| **`/metrics`** | Trang app tự phơi số. Backend đã có sẵn (thư viện `prometheus-fastapi-instrumentator`) |
| **Prometheus** | Kho lưu metric + bộ thu thập. **Chủ động ghé** `/metrics` lấy số (PULL) |
| **Grafana** | Vẽ dashboard từ số của Prometheus |
| **Alertmanager** | Nhận alert từ Prometheus rồi gửi đi (email/Slack) |

### Khái niệm QUAN TRỌNG NHẤT: mô hình PULL
App **không tự gửi** metric đi đâu. Nó chỉ phơi số ở `/metrics` và đứng im.
**Prometheus chủ động ghé qua lấy** (gọi là *scrape*), mặc định mỗi 15–30s.
→ Ngược trực giác, nhưng đây là bản chất Prometheus (và là câu hỏi phỏng vấn).

---

## 2. Vì sao dùng `kube-prometheus-stack`?

Lắp tay từng cái rất cực. `kube-prometheus-stack` là **một gói Helm** cài sẵn:
- Prometheus + Grafana + Alertmanager
- **Prometheus Operator** — bộ điều khiển cho phép khai báo cấu hình bằng object K8s
  (ServiceMonitor, PrometheusRule) thay vì sửa file config bằng tay
- **node-exporter** (đo CPU/RAM máy) + **kube-state-metrics** (đo trạng thái K8s: số pod...)
- Grafana đã **tự nối sẵn** Prometheus làm datasource + nhiều dashboard K8s có sẵn

---

## 3. Các bước dựng (đã chạy thật)

### Bước 1 — Cài stack
```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm install monitoring prometheus-community/kube-prometheus-stack \
  -n monitoring --create-namespace -f monitoring/values.yaml
```
Chờ mọi pod Running: `kubectl get pods -n monitoring` (mất vài phút vì kéo nhiều image).

### Bước 2 — Dạy Prometheus scrape app của bạn: ServiceMonitor
Sau bước 1, Prometheus mới đo Kubernetes, **chưa biết app bạn**. Phải khai báo:
```bash
kubectl apply -f monitoring/servicemonitor.yaml
```
`ServiceMonitor` nói: *"Prometheus ơi, hãy ghé Service có nhãn `app=backend`, cổng `http`,
đường dẫn `/metrics`, mỗi 15s"*. Operator tự cập nhật Prometheus — **bạn không sửa config tay**.

> Điều kiện để nó chạy:
> 1. Service backend phải có **cổng đặt tên** (`name: http`) — ServiceMonitor trỏ theo tên.
> 2. Trong `values.yaml` đặt `serviceMonitorSelectorNilUsesHelmValues: false` để Prometheus
>    chịu nhận ServiceMonitor mình tự viết. (Nếu quên -> nó lặng lẽ bỏ qua, rất dễ tưởng sai.)

Kiểm tra đã scrape được: Prometheus UI → **Status → Targets** → thấy `backend` **UP**.

### Bước 3 — Dashboard Grafana (nạp tự động qua ConfigMap)
```bash
kubectl apply -f monitoring/dashboard-configmap.yaml
```
Grafana có "sidecar" tự dò mọi ConfigMap gắn nhãn `grafana_dashboard: "1"` và nạp dashboard
bên trong. → Dashboard nằm trong Git (tái lập được), không phải click tay.

### Bước 4 — Cảnh báo: PrometheusRule
```bash
kubectl apply -f monitoring/alert-rules.yaml
```
Khai báo luật: `BackendDown` (pod chết >1 phút) và `HighErrorRate` (lỗi 5xx >5%).
Khi `expr` đúng liên tục đủ lâu (`for`) → alert kích hoạt → Alertmanager gửi đi.

---

## 4. Truy cập (port-forward)
```bash
# Grafana:
kubectl port-forward -n monitoring svc/monitoring-grafana 3000:80
#   -> http://localhost:3000   (đăng nhập admin / admin)
#   -> Dashboards -> "ShortLink — App Overview"

# Prometheus:
kubectl port-forward -n monitoring svc/monitoring-kube-prometheus-prometheus 9090:9090
#   -> http://localhost:9090   (Status->Targets, tab Alerts)
```
Lấy mật khẩu Grafana nếu quên:
```bash
kubectl get secret -n monitoring monitoring-grafana -o jsonpath="{.data.admin-password}" | base64 -d; echo
```

---

## 5. PromQL — ngôn ngữ hỏi số của Prometheus (mức nhập môn)

Dashboard của bạn dùng các câu này. Hiểu chúng là hiểu Grafana lấy số kiểu gì:

| Câu hỏi | PromQL |
|---|---|
| Request/giây theo endpoint | `sum by (handler) (rate(http_requests_total{job="backend"}[1m]))` |
| Độ trễ p95 | `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{job="backend"}[5m])))` |
| Số backend pod (xem HPA) | `count(up{job="backend"})` |
| Tỉ lệ lỗi 5xx (%) | `100 * sum(rate(http_requests_total{job="backend",status=~"5.."}[5m])) / sum(rate(http_requests_total{job="backend"}[5m]))` |

Nhớ 3 ý:
- **`rate(...[1m])`** = tốc độ tăng trung bình mỗi giây của một counter trong 1 phút. Counter
  chỉ tăng, nên xem "tốc độ" mới có nghĩa, không xem giá trị thô.
- **`sum by (label)`** = cộng gộp, nhóm theo nhãn (giống GROUP BY trong SQL).
- **`{job="backend"}`** = lọc theo nhãn (chỉ lấy metric của backend).

> Mẹo: đừng đoán tên metric. Xem thẳng app phơi gì:
> `curl http://backend:8000/metrics | grep "# HELP"`.

---

## 6. Demo cho CV: nhìn HPA scale trên Grafana

Đây là "vũ khí CV" — Phase 6 sẽ bắn tải bằng k6, còn bản nhanh:
```bash
# bắn tải:
kubectl run loadgen --image=busybox --restart=Never -- /bin/sh -c \
  'for i in 1 2 3 4 5 6 7 8; do (while true; do wget -q -O- http://backend:8000/healthz >/dev/null 2>&1; done) & done; wait'
```
Mở dashboard "ShortLink — App Overview", panel **"Số backend pod"** — quay lại cảnh đường
này đi từ 2 lên 8 khi tải cao, rồi tự về 2. Dừng tải: `kubectl delete pod loadgen --now`.

---

## 7. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân | Xử lý |
|---|---|---|
| Target backend không xuất hiện trong Prometheus | ServiceMonitor không khớp | Kiểm nhãn Service `app=backend`, cổng có `name: http`, `namespaceSelector` đúng ns |
| Target có nhưng `DOWN` | Sai path/cổng | Kiểm `path: /metrics`, `port: http` |
| ServiceMonitor bị bỏ qua | Prometheus không chịu nhận | `serviceMonitorSelectorNilUsesHelmValues: false` trong values |
| Dashboard không hiện | Sai nhãn ConfigMap | Phải là `grafana_dashboard: "1"`, đúng namespace `monitoring` |
| Panel "No data" | Sai tên metric / datasource | Kiểm tên metric thật ở `/metrics`; datasource uid `prometheus` |

---

## 8. Definition of Done — Phase 5 xong khi:
- [ ] `kubectl get pods -n monitoring` — mọi pod Running
- [ ] Prometheus **Targets**: `backend` **UP** (cả 2 pod)
- [ ] Truy vấn được `http_requests_total{job="backend"}` ra số
- [ ] Grafana mở được, thấy dashboard "ShortLink — App Overview" có dữ liệu
- [ ] 2 alert `BackendDown`, `HighErrorRate` hiện trong Prometheus tab Alerts
- [ ] Giải thích được mô hình PULL và ServiceMonitor làm gì

**CV:** *Implemented observability with Prometheus & Grafana on Kubernetes: instrumented
app metrics via ServiceMonitor, built dashboards, and configured Alertmanager rules.*

---

## 9. Dọn dẹp
```bash
kubectl delete -f monitoring/alert-rules.yaml -f monitoring/dashboard-configmap.yaml -f monitoring/servicemonitor.yaml
helm uninstall monitoring -n monitoring
```

## 10. Khi lên AWS
- Cùng cách làm, chỉ đổi context sang EKS.
- Gắn ổ đĩa bền (EBS) cho Prometheus giữ dữ liệu lâu; tăng `retention`.
- Đưa mật khẩu Grafana vào Secret; cho Alertmanager gửi vào Slack thật.
- Metric app không đổi gì — ServiceMonitor y hệt.
