# ShortLink — Cloud-Native DevOps Portfolio

[![CI](https://github.com/lvtchuai/url-shortlink/actions/workflows/ci.yml/badge.svg)](https://github.com/lvtchuai/url-shortlink/actions/workflows/ci.yml)
![Kubernetes](https://img.shields.io/badge/Kubernetes-HPA%202→8-326CE5?logo=kubernetes&logoColor=white)
![Terraform](https://img.shields.io/badge/IaC-Terraform-7B42BC?logo=terraform&logoColor=white)
![Observability](https://img.shields.io/badge/Observability-Prometheus%20%2B%20Grafana-E6522C?logo=prometheus&logoColor=white)

> A production-style **URL shortener** used to demonstrate the **full DevOps lifecycle** —
> containerization, Infrastructure as Code, Kubernetes autoscaling, CI/CD, and observability.
> The app is intentionally small; the **engineering around it** is the point.

---

## What this project demonstrates

| Area | Highlight |
|---|---|
| 🐳 **Containerization** | Multi-stage Docker builds, non-root images, `docker compose` full stack |
| ☸️ **Kubernetes** | Helm chart, HPA **verified scaling 2 → 8** under load (minikube); also **deployed to real EKS** pulling images from ECR |
| 🏗️ **Infrastructure as Code** | Production-grade Terraform **applied to real AWS**: reusable VPC module, per-environment isolation, remote state on S3 + DynamoDB locking |
| 🔄 **CI/CD** | GitHub Actions — PR-gated CI (lint/test/build), image publishing to GHCR, keyless **OIDC** deploy to EKS |
| 📊 **Observability** | Prometheus + Grafana + Alertmanager, custom `ServiceMonitor`, dashboards & alert rules as code |
| 📈 **Load testing** | k6 — 126k requests, **0 errors**, documented autoscaling behavior |

---

## Architecture

```
                    ┌──────────────── AWS VPC (Terraform) ────────────────┐
                    │  Public subnets (2 AZ) — ALB, NAT Gateway           │
  Internet ──▶ ALB ─┤                                                     │
                    │  Private subnets (2 AZ)                             │
                    │  ┌──────────── EKS / Kubernetes ────────────────┐   │
                    │  │  frontend (React+Nginx)  ◀── HPA             │   │
                    │  │  backend  (FastAPI)      ◀── HPA 2→8         │   │
                    │  │  redis (cache)                               │   │
                    │  │  ── monitoring ── Prometheus/Grafana/Alert   │   │
                    │  └──────────────────────────────────────────────┘  │
                    │  RDS PostgreSQL (private)                           │
                    └─────────────────────────────────────────────────────┘
        ▲
        │  push → CI (lint/test/build) → GHCR → (OIDC) deploy EKS
   GitHub Actions
```

**Tech stack:** React (Vite) · FastAPI (Python) · PostgreSQL · Redis · Docker · Kubernetes + Helm ·
Terraform · GitHub Actions · Prometheus · Grafana · k6 · AWS (EKS/VPC/RDS/ECR).

---

## Autoscaling in action

Load generated in-cluster drove backend CPU to **168%**; the HPA scaled **2 → 4 → 6 → 8**
in ~3 minutes, held CPU near the 60% target, then scaled back down after the stabilization
window once load stopped.

![HPA autoscaling 2 to 8](docs/hpa-scaling.png)

- **Scale-up is fast, scale-down is deliberate** (300s stabilization) — by design, to avoid flapping.
- Full analysis, including an honest note on measurement limitations: [`loadtest/REPORT.md`](loadtest/REPORT.md)

---

## Deployed on real AWS (verified, then destroyed)

The **full stack** — network *and* a live Kubernetes deployment — was provisioned on AWS with
Terraform, the app was deployed to a **real EKS cluster pulling images from ECR**, verified
end-to-end, then **torn down the same session** to control cost.

![AWS VPC resource map](docs/aws-vpc.png)

| Component | Verified result |
|---|---|
| **VPC** | `10.0.0.0/16` — 4 subnets across 2 AZs (`ap-southeast-1a/1b`), single NAT |
| **EKS** | managed cluster + `t3.small` × 2 node group (Terraform module) |
| **ECR** | `shortlink-backend` / `shortlink-frontend` images (built `linux/amd64`) |
| **App** | deployed via Helm, images pulled from ECR onto EKS nodes |
| **State** | S3 (versioned, encrypted) + DynamoDB lock table |

**Real-world issues solved during the deploy** (things minikube never surfaces):
- **No dynamic storage on EKS** → installed the AWS **EBS CSI driver** + a default StorageClass
  so the Postgres PVC could bind.
- **Postgres wouldn't initialize on a fresh EBS volume** (`lost+found` in the mount point) →
  set `PGDATA` to a subdirectory.
- **Clean teardown** → detached an out-of-band IAM policy and cleared leftover ENIs so
  `terraform destroy` finished with zero orphaned resources.

> Cost discipline: EKS is billed hourly, so the environment was provisioned, verified, and
> destroyed in a single session. Details: [docs/eks-lessons-learned.md](docs/eks-lessons-learned.md).

---

## Repository structure

```
.
├── apps/
│   ├── backend/         # FastAPI service (exposes /metrics for Prometheus)
│   └── frontend/        # React + Vite, served by Nginx
├── k8s/helm/            # Helm chart: Deployments, Services, HPA, Ingress
├── infra/terraform/     # IaC: modules/vpc + environments/dev (production layout)
├── monitoring/          # kube-prometheus-stack values, ServiceMonitor, dashboard, alerts
├── loadtest/            # k6 script + results + REPORT.md
├── .github/workflows/   # ci.yml, release.yml, deploy-eks.yml
└── docker-compose.yml   # run the whole stack locally
```

---

## Quick start (local)

**Run the full stack with Docker Compose:**
```bash
docker compose up --build
# frontend  → http://localhost:3000
# backend   → http://localhost:8000/docs
```

**Deploy to a local Kubernetes cluster (minikube) with autoscaling:**
```bash
minikube start && minikube addons enable metrics-server
minikube image load url-shortener-devops-backend:latest
minikube image load url-shortener-devops-frontend:latest
helm upgrade --install shortlink ./k8s/helm
kubectl get pods,svc,hpa
```

Container images are published to GHCR on every merge to `main`:
```
ghcr.io/lvtchuai/shortlink-backend:latest
ghcr.io/lvtchuai/shortlink-frontend:latest
```

---

## Phase-by-phase (with detailed engineering notes)

Each phase was delivered via its own pull request (branch → CI → review → merge).
Step-by-step setup guides per phase live in [`docs/`](docs/README.md); detailed write-ups
(in Vietnamese) explain the *why* behind each decision:

| Phase | Scope | Notes |
|---|---|---|
| 1 | Dockerize (multi-stage, compose) | — |
| 3 | Kubernetes + Helm + HPA | [`k8s/README.md`](k8s/README.md) · [cheat-sheet](k8s/PHASE3-CHEATSHEET.md) |
| 2 | Terraform VPC (production layout) | [`infra/terraform/TERRAFORM-GIAI-THICH.md`](infra/terraform/TERRAFORM-GIAI-THICH.md) |
| 4 | CI/CD (Actions, GHCR, OIDC) | [`.github/README.md`](.github/README.md) |
| 5 | Monitoring (Prometheus/Grafana) | [`monitoring/README.md`](monitoring/README.md) · [YAML explained](monitoring/YAML-GIAI-THICH.md) |
| 6 | Load test (k6) | [`loadtest/REPORT.md`](loadtest/REPORT.md) |

---

## Engineering practices applied

- **Git flow:** every change via a feature branch → PR → CI → squash-merge; `main` protected by required status checks.
- **Security-minded:** non-root containers, secrets via Kubernetes `Secret` (not hardcoded), keyless CI→AWS via OIDC (no long-lived access keys), Terraform state kept out of Git.
- **Cost-aware:** developed on free local clusters (minikube); AWS resources are Terraform-managed and destroyable; single-NAT toggle for dev vs prod.
- **Honest reporting:** load-test report documents what met targets *and* what didn't, plus the measurement caveats.

---

## Status

| ✅ Done | 🔶 Optional / next |
|---|---|
| App · Docker · Kubernetes+HPA · CI/CD · Monitoring · Load test · **Terraform VPC applied to AWS** | Provision EKS/RDS on AWS · activate the OIDC deploy pipeline end-to-end |

> The AWS VPC was provisioned and verified with Terraform, then destroyed to control cost.
> The deploy-to-EKS workflow (`.github/workflows/deploy-eks.yml`) is ready and activates once
> a persistent EKS cluster is provisioned.
