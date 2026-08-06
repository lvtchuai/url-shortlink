# Phase 6 — Load test (k6) + bằng chứng HPA

## Làm gì
Bắn tải bằng **k6** để kiểm chứng backend chịu tải và **HPA tự scale 2 → 8**, rồi viết
báo cáo có số liệu (thay cho video).

![HPA scale 2→8](hpa-scaling.png)

## Khái niệm cốt lõi
- **VU (virtual user):** người dùng ảo bắn request liên tục. `stages` = kịch bản tải tăng/giảm.
- **⭐ Scale-up nhanh, scale-down chậm:** HPA thêm pod nhanh khi tải cao, nhưng giữ ~5 phút
  (`stabilizationWindowSeconds=300`) trước khi giảm → tránh "giật cục".
- **⭐ Bài học công cụ:** KHÔNG đo hiệu năng qua `kubectl port-forward` (nút thắt proxy đơn
  → bóp throughput, đội latency). Đo scale bằng generator chạy trong cluster.

## Prerequisites
```bash
brew install k6
kubectl get hpa backend        # HPA phải hiện % (không <unknown>)
```

## Các bước setup

### A. Đo throughput/latency bằng k6
File `loadtest/script.js` (ramp 1m→50, 3m→300, 1m→0 VU, endpoint `/healthz`).
```bash
kubectl port-forward svc/backend 8000:8000          # tab 1
k6 run loadtest/script.js | tee loadtest/k6-result.txt   # tab 2
```

### B. Đo autoscaling 2→8 (generator in-cluster — bỏ nút thắt port-forward)
```bash
# đưa HPA về 2 trước
kubectl scale deployment/backend --replicas=2

# tab A: ghi lại timeline số pod
( echo "=== HPA timeline ==="; while true; do \
   echo "$(date +%H:%M:%S)  $(kubectl get hpa backend --no-headers)"; sleep 10; done ) \
   | tee loadtest/hpa-timeline.txt

# tab B: bắn tải từ trong cluster
kubectl run loadgen --image=busybox --restart=Never -- /bin/sh -c \
  'for i in $(seq 1 12); do (while true; do wget -q -O- http://backend:8000/healthz >/dev/null 2>&1; done) & done; wait'

# ~3 phút sau, pod lên 8 -> dừng:
kubectl delete pod loadgen --now
```

## Verify (Definition of Done)
- [ ] k6: 0 request lỗi, có số RPS + p95
- [ ] `hpa-timeline.txt`: replicas đi `2 → 4 → 6 → 8` rồi giảm dần về 2
- [ ] Ảnh Grafana panel "Số backend pod" cho thấy đường lên/xuống

## Kết quả thực tế (tham khảo)
- 126,243 request, **0 lỗi**, ~420 req/s.
- HPA: `2 → 4 → 6 → 8` trong ~3 phút (CPU đỉnh 168%), giữ CPU ~60%, scale-down sau ~5 phút.

## Báo cáo đầy đủ: [`../loadtest/REPORT.md`](../loadtest/REPORT.md)

## CV
*Load-tested the backend with k6 (126k requests, 0 errors) and documented HPA autoscaling
2→8 with a metrics-based report — including honest analysis of measurement limitations.*
