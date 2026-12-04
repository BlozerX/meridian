# AWS architecture proposal

No resources have been provisioned.

| Local component | AWS counterpart | Required work |
|---|---|---|
| Next.js container | ECS + ALB/CloudFront | TLS, CSP, API-origin configuration |
| FastAPI | Private ECS service | OIDC, role mapping, distributed limits |
| In-process jobs | ECS workers + SQS | Leases, retries, cancellation, poison-message handling |
| PostgreSQL/pgvector | Private RDS PostgreSQL | Extension validation, backups, restore/failover tests |
| Document text | Encrypted S3 archive | Versioning, scoped prefixes, parser isolation, retention |
| `.env` | Secrets Manager | Rotation and task-scoped IAM |
| Logs | CloudWatch | Alerts, dashboards, retention, privacy filtering |
| Evaluation | CI evaluation jobs | Approved model endpoints and promotion criteria |

Before Terraform: approve data residency, VPC/subnets, domains/certificates, identity tenant, model providers, workload/SLOs, RPO/RTO and monthly budget. Infrastructure code should encode those decisions rather than invent them.
