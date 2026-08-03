# Phase 3 — Cần nhớ gì để đi làm (cheat-sheet)

> Không cần thuộc YAML. Cần nắm 3 tầng dưới đây. Ôn cái này trước phỏng vấn.

---

## TẦNG 1 — Tư duy phải HIỂU (nền tảng, hỏi kiểu gì cũng trả lời được)

1. **Declarative:** bạn khai báo *trạng thái mong muốn* ("2 pod backend"), K8s *liên tục*
   ép thực tế khớp mong muốn. Pod chết → tự tạo lại. Đây là bản chất K8s.
2. **Pod là phù du** (sinh/tử liên tục, IP đổi) → không ai gọi thẳng pod. Gọi qua
   **Service** (tên + IP ổn định, tự chia tải tới các pod sống).
3. **4 object và vai trò:**
   - `Deployment` — giữ N pod stateless giống nhau, tự thay pod chết, rolling update.
   - `Service` — địa chỉ mạng ổn định tới nhóm pod.
   - `HPA` — tự tăng/giảm số pod theo tải.
   - `StatefulSet` — như Deployment nhưng cho app *có trạng thái* (DB) — cần danh tính
     + ổ đĩa (PVC) cố định.

## TẦNG 2 — Cơ chế phải NẮM (đây là chỗ phân biệt hiểu thật vs học vẹt)

### 3 "sợi dây nối" — checklist review mọi manifest
1. Deployment `selector.matchLabels` **==** `template.metadata.labels` (lệch → pod loạn).
2. Service `selector` **==** nhãn pod (lệch → gọi không tới, `kubectl get endpoints` rỗng).
3. HPA `scaleTargetRef.name` **==** tên Deployment (lệch → không scale).

### HPA hoạt động thế nào
- Công thức: **`desiredReplicas = ceil(currentReplicas × CPU_hiện_tại / CPU_mục_tiêu)`**
  - Ví dụ thật đã chạy: `ceil(2 × 210/60) = 7 pod`.
- **`resources.requests.cpu` BẮT BUỘC** — vì "% CPU" = CPU thực ÷ requests. Không có
  requests → không có mẫu số → HPA hiện `<unknown>` → không scale.
- **`metrics-server`** là thứ đo CPU cho HPA. Thiếu nó → cũng `<unknown>`.
- **Scale UP nhanh, scale DOWN chậm** (mặc định chờ ~5 phút) để tránh giật cục.

### Liveness vs Readiness probe (câu hỏi kinh điển)
- **liveness** = "còn sống không?" → fail thì **giết & tạo lại pod**. (dùng `/healthz` nhẹ)
- **readiness** = "sẵn sàng nhận khách chưa?" → fail thì **ngừng gửi traffic** (không giết).
  (dùng `/readyz` kiểm DB+Redis). Thiếu readiness → deploy bị downtime.

### resources: requests vs limits
- `requests` = mức đảm bảo → dùng để **xếp pod vào node** + **HPA tính %**.
- `limits` = trần cứng → vượt RAM limit bị **OOMKilled**; vượt CPU limit bị **throttle**.

## TẦNG 3 — Thao tác phải LÀM ĐƯỢC (cơ bắp tay chân)

### Quy trình deploy local (nhớ 4 nhịp)
```
1. docker compose build
2. minikube image load <image>        # cluster không thấy image máy bạn -> phải nạp
3. helm upgrade --install shortlink ./k8s/helm
4. kubectl get pods,svc,hpa           # verify: pod Running, hpa hiện %  không phải <unknown>
```

### kubectl dùng hằng ngày
```bash
kubectl get pods [-w]                 # xem / theo dõi realtime
kubectl describe pod <pod>            # chi tiết + EVENTS (vàng khi debug)
kubectl logs [-f] <pod>              # log [realtime]
kubectl exec -it <pod> -- sh          # chui vào pod
kubectl rollout status deploy/backend # chờ deploy xong
kubectl rollout restart deploy/backend
kubectl config current-context        # LUÔN kiểm trước khi thao tác (đừng lỡ tay lên EKS)
```

### helm dùng hằng ngày
```bash
helm upgrade --install <name> <chart>   # 1 lệnh dùng mãi (cài hoặc cập nhật)
helm template <name> <chart>            # xem YAML sẽ sinh ra, KHÔNG đụng cluster
helm history <name>                     # danh sách các bản đã deploy
helm rollback <name> <revision>         # cầm máu khi deploy hỏng
```

### Debug khi pod lỗi (quy trình 3 bước)
```
kubectl get pods           # 1. trạng thái gì?
kubectl describe pod <pod> # 2. đọc mục Events -> thường nói rõ nguyên nhân
kubectl logs <pod>         # 3. đọc log app
```
| Trạng thái | Nghĩa nhanh |
|---|---|
| `ImagePullBackOff` | không tìm thấy image (quên `image load` / sai tag) |
| `CrashLoopBackOff` | container chạy rồi chết liên tục (xem logs, thường sai env/DB) |
| `Pending` | không xếp được (thiếu CPU/RAM hoặc PVC) |
| HPA `<unknown>` | thiếu metrics-server hoặc thiếu `requests` |

---

## HELM — nhớ 1 câu
> **Template (cấu trúc) + Values (tham số) → Helm render → YAML → cluster.**
> Đổi hành vi bằng cách sửa *values*, không đụng *template*.
> Override 3 tầng: `values.yaml` < `-f file` < `--set` (cái sau đè cái trước).

---

## KHÔNG cần thuộc lòng (để khỏi mất thời gian sai chỗ)
- Cú pháp YAML từng field → **sinh bằng lệnh**:
  `kubectl create deployment x --image=y --dry-run=client -o yaml`
- Quên field nào → **tra tại chỗ**: `kubectl explain deployment.spec...`
- Chart chuẩn cho postgres/redis/prometheus → **dùng chart cộng đồng** (Bitnami), không tự viết.

---

## 10 câu phỏng vấn Phase 3 — tự trả lời được là đạt
1. Deployment, Service, Pod khác nhau chỗ nào?
2. Vì sao không gọi thẳng IP pod mà phải qua Service?
3. HPA scale dựa trên gì? Viết công thức.
4. Vì sao phải khai báo `resources.requests` thì HPA mới chạy?
5. Liveness vs readiness probe khác nhau thế nào?
6. Deploy bản mới bị lỗi thì rollback kiểu gì? → `helm rollback`
7. Pod `CrashLoopBackOff` / `ImagePullBackOff` — debug ra sao?
8. `port` vs `targetPort` trong Service?
9. Helm khác gì so với `kubectl apply` từng file?
10. Cùng 1 chart chạy được cả local lẫn prod bằng cách nào? → đổi `values`, `{{ if }}`
