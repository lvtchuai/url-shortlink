# Phase 4 — CI/CD (GitHub Actions, GHCR, OIDC)

## Làm gì
Tự động hóa: mỗi Pull Request → **CI** (lint + test + build); mỗi merge vào `main` → **CD**
(push image lên GHCR). Có sẵn workflow deploy EKS bằng **OIDC** (kích hoạt khi có AWS).

## Khái niệm cốt lõi
- **CI vs CD:** CI kiểm chất lượng khi có PR (an toàn để merge chưa?); CD đưa code đã duyệt ra chạy.
- **GHCR + `GITHUB_TOKEN`:** đẩy image lên GitHub Container Registry bằng token tự cấp mỗi
  run — chỉ cần `permissions: packages: write`, KHÔNG phải tạo secret.
- **⭐ OIDC:** thay vì lưu AWS access key trong GitHub, GitHub *assume* một IAM role để lấy
  credential ngắn hạn → không có key dài hạn bị lộ. `permissions: id-token: write`.
- **Tag theo commit SHA:** biết image nào từ commit nào → rollback chính xác.

## Prerequisites
- Repo đã ở trên GitHub, `gh` CLI đã đăng nhập.

## Các bước setup

### 1. CI (`.github/workflows/ci.yml`)
3 job song song: `backend` (ruff lint + pytest), `frontend` (npm build), `docker-build`
(build 2 image). Chạy khi có PR.

```bash
git checkout -b feature/ci
git add .github/workflows/ci.yml apps/backend/test_unit.py apps/backend/ruff.toml
git commit -m "phase-4: CI pipeline"
git push -u origin feature/ci
gh pr create --fill
gh pr checks --watch          # chờ 3 job xanh
```
> Lint bị đỏ? Pin bộ rule ruff trong `apps/backend/ruff.toml`: `[lint] select = ["E","F","I"]`.

### 2. CD lên GHCR (`.github/workflows/release.yml`)
Chạy khi push vào `main`. Dùng matrix build cả 2 image, đẩy lên GHCR bằng `GITHUB_TOKEN`.
```bash
gh pr merge --squash --delete-branch    # merge -> release.yml chạy
gh run watch                            # xem build-push xanh
gh api user/packages?package_type=container --jq '.[].name'   # thấy 2 package
```
Muốn khoe công khai: package → Settings → Change visibility → Public.

### 3. Branch protection (main)
Settings → Branches → require PR + require status checks (`backend`, `frontend`, `docker-build`).

### 4. Deploy EKS (`.github/workflows/deploy-eks.yml`) — chờ AWS
`workflow_dispatch` (chạy tay). Khi có AWS: tạo IAM OIDC provider + role, thêm biến
`AWS_ROLE_ARN` ở Settings → Variables, rồi Actions → Run workflow.

## Verify (Definition of Done)
- [ ] PR có 3 check xanh; merge bị chặn nếu đỏ
- [ ] Merge main → image `shortlink-backend/frontend` lên GHCR
- [ ] Branch protection bật cho `main`

## Chi tiết: [`../.github/README.md`](../.github/README.md)

## CV
*Built CI/CD with GitHub Actions: PR-gated CI (lint/test/build), automated image publishing
to GHCR, keyless OIDC deploy to EKS, and branch protection requiring green CI.*
