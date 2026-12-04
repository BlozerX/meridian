# Deployment

## Local deployment

Generate configuration with `python -m scripts.configure`, then run `docker compose up --build -d`. In the prepared Windows workspace use `.\.venv\Scripts\python.exe` instead of `python`.

Compose contains PostgreSQL with pgvector, an initialization job, FastAPI and a production-built Next.js server. Init runs Alembic, provisions a SELECT-only reader and RLS, seeds an empty warehouse, creates demonstration accounts and indexes documents. API waits for init and database readiness. Data persists in the `warehouse` named volume. No paid infrastructure is created.

```powershell
docker compose ps
docker compose logs --tail 50 api
docker compose exec api python -m scripts.smoke
docker compose exec api python -m pipelines.events --batch today-001 --count 100
docker compose down
```

Do not add `-v` to shutdown unless intentionally deleting the warehouse. Changing `POSTGRES_PASSWORD` in `.env` does not rotate an existing database password. Init rotates the reader password using `READONLY_PASSWORD`, but does not reset existing demo password hashes.

## Configuration

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | SQLAlchemy writer/application URL; SQLite by default |
| `READONLY_DATABASE_URL` | PostgreSQL snapshot reader; set by Compose |
| `READONLY_PASSWORD` | Reader provisioning secret |
| `JWT_SECRET` | At least 32 characters |
| `DEMO_PASSWORD` | Initial demo-account password |
| `POSTGRES_PASSWORD` | Compose database bootstrap secret |
| `CORS_ORIGIN` | Exact browser origin, default localhost:3000 |
| `LLM_PROVIDER` | deterministic, openai or ollama |
| `LLM_BASE_URL` | OpenAI-compatible URL including `/v1` |
| `LLM_API_KEY` | Provider credential |
| `LLM_MODEL` | Configured model name |
| `EMBEDDING_PROVIDER` | hash or sentence-transformers |
| `EMBEDDING_MODEL` | A 384-dimensional model; default MiniLM-L6-v2 |
| `NEXT_PUBLIC_API_URL` | Frontend build-time API URL |

Compose explicitly defaults to deterministic/hash mode. To use a live provider, pass its variables in the Compose API environment; host `.env` does not override values hardcoded in Compose. Host execution reads `.env` directly. Container-local `localhost` is not the host Ollama service; configure an approved reachable endpoint.

Install optional Sentence Transformers separately and rebuild document indexes after changing embedding model/provider. Existing vectors have no per-model compatibility metadata. Live providers and learned embeddings have not been benchmarked.

## Operations

Use one API process. The job registry is in memory; persisted snapshots are inspectable but not resumable. Startup marks running jobs interrupted. Move jobs to a durable queue before scaling replicas. Synchronous work may continue until its own bounds expire after cancellation.

Back up PostgreSQL before migrations. The initial migration creates application metadata rather than a frozen explicit schema: freeze it before later schema evolution. Seed refuses to overwrite a nonempty sales warehouse.

Production requires retention, encryption, restore drills, centralized logs, secret rotation, admission limits and rollback gates. Native FastAPI telemetry is disabled because the tested FastAPI/OpenTelemetry versions had an incompatible logger API; structured logs and persisted graph traces remain enabled.

## AWS proposal — not deployed

Use private ECS API/worker services, ALB TLS, RDS PostgreSQL/pgvector, encrypted S3 for immutable sources and reports, CloudWatch logs and narrowly scoped Secrets Manager access. Separate migration, ingestion, application and reader roles. Keep RDS private, restrict database security groups, test backup restoration, and introduce a queue before horizontal scaling.

No Terraform is included. A defensible production configuration requires an approved account, region, domain, certificate, network, identity provider, retention policy, recovery objectives and budget. A generic unreviewed stack would not establish deployment readiness. See [infrastructure/AWS.md](infrastructure/AWS.md).
