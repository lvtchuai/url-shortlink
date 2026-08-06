# Phase 1 — Dockerize (đóng gói ứng dụng)

## Làm gì
Đóng gói frontend (React) và backend (FastAPI) thành **Docker image tối ưu**, và chạy cả
stack (FE + BE + Postgres + Redis) bằng **một lệnh** với `docker-compose`.

## Khái niệm cốt lõi
- **Multi-stage build:** tách "môi trường build" (nặng) khỏi "image chạy" (nhẹ) → image nhỏ,
  ít lỗ hổng, không mang tool build ra production.
- **Non-root:** container chạy bằng user thường (`appuser`), không phải root — giảm rủi ro.
- **docker-compose:** khai báo nhiều service + mạng + phụ thuộc trong 1 file, dựng bằng 1 lệnh.

## Prerequisites
```bash
docker --version    # 24+
```

## Các bước setup
File đã có sẵn: `apps/backend/Dockerfile`, `apps/frontend/Dockerfile`, `docker-compose.yml`.

```bash
cd /path/to/url-shortener-devops

# build + chạy cả stack
docker compose up --build
# frontend → http://localhost:3000
# backend  → http://localhost:8000/docs
```

## Verify (Definition of Done)
```bash
# app hoạt động: mở http://localhost:3000, tạo link ngắn, bấm -> redirect đúng

# backend KHÔNG chạy bằng root:
docker compose exec backend whoami        # -> appuser

# xem kích thước image (multi-stage giúp gọn):
docker images | grep url-shortener
```
- [ ] `docker compose up` dựng nguyên stack, app chạy đúng.
- [ ] `whoami` trả về `appuser` (không phải root).
- [ ] Image frontend ~76MB, backend ~300MB (bình thường với Python).

Dừng stack: `docker compose down` (thêm `-v` để xóa luôn dữ liệu Postgres).

## Điểm mấu chốt trong Dockerfile
```dockerfile
# backend — 2 stage:
FROM python:3.12-slim AS builder      # stage build: cài deps vào /install
...
FROM python:3.12-slim                 # stage runtime: chỉ copy deps đã build
COPY --from=builder /install /usr/local
RUN useradd -m appuser && USER appuser # không chạy root
```

## CV
*Containerized a multi-service app (React + FastAPI) with optimized multi-stage Docker builds,
non-root runtime, and a one-command local stack via docker-compose.*
