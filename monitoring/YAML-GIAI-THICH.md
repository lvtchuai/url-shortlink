# Giải thích 4 file YAML trong `monitoring/` (và cách tái dùng cho project khác)

> Mục tiêu: hiểu **từng field**, phân biệt **phần boilerplate cố định** vs **phần phải đổi
> theo app**, để bạn bê nguyên bộ này sang project bất kỳ chỉ bằng vài chỉnh sửa.

## Bức tranh: 4 file = 4 vai trong dây chuyền

| File | Trả lời câu hỏi | Loại object |
|---|---|---|
| `values.yaml` | Cài & cấu hình bộ giám sát thế nào? | Helm values (ghi đè chart) |
| `servicemonitor.yaml` | Prometheus lấy metric từ đâu? | `ServiceMonitor` (CRD) |
| `dashboard-configmap.yaml` | Vẽ biểu đồ gì? | `ConfigMap` (Grafana tự nạp) |
| `alert-rules.yaml` | Khi nào báo động? | `PrometheusRule` (CRD) |

> **Điều kiện tiên quyết để tái dùng** (đúng cho MỌI project):
> 1. App phải **tự phơi `/metrics`** (nhúng thư viện instrument tương ứng ngôn ngữ:
>    Python `prometheus-fastapi-instrumentator`, Node `prom-client`, Go `client_golang`...).
> 2. **Service của app phải có cổng ĐẶT TÊN** (`name: http`) — ServiceMonitor trỏ theo tên.
> 3. Cluster đã cài **kube-prometheus-stack** (để có CRD `ServiceMonitor`, `PrometheusRule`
>    và Grafana sidecar tự nạp dashboard).

---

## FILE 1 — `values.yaml` (cấu hình bộ giám sát khi cài Helm)

File này ghi đè giá trị mặc định của chart `kube-prometheus-stack`.

```yaml
grafana:
  adminPassword: admin          # ĐỔI: production đưa vào Secret, đừng để plaintext
  service:
    type: ClusterIP             # CỐ ĐỊNH: truy cập qua port-forward (không mở ra ngoài)

prometheus:
  prometheusSpec:
    # 3 dòng "phép thuật" QUAN TRỌNG NHẤT — giữ nguyên cho mọi project:
    serviceMonitorSelectorNilUsesHelmValues: false
    podMonitorSelectorNilUsesHelmValues: false
    ruleSelectorNilUsesHelmValues: false
    retention: 3d               # ĐỔI: production để 15d–30d
    resources:
      requests: { cpu: 100m, memory: 256Mi }   # ĐỔI theo tài nguyên cluster

alertmanager:
  alertmanagerSpec:
    resources:
      requests: { cpu: 20m, memory: 64Mi }
```

| Khối | Cố định / Đổi | Ghi chú |
|---|---|---|
| `serviceMonitorSelectorNilUsesHelmValues: false` | **CỐ ĐỊNH — luôn giữ** | Không có nó, Prometheus **bỏ qua** ServiceMonitor bạn tự viết. Đây là lỗi "im lặng" hay gặp nhất. |
| `ruleSelectorNilUsesHelmValues: false` | **CỐ ĐỊNH** | Tương tự nhưng cho PrometheusRule (alert). |
| `retention`, `resources` | Đổi theo môi trường | Local nhẹ, prod nặng và giữ lâu hơn. |
| `grafana.adminPassword` | Đổi | Prod: `existingSecret` thay vì plaintext. |

**Cài với file này:**
```bash
helm install monitoring prometheus-community/kube-prometheus-stack \
  -n monitoring --create-namespace -f monitoring/values.yaml
```

> **Tái dùng:** file này gần như **bê nguyên** sang project khác. 3 dòng `...NilUsesHelmValues: false`
> là thứ bắt buộc phải có. Còn lại chỉ chỉnh retention/resources/mật khẩu.

---

## FILE 2 — `servicemonitor.yaml` (nối app vào Prometheus) ⭐ file quan trọng nhất để hiểu

Đây là "tờ khai" bảo Prometheus ghé scrape service nào.

```yaml
apiVersion: monitoring.coreos.com/v1     # CỐ ĐỊNH (API của Prometheus Operator)
kind: ServiceMonitor
metadata:
  name: backend                          # ĐỔI: tên gợi nhớ (thường = tên app)
  namespace: monitoring                  # CỐ ĐỊNH: đặt cạnh Prometheus
  labels:
    release: monitoring                  # ĐỔI nếu release Helm tên khác "monitoring"
spec:
  namespaceSelector:
    matchNames:
      - default                          # ĐỔI: namespace mà APP đang chạy
  selector:
    matchLabels:
      app: backend                       # ĐỔI: phải khớp label trên SERVICE của app
  endpoints:
    - port: http                         # ĐỔI: phải khớp TÊN cổng trên Service
      path: /metrics                     # ĐỔI nếu app phơi metric ở path khác
      interval: 15s                      # tùy chọn: mấy giây scrape một lần
```

**Cơ chế "3 cái phải khớp" — nhớ kỹ, đây là chỗ hay sai:**

```
ServiceMonitor.spec.selector.matchLabels  ──khớp──▶  Service.metadata.labels
ServiceMonitor.spec.namespaceSelector      ──trỏ──▶  namespace của Service
ServiceMonitor.spec.endpoints[].port       ──khớp──▶  Service.spec.ports[].name
```

| Field | Cố định / Đổi | Sai thì sao |
|---|---|---|
| `selector.matchLabels` | **ĐỔI** theo label Service của app | Không khớp → Prometheus không thấy target nào |
| `namespaceSelector.matchNames` | **ĐỔI** theo ns của app | Sai ns → không tìm ra Service |
| `endpoints.port` | **ĐỔI** theo tên cổng Service | Sai tên → target không lên (hoặc DOWN) |
| `endpoints.path` | Đổi nếu khác `/metrics` | Sai path → scrape 404 → DOWN |
| `apiVersion`, `kind` | CỐ ĐỊNH | — |

**Verify sau khi áp:** Prometheus UI → Status → Targets → thấy job này **UP**. Hoặc:
`up{job="<tên>"}` phải = 1.

> **Tái dùng:** copy file này, đổi 3 chỗ khớp (labels / namespace / port name) cho đúng
> Service app mới. Đây là 90% công việc "gắn monitoring vào app mới".

---

## FILE 3 — `dashboard-configmap.yaml` (dashboard dạng code)

Grafana có "sidecar" tự dò ConfigMap gắn nhãn đặc biệt và nạp dashboard bên trong.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shortlink-dashboard              # ĐỔI: tên tùy ý
  namespace: monitoring                  # CỐ ĐỊNH (nơi Grafana sidecar dò)
  labels:
    grafana_dashboard: "1"               # CỐ ĐỊNH — nhãn "phép thuật", thiếu là không nạp
data:
  shortlink.json: |                      # ĐỔI tên key; nội dung là JSON dashboard
    { ... panels ... }
```

Bên trong JSON, phần bạn quan tâm là **panel** và **truy vấn**:
```json
"targets": [
  {
    "datasource": { "type": "prometheus", "uid": "prometheus" },   // uid datasource
    "expr": "sum by (handler) (rate(http_requests_total{job=\"backend\"}[1m]))"
  }
]
```

| Phần | Cố định / Đổi |
|---|---|
| `labels.grafana_dashboard: "1"` | **CỐ ĐỊNH** — cơ chế auto-load dựa vào đúng nhãn này |
| `namespace: monitoring` | CỐ ĐỊNH (hoặc đúng ns Grafana sidecar quét) |
| `datasource.uid: "prometheus"` | CỐ ĐỊNH nếu dùng kube-prometheus-stack (uid mặc định là `prometheus`) |
| `expr` (câu PromQL) | **ĐỔI** theo tên metric của app mới |
| `title`, `uid`, tên panel | Đổi tùy ý |

**Lấy JSON dashboard ở đâu?** 2 cách thực tế:
1. Dựng bằng tay trong Grafana UI (kéo thả panel) → **Share → Export → Save to file** → nhét JSON vào ConfigMap.
2. Import dashboard cộng đồng từ [grafana.com/dashboards](https://grafana.com/grafana/dashboards/) (vd dashboard K8s, Node Exporter) bằng **ID**.

> **Tái dùng:** giữ nguyên vỏ ConfigMap + nhãn, thay phần JSON (đặc biệt các `expr`) theo
> metric của app mới. Mẹo: tạo/chỉnh trong Grafana UI cho nhanh rồi Export ra file.

---

## FILE 4 — `alert-rules.yaml` (luật cảnh báo)

```yaml
apiVersion: monitoring.coreos.com/v1     # CỐ ĐỊNH
kind: PrometheusRule
metadata:
  name: shortlink-alerts                 # ĐỔI: tên tùy ý
  namespace: monitoring                  # CỐ ĐỊNH
  labels:
    release: monitoring                  # ĐỔI nếu release khác tên
spec:
  groups:
    - name: shortlink.rules              # ĐỔI: tên nhóm
      rules:
        - alert: BackendDown             # ĐỔI: tên alert
          expr: up{job="backend"} == 0   # ĐỔI: biểu thức PromQL điều kiện báo
          for: 1m                        # phải đúng LIÊN TỤC bao lâu mới báo (chống báo giả)
          labels:
            severity: critical           # mức độ (dùng để định tuyến ở Alertmanager)
          annotations:
            summary: "Backend không phản hồi"   # nội dung hiển thị/gửi đi
```

**Giải phẫu một rule:**
- `expr` — biểu thức PromQL. Khi nó trả về kết quả (true/khác rỗng) → rule "active".
- `for` — phải đúng liên tục bấy lâu mới chuyển từ **Pending → Firing**. Chống báo động giả
  do dao động nhất thời.
- `labels.severity` — nhãn để Alertmanager quyết định gửi đi đâu (Slack/email/PagerDuty).
- `annotations` — văn bản người đọc (summary/description), hỗ trợ biến `{{ $labels.xxx }}`.

| Field | Cố định / Đổi |
|---|---|
| `apiVersion`, `kind` | CỐ ĐỊNH |
| `labels.release` | Đổi cho khớp release stack |
| `expr` | **ĐỔI** — trái tim của alert, theo metric app |
| `for`, `severity`, `annotations` | Đổi theo nhu cầu |

**Vài `expr` mẫu hay dùng lại:**
```promql
# service chết:
up{job="X"} == 0
# tỉ lệ lỗi 5xx > 5%:
100 * sum(rate(http_requests_total{job="X",status=~"5.."}[5m])) / sum(rate(http_requests_total{job="X"}[5m])) > 5
# độ trễ p95 > 1s:
histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{job="X"}[5m]))) > 1
# pod restart liên tục:
increase(kube_pod_container_status_restarts_total[15m]) > 3
```

> **Tái dùng:** đổi `job="X"` và ngưỡng theo app. Bộ `expr` mẫu trên dùng được cho hầu hết
> service HTTP.

---

## TÓM TẮT: bê bộ này sang project mới cần đổi gì?

Giả sử project mới có app tên `payment` (namespace `prod`, Service nhãn `app=payment`,
cổng tên `web`, phơi `/metrics`):

1. **Cài stack** (1 lần/cluster): `helm install ... -f values.yaml` — giữ nguyên values.
2. **servicemonitor.yaml** — đổi: `name: payment`, `namespaceSelector: [prod]`,
   `selector.matchLabels: {app: payment}`, `endpoints.port: web`.
3. **dashboard-configmap.yaml** — đổi tên + các `expr` (đổi `job="backend"` → `job="payment"`).
4. **alert-rules.yaml** — đổi các `expr` (`job="payment"`) + ngưỡng.

Và **điều kiện phía app**: (a) app phơi `/metrics`, (b) Service có cổng đặt tên.

Nắm được bảng "cố định vs đổi" ở trên, bạn gắn được monitoring vào bất kỳ app nào
trong ~15 phút.
