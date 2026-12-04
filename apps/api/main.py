import asyncio
import json
import logging
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from argon2.exceptions import VerificationError
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text

from apps.api.agents import run_investigation
from apps.api.config import settings
from apps.api.metrics import METRICS
from apps.api.models import Audit, Investigation, PipelineRun, Sale, Session, User
from apps.api.retrieval import allowed_documents, index_document, parse_document, search
from apps.api.security import Principal, administrator, current_user, issue_token, passwords
from apps.api.sql import TABLES, execute_sql, table_access
from pipelines.ingest import ingest

log = logging.getLogger("meridian")
logging.basicConfig(level=logging.INFO, format="%(message)s")
tasks: dict[str, asyncio.Task] = {}
limits: dict[str, deque] = defaultdict(deque)


@asynccontextmanager
async def lifespan(app):
    if len(settings().jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET must contain at least 32 characters")
    # Migrations are performed explicitly. Startup marks interrupted local jobs honestly.
    with Session() as session:
        for job in session.scalars(select(Investigation).where(Investigation.status == "running")):
            job.status = "interrupted"
        session.commit()
    yield
    for task in list(tasks.values()):
        task.cancel()
    if tasks:
        await asyncio.gather(*tasks.values(), return_exceptions=True)


app = FastAPI(
    title="Meridian",
    version="0.1.0",
    lifespan=lifespan,
    telemetry={"tracing": False, "logs": False, "metrics": False},
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings().cors_origin],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def request_logging(request: Request, call_next):
    started = time.perf_counter()
    key = request.client.host if request.client else "unknown"
    queue = limits[key]
    now = time.monotonic()
    while queue and queue[0] < now - 60:
        queue.popleft()
    if len(queue) >= 120:
        from fastapi.responses import JSONResponse

        return JSONResponse({"detail": "Rate limit exceeded"}, status_code=429)
    queue.append(now)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    log.info(
        json.dumps(
            {
                "event": "request",
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
            }
        )
    )
    return response


def audit(user, action, resource):
    with Session() as session:
        session.add(Audit(user_id=user.id, action=action, resource=resource))
        session.commit()


@app.get("/health")
def health():
    return {"status": "ok", "synthetic": True}


@app.get("/ready")
def ready():
    try:
        with Session() as session:
            session.execute(text("SELECT 1"))
            count = session.scalar(select(func.count()).select_from(Sale))
        return {"status": "ready", "sales_records": count}
    except Exception:
        raise HTTPException(503, "Warehouse unavailable") from None


class Login(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=500)


@app.post("/auth/login")
def login(body: Login):
    with Session() as session:
        user = session.get(User, body.username)
        try:
            if not user or not passwords.verify(user.password_hash, body.password):
                raise ValueError()
        except (VerificationError, ValueError):
            raise HTTPException(401, "Invalid credentials") from None
        token = issue_token(user)
        session.add(Audit(user_id=user.id, action="login", resource="session"))
        session.commit()
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {"id": user.id, "role": user.role, "region": user.region},
        }


@app.get("/me")
def me(user: Principal = Depends(current_user)):
    return user.__dict__


@app.get("/metrics")
def metrics(user: Principal = Depends(current_user)):
    return METRICS


@app.get("/overview")
def overview(user: Principal = Depends(current_user)):
    if user.role == "operations":
        query = "SELECT SUBSTR(date,1,7) AS period, AVG(CASE WHEN on_hand=0 THEN 1.0 ELSE 0.0 END) AS stockout_rate FROM fact_inventory GROUP BY SUBSTR(date,1,7) ORDER BY period"
    else:
        query = "SELECT SUBSTR(date,1,7) AS period, SUM(revenue) AS revenue, SUM(revenue)-SUM(cost) AS gross_profit FROM fact_sales GROUP BY SUBSTR(date,1,7) ORDER BY period"
    with Session() as session:
        result = execute_sql(session, user, query)
    return {**result, "synthetic": True}


class Query(BaseModel):
    sql: str = Field(min_length=1, max_length=12000)


@app.post("/query")
def query(body: Query, user: Principal = Depends(current_user)):
    try:
        with Session() as session:
            result = execute_sql(session, user, body.sql)
        audit(user, "query", body.sql)
        return result
    except Exception:
        audit(user, "query_rejected", "warehouse")
        raise HTTPException(400, "Query rejected or could not be executed") from None


@app.get("/schema")
def schema(user: Principal = Depends(current_user)):
    return {
        name: [{"name": c.name, "type": str(c.type)} for c in TABLES[name].__table__.columns]
        for name in sorted(table_access(user))
    }


@app.get("/documents")
def documents(user: Principal = Depends(current_user)):
    with Session() as session:
        return [
            {
                "id": d.id,
                "title": d.title,
                "version": d.version,
                "department": d.department,
                "region": d.region,
                "created_at": d.created_at,
            }
            for d in allowed_documents(session, user)
        ]


@app.get("/documents/search")
def document_search(q: str, user: Principal = Depends(current_user)):
    if not 1 <= len(q) <= 2000:
        raise HTTPException(400, "Invalid query length")
    with Session() as session:
        return search(session, user, q)


@app.get("/documents/{document_id}")
def document(document_id: str, user: Principal = Depends(current_user)):
    with Session() as session:
        item = next((d for d in allowed_documents(session, user) if d.id == document_id), None)
        if not item:
            raise HTTPException(404, "Document not found")
        return {"id": item.id, "title": item.title, "body": item.body, "version": item.version}


@app.post("/documents")
async def upload_document(
    file: UploadFile = File(),
    department: str = Form("public"),
    region: str = Form(""),
    user: Principal = Depends(administrator),
):
    if department not in {"public", "operations", "finance"} or region not in {
        "",
        "South India",
        "North India",
        "Europe",
        "North America",
    }:
        raise HTTPException(400, "Invalid document permissions")
    content = await file.read(5_000_001)
    try:
        body = parse_document(file.filename or "", content)
        with Session() as session:
            doc = index_document(
                session, (file.filename or "document")[:200], body, department, region or None
            )
            result = {"id": doc.id, "version": doc.version}
        audit(user, "document_indexed", result["id"])
        return result
    except Exception:
        raise HTTPException(400, "Document could not be parsed or indexed") from None


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    parent_id: str | None = None


def owned(session, identifier, user):
    job = session.get(Investigation, identifier)
    if not job or job.user_id != user.id:
        raise HTTPException(404, "Investigation not found")
    return job


async def execute_job(identifier, question, user):
    async def emit(event, state):
        with Session() as session:
            job = session.get(Investigation, identifier)
            if job.status == "cancelled":
                raise asyncio.CancelledError()
            job.events = [*job.events, event]
            job.state = {k: v for k, v in state.items() if k != "user"}
            session.commit()
        await asyncio.sleep(0)

    try:
        state = await run_investigation(question, user, emit=emit)
        with Session() as session:
            job = session.get(Investigation, identifier)
            if job.status != "cancelled":
                job.status = "completed"
                job.state = {k: v for k, v in state.items() if k != "user"}
                session.commit()
    except asyncio.CancelledError:
        with Session() as session:
            job = session.get(Investigation, identifier)
            job.status = "cancelled"
            session.commit()
    except Exception as exc:
        log.error(
            json.dumps({"event": "investigation_failed", "id": identifier, "error_class": type(exc).__name__})
        )
        with Session() as session:
            job = session.get(Investigation, identifier)
            job.status = "failed"
            job.events = [
                *job.events,
                {
                    "node": "error",
                    "summary": "Investigation could not complete. Retry or contact an administrator.",
                },
            ]
            session.commit()
    finally:
        tasks.pop(identifier, None)


@app.post("/investigations", status_code=202)
async def investigate(body: Question, user: Principal = Depends(current_user)):
    with Session() as session:
        running = session.scalar(
            select(func.count())
            .select_from(Investigation)
            .where(Investigation.user_id == user.id, Investigation.status == "running")
        )
        if running >= 2:
            raise HTTPException(429, "At most two investigations may run per user")
        question = body.question
        if body.parent_id:
            parent = owned(session, body.parent_id, user)
            question = f"Previous question: {parent.question[:1500]}\nFollow-up: {question}"
        identifier = str(uuid.uuid4())
        session.add(
            Investigation(
                id=identifier,
                user_id=user.id,
                question=body.question,
                parent_id=body.parent_id,
                status="running",
                state={},
                events=[],
            )
        )
        session.commit()
    audit(user, "investigation_created", identifier)
    tasks[identifier] = asyncio.create_task(execute_job(identifier, question, user))
    return {"id": identifier}


@app.get("/investigations")
def history(user: Principal = Depends(current_user)):
    with Session() as session:
        return [
            {"id": j.id, "question": j.question, "status": j.status, "created_at": j.created_at}
            for j in session.scalars(
                select(Investigation)
                .where(Investigation.user_id == user.id)
                .order_by(Investigation.created_at.desc())
                .limit(50)
            )
        ]


@app.get("/investigations/{identifier}")
def get_investigation(identifier: str, user: Principal = Depends(current_user)):
    with Session() as session:
        job = owned(session, identifier, user)
        return {
            "id": job.id,
            "question": job.question,
            "status": job.status,
            "state": job.state,
            "events": job.events,
        }


@app.get("/investigations/{identifier}/events")
async def events(identifier: str, request: Request, user: Principal = Depends(current_user)):
    with Session() as session:
        owned(session, identifier, user)

    async def stream():
        sent = 0
        while not await request.is_disconnected():
            with Session() as session:
                job = owned(session, identifier, user)
                for event in job.events[sent:]:
                    yield f"data: {json.dumps(event)}\n\n"
                sent = len(job.events)
                if job.status != "running":
                    yield f"event: done\ndata: {json.dumps({'status': job.status})}\n\n"
                    break
            yield ": heartbeat\n\n"
            await asyncio.sleep(0.2)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})


@app.post("/investigations/{identifier}/cancel")
async def cancel(identifier: str, user: Principal = Depends(current_user)):
    with Session() as session:
        job = owned(session, identifier, user)
        if job.status == "running":
            job.status = "cancelled"
            session.commit()
            if identifier in tasks:
                tasks[identifier].cancel()
    return {"status": job.status}


@app.get("/pipelines")
def pipelines(user: Principal = Depends(administrator)):
    with Session() as session:
        return [
            {c.name: getattr(run, c.name) for c in PipelineRun.__table__.columns}
            for run in session.scalars(select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(50))
        ]


class Batch(BaseModel):
    events: list[dict] = Field(min_length=1, max_length=5000)


@app.post("/pipelines/ingest")
def ingest_events(body: Batch, user: Principal = Depends(administrator)):
    with Session() as session:
        result = ingest(session, body.events)
    audit(user, "ingestion", result["id"])
    return result


@app.get("/observability")
def observability(user: Principal = Depends(current_user)):
    with Session() as session:
        jobs = session.scalars(select(Investigation).where(Investigation.user_id == user.id)).all()
    latencies = sorted(
        j.events[-1]["elapsed_ms"]
        for j in jobs
        if j.status == "completed" and j.events and "elapsed_ms" in j.events[-1]
    )
    return {
        "investigations": len(jobs),
        "completed": sum(j.status == "completed" for j in jobs),
        "failed": sum(j.status == "failed" for j in jobs),
        "median_latency_ms": latencies[len(latencies) // 2] if latencies else None,
        "p95_latency_ms": latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))]
        if latencies
        else None,
        "tokens": sum((j.state.get("usage", {}).get("tokens") or 0) for j in jobs),
        "retrieval_quality": None,
        "grounded_answer_accuracy": None,
        "provider": settings().llm_provider,
        "embedding_provider": settings().embedding_provider,
    }
