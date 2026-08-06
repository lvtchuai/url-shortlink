# ShortLink — Tài liệu theo Phase

Bộ tài liệu này đi qua **toàn bộ vòng đời DevOps** của project, mỗi phase một file:
*làm gì → cách setup từng bước → verify → khái niệm cốt lõi*.

## Lộ trình đọc

| Phase | Nội dung | Tài liệu |
|---|---|---|
| 1 | Dockerize (multi-stage, compose) | [phase-1-dockerize.md](phase-1-dockerize.md) |
| 2 | Terraform VPC trên AWS (IaC) | [phase-2-terraform-vpc.md](phase-2-terraform-vpc.md) |
| 3 | Kubernetes + Helm + HPA autoscaling | [phase-3-kubernetes-hpa.md](phase-3-kubernetes-hpa.md) |
| 4 | CI/CD (GitHub Actions, GHCR, OIDC) | [phase-4-cicd.md](phase-4-cicd.md) |
| 5 | Monitoring (Prometheus + Grafana) | [phase-5-monitoring.md](phase-5-monitoring.md) |
| 6 | Load test (k6) + HPA evidence | [phase-6-loadtest.md](phase-6-loadtest.md) |

## Deploy cloud thật & sự cố
- [eks-lessons-learned.md](eks-lessons-learned.md) — deploy app lên EKS thật (ECR) + 4 sự cố cloud đã xử lý

## Tài liệu chuyên sâu (đọc thêm)
- Terraform giải thích code: [`../infra/terraform/TERRAFORM-GIAI-THICH.md`](../infra/terraform/TERRAFORM-GIAI-THICH.md)
- K8s cheat-sheet phỏng vấn: [`../k8s/PHASE3-CHEATSHEET.md`](../k8s/PHASE3-CHEATSHEET.md)
- Monitoring YAML giải thích: [`../monitoring/YAML-GIAI-THICH.md`](../monitoring/YAML-GIAI-THICH.md)
- CI/CD tổng quan: [`../.github/README.md`](../.github/README.md)
- Load test report: [`../loadtest/REPORT.md`](../loadtest/REPORT.md)

## Ảnh minh họa
- `aws-vpc.png` — sơ đồ VPC thật trên AWS (Phase 2)
- `hpa-scaling.png` — đồ thị HPA scale 2→8 (Phase 6)

> Nguyên tắc xuyên suốt: mỗi phase làm qua **Git flow** (branch → PR → CI → merge),
> ưu tiên **an toàn & kỷ luật chi phí** (dev trên local free, AWS apply→verify→destroy).
