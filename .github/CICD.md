# Phase 4 — CI/CD Pipeline (giải thích & vận hành)

> 3 workflow trong `.github/workflows/`. Mục tiêu: mỗi thay đổi code đi qua các "cửa kiểm
> soát" tự động trước khi ra production.

## Tổng quan luồng

```
  Mở Pull Request                    Merge vào main                (thủ công, khi có AWS)
       │                                   │                              │
       ▼                                   ▼                              ▼
  ci.yml                            release.yml                    deploy-eks.yml
  lint + test + build         build & push image -> GHCR      push ECR + deploy EKS (Helm)
  (chặn merge nếu đỏ)          (miễn phí, dùng GITHUB_TOKEN)    (OIDC, không access key)
```

| Workflow | Kích hoạt | Làm gì | Cần AWS? |
|---|---|---|---|
| `ci.yml` | PR + push main | Lint (ruff), test (pytest), build FE, build 2 image | Không |
| `release.yml` | push main | Build & push `shortlink-backend/frontend` lên GHCR | Không |
| `deploy-eks.yml` | thủ công (`workflow_dispatch`) | Push ECR + `helm upgrade` lên EKS | Có |

## ⭐ Khái niệm phải nắm

### CI vs CD
- **CI** = kiểm chất lượng khi có PR (an toàn để merge chưa?).
- **CD** = đưa code đã duyệt ra chạy (push image / deploy).

### GHCR + `GITHUB_TOKEN` (dùng ở `release.yml`)
- GHCR = GitHub Container Registry. Đẩy image lên bằng `GITHUB_TOKEN` **tự cấp mỗi run**,
  chỉ cần khai `permissions: packages: write`. **Không phải tạo secret.**
- Tag mỗi image 2 nhãn: `:latest` và `:<commit-sha>`. Tag theo SHA để biết image thuộc
  commit nào và **rollback** chính xác.

### ⭐⭐ OIDC (dùng ở `deploy-eks.yml`) — câu hỏi phỏng vấn chắc chắn gặp
Cách CŨ (tệ): lưu AWS Access Key + Secret vào GitHub Secrets → key sống mãi, lỡ lộ là nguy.
Cách MỚI (OIDC): GitHub và AWS thiết lập **quan hệ tin cậy**. Mỗi lần chạy, GitHub xin AWS
một **credential ngắn hạn** (vài phút) bằng cách "assume role" — **không có key nào được lưu**.
- `permissions: id-token: write` cho phép GitHub tạo token OIDC.
- `role-to-assume` trỏ tới IAM Role bạn tạo, role này "tin" đúng repo của bạn.
- Ưu điểm: không key dài hạn, phân quyền chặt theo repo, tự hết hạn.

> Trả lời gọn khi phỏng vấn: *"Em dùng OIDC để GitHub Actions assume một IAM role và lấy
> credential tạm thời, không lưu access key dài hạn trong CI."*

## Kích hoạt `deploy-eks.yml` khi đã có AWS (Phase 2 + apply)
1. Terraform tạo: **ECR repos** (`shortlink-backend`, `shortlink-frontend`), **EKS cluster**,
   **IAM OIDC provider cho GitHub** + **IAM Role** (trust policy cho repo `lvtchuai/url-shortlink`).
2. Vào GitHub repo → **Settings → Secrets and variables → Actions → Variables** →
   thêm biến `AWS_ROLE_ARN` = ARN của role vừa tạo.
3. Vào tab **Actions → Deploy to EKS → Run workflow**.
4. Cần wiring thêm: `DATABASE_URL` trỏ RDS (đưa qua Secret/`--set`) vì `postgres.enabled=false`.

## Branch protection (bảo vệ `main`)
Bật ở **Settings → Branches**: yêu cầu PR + CI xanh mới được merge. Đây là "main bất khả
xâm phạm" — không ai push thẳng, mọi thay đổi qua review + CI.

## CV
*Built CI/CD with GitHub Actions: PR-gated CI (lint/test/build), automated image publishing
to GHCR, and a keyless OIDC-based deploy pipeline to EKS via Helm. Enforced branch protection
requiring green CI before merge.*
