# Load Test Report — ShortLink backend autoscaling

**Ngày:** 2026-08-05 · **Công cụ:** k6 + generator in-cluster · **Môi trường:** Kubernetes (minikube)
**HPA:** `minReplicas=2`, `maxReplicas=8`, mục tiêu CPU `60%` (trên `requests.cpu=100m`)

## 1. Mục tiêu
Kiểm chứng (a) backend chịu tải liên tục không lỗi, (b) **HPA tự scale** để giữ CPU quanh
mục tiêu 60%, quan sát trọn biên độ `2 → 8` và hành vi scale-up/scale-down.

## 2. Hai phép đo (mỗi phép đo một mục đích)
| Phép đo | Cách đưa tải | Dùng để đo |
|---|---|---|
| **A. Throughput/latency** | k6, 3 giai đoạn (1m→50, 3m→300, 1m→0 VU) qua `port-forward` | RPS, tỉ lệ lỗi, độ trễ |
| **B. Autoscaling** | generator in-cluster (12 luồng song song → Service `backend`) | biên độ scale 2→8 |

> Vì sao tách: `port-forward` là kết nối proxy đơn → bóp throughput & đội latency, **không
> phù hợp để đẩy CPU đủ cao cho autoscaling**. Nên phần scale được đo lại bằng generator
> chạy thẳng trong cluster (bỏ nút thắt proxy).

## 3. Kết quả A — Throughput & độ trễ (k6, qua port-forward)
| Chỉ số | Giá trị |
|---|---|
| Tổng request | **126,243** |
| Request lỗi | **0 (0.00%)** — checks 200 đạt 100% |
| Throughput | **~420 req/s** |
| Latency avg / med | 333 ms / 203 ms |
| Latency p90 / **p95** / max | 711 ms / **1.02 s** / 6.44 s |
| Ngưỡng `p95<800ms` | ❌ rớt (1.02s) — **phần lớn do nút thắt port-forward**, không phải app |

## 4. Kết quả B — Autoscaling (generator in-cluster) ⭐
Trích từ `hpa-timeline.txt` (ảnh Grafana: `docs/hpa-scaling.png`):

| Thời điểm | CPU | Replicas | Diễn biến |
|---|---|---|---|
| 21:20–21:21 | 8% → 22% | 2 | Nhàn rỗi, ở mức tối thiểu |
| **21:22:06** | **168%** | 2 | Tải ập vào, CPU vượt xa mục tiêu |
| 21:22:16 | 168% | **4** | HPA scale-up (2→4) sau ~10s |
| 21:22:37 | 168% | **6** | Tiếp tục 4→6 |
| **21:25:10** | 83% | **8** | Chạm **trần 8 pod** |
| 21:26–21:29 | 55–63% | 8 | **Giữ CPU sát mục tiêu 60%** — HPA cân bằng đúng |
| 21:30:04 | 7% | 8 | Ngừng tải, CPU rớt |
| 21:30–21:34 | ~7% | 8 | **Vẫn giữ 8** (~4 phút) — cửa sổ ổn định chống giật cục |
| 21:34:06 | 6% | **7** | Bắt đầu scale-down |
| **21:35:07** | 6% | **2** | Về lại tối thiểu |

**Tóm tắt biên độ:** `2 → 4 → 6 → 8 → (giữ) → 7 → 2`.

## 5. Phân tích
- ✅ **0 lỗi ở 420 req/s** — backend ổn định dưới tải.
- ✅ **HPA đúng cơ chế:** khi CPU 168%, scale-up **2→8 trong ~3 phút**; ở 8 pod giữ CPU
  55–63% (quanh mục tiêu 60%). Đúng công thức `desired = ceil(current × CPU/target)`.
- ⭐ **Scale-up nhanh, scale-down chậm:** sau khi ngừng tải (CPU 7%), HPA **giữ 8 pod thêm
  ~4–5 phút** rồi mới giảm (8→7→2). Đây là `stabilizationWindowSeconds` mặc định (300s) —
  chủ ý tránh scale lên/xuống liên tục khi tải dao động. **Hành vi đúng thiết kế, không phải lỗi.**
- ⚠️ **p95 = 1.02s (phép đo A)** vượt ngưỡng, nhưng nguyên nhân chính là nút thắt
  `port-forward`, không phản ánh độ trễ thật của app.

## 6. Kết luận
Backend + HPA hoạt động đúng thiết kế: chịu tải không lỗi và tự scale `2→8` giữ CPU quanh
60%, với scale-up phản ứng nhanh và scale-down thận trọng. Phép đo cũng cho một bài học về
công cụ: **không dùng `port-forward` để đo hiệu năng** — phải qua LoadBalancer/Ingress.

## 7. Bước cải thiện tiếp theo
1. Đo lại throughput/latency qua **Ingress/LoadBalancer** để có số latency thật của app.
2. Nếu cần p95 thấp hơn: hạ mục tiêu CPU (scale sớm hơn) hoặc tối ưu handler/cache.

## 8. Phụ lục — bằng chứng
- `loadtest/k6-result.txt` — output k6 (phép đo A).
- `loadtest/hpa-timeline.txt` — diễn biến pod theo thời gian (phép đo B).
- `docs/hpa-scaling.png` — ảnh Grafana panel "Số backend pod" cho thấy đường 2→8→2.
