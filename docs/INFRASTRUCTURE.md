# Nyra Infrastructure Overview

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                        Users                            │
└─────────────┬───────────────────────────┬───────────────┘
              │                           │
              ▼                           ▼
     ┌────────────────┐          ┌────────────────┐
     │   Cloudflare   │          │     Route53    │
     │      CDN       │          │      DNS       │
     └───────┬────────┘          └───────┬────────┘
             │                           │
             ▼                           ▼
     ┌─────────────────────────────────────────────┐
     │              AWS ALB / NLB                   │
     │         (TLS Termination, WAF)              │
     └───────────────────┬─────────────────────────┘
                         │
                         ▼
     ┌─────────────────────────────────────────────┐
     │              EKS Cluster                    │
     │  ┌───────────────────────────────────────┐  │
     │  │           Nyra Pods (3-20)            │  │
     │  │     ┌─────────────────────────────┐   │  │
     │  │     │  FastAPI + Uvicorn Workers  │   │  │
     │  │     │  Brain | Memory | Skills    │   │  │
     │  │     │  Agent | Learning | Auth    │   │  │
     │  │     └─────────────────────────────┘   │  │
     │  └───────────────────────────────────────┘  │
     └──────┬──────────────────┬───────────────────┘
            │                  │
            ▼                  ▼
     ┌─────────────┐   ┌─────────────┐
     │  PostgreSQL │   │    Redis    │
     │   (RDS)     │   │ (ElastiCache)│
     └─────────────┘   └─────────────┘
```

## Components

### Compute
| Component | Service | Purpose |
|---|---|---|
| EKS Cluster | AWS EKS | Kubernetes orchestration |
| Node Group | EC2 (t3.xlarge) | Worker nodes (3-20) |
| Nyra Pods | Docker (production) | Application runtime |

### Database
| Component | Service | Purpose |
|---|---|---|
| PostgreSQL | RDS Aurora | Primary data store |
| Redis | ElastiCache | Cache, sessions, rate limiting |

### Storage
| Component | Service | Purpose |
|---|---|---|
| S3 Bucket | AWS S3 | File uploads, backups |
| EBS Volumes | AWS EBS | Pod persistent storage |

### Networking
| Component | Service | Purpose |
|---|---|---|
| VPC | AWS VPC | Network isolation (10.0.0.0/16) |
| ALB | AWS ALB | Load balancing, TLS |
| Route53 | AWS Route53 | DNS management |
| CloudFront | AWS CloudFront | CDN, edge caching |

### Monitoring
| Component | Service | Purpose |
|---|---|---|
| Prometheus | Self-hosted | Metrics collection |
| Grafana | Self-hosted | Dashboards & visualization |
| Sentry | SaaS | Error tracking |
| OpenTelemetry | OTLP Exporter | Distributed tracing |

### CI/CD
| Component | Service | Purpose |
|---|---|---|
| GitHub Actions | GitHub | CI/CD pipelines |
| Container Registry | GHCR | Docker image storage |

---

## Infrastructure as Code

### Terraform Modules

```
terraform/
├── modules/nyra/
│   ├── main.tf          # VPC, EKS, RDS, Redis, S3
│   ├── variables.tf     # Input variables
│   └── outputs.tf       # Output values
└── environments/
    └── production/
        └── main.tf      # Production config
```

### Helm Chart

```
helm/nyra/
├── Chart.yaml
├── values.yaml
└── templates/
    ├── deployment.yaml
    ├── service.yaml
    ├── ingress.yaml
    ├── configmap.yaml
    ├── secret.yaml
    ├── hpa.yaml
    ├── pvc.yaml
    ├── serviceaccount.yaml
    └── servicemonitor.yaml
```

---

## Sizing Guide

### Staging

| Resource | Spec |
|---|---|
| EKS Nodes | 2x t3.large (2 vCPU, 8GB) |
| PostgreSQL | db.t3.medium (2 vCPU, 4GB) |
| Redis | cache.t3.medium (2 vCPU, 3GB) |
| Monthly Cost | ~$300-500 |

### Production

| Resource | Spec |
|---|---|
| EKS Nodes | 3-20x t3.xlarge (4 vCPU, 16GB) |
| PostgreSQL | db.r6g.large (2 vCPU, 16GB, Multi-AZ) |
| Redis | cache.r6g.large (2 vCPU, 13GB, Replication) |
| S3 | Standard + IA for backups |
| Monthly Cost | ~$1500-3000 |

---

## Security

### Network Security
- VPC with private subnets for all internal resources
- Security groups with least-privilege rules
- WAF on ALB for DDoS/SQL injection protection

### Data Security
- RDS encryption at rest (AES-256)
- S3 server-side encryption
- TLS 1.3 for all data in transit
- Secrets stored in Kubernetes Secrets + AWS Secrets Manager

### Application Security
- JWT authentication with short-lived tokens
- Rate limiting per IP and per user
- Input validation on all endpoints
- Non-root container execution

### Compliance
- Audit logging for all administrative actions
- Data retention policies configurable per environment
- PII encryption at field level
- Right to deletion support

---

## Disaster Recovery

| Metric | Target |
|---|---|
| RPO (Recovery Point) | 1 hour (automated backups) |
| RTO (Recovery Time) | 15 minutes |
| Backup Retention | 30 days |
| Multi-AZ | Yes (production) |
| Cross-Region | Optional (DR region) |

### Backup Schedule
- Database: Daily automated + on-demand before deployments
- Redis: Daily snapshots
- S3: Versioning enabled, cross-region replication optional
