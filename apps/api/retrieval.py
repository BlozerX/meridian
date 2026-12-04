"""Permission-first hybrid retrieval. Hash vectors are an offline test baseline."""

import hashlib
import io
import re
from functools import lru_cache

import numpy as np
from pypdf import PdfReader
from sklearn.feature_extraction.text import HashingVectorizer, TfidfVectorizer
from sqlalchemy import bindparam, select, text

from apps.api.config import settings
from apps.api.models import Chunk, Document
from apps.api.security import Principal


@lru_cache
def encoder():
    if settings().embedding_provider == "sentence-transformers":
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(settings().embedding_model)
    return HashingVectorizer(n_features=384, alternate_sign=False, norm="l2")


def embed(texts: list[str]) -> np.ndarray:
    model = encoder()
    if settings().embedding_provider == "sentence-transformers":
        return model.encode(texts, normalize_embeddings=True)
    return model.transform(texts).toarray()


def allowed_documents(session, user: Principal) -> list[Document]:
    query = select(Document)
    if user.region:
        query = query.where((Document.region == user.region) | Document.region.is_(None))
    if user.role not in {"executive", "admin"}:
        query = query.where(Document.department.in_(["public", user.department]))
    documents = session.scalars(query).all()
    latest = {}
    for doc in documents:
        key = (doc.title, doc.department, doc.region)
        if key not in latest or doc.version > latest[key].version:
            latest[key] = doc
    return list(latest.values())


def parse_document(filename: str, content: bytes) -> str:
    if len(content) > 5_000_000:
        raise ValueError("Document exceeds 5 MB")
    if filename.lower().endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        if len(reader.pages) > 100:
            raise ValueError("PDF exceeds 100 pages")
        body = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif filename.lower().endswith((".md", ".txt")):
        body = content.decode("utf-8")
    else:
        raise ValueError("Only PDF, Markdown and plain text are supported")
    body = re.sub(r"[ \t]+", " ", body).strip()
    if not body or len(body) > 500_000:
        raise ValueError("Document must contain 1–500,000 text characters")
    return body


def index_document(session, title: str, body: str, department="public", region=None) -> Document:
    digest = hashlib.sha256(body.encode()).hexdigest()
    previous = session.scalars(
        select(Document)
        .where(Document.title == title, Document.department == department, Document.region == region)
        .order_by(Document.version.desc())
    ).first()
    if previous and previous.digest == digest:
        return previous
    version = previous.version + 1 if previous else 1
    doc_id = hashlib.sha256(f"{title}|{department}|{region}|{version}|{digest}".encode()).hexdigest()[:24]
    doc = Document(
        id=doc_id,
        title=title,
        version=version,
        digest=digest,
        department=department,
        region=region,
        body=body,
    )
    session.add(doc)
    session.flush()
    words = body.split()
    parts = [" ".join(words[i : i + 180]) for i in range(0, len(words), 140)]
    vectors = embed(parts)
    for i, (part, vector) in enumerate(zip(parts, vectors, strict=True)):
        chunk_id = f"{doc_id}:{i}"
        session.add(Chunk(id=chunk_id, document_id=doc_id, ordinal=i, text=part, embedding=vector.tolist()))
        session.flush()
        if session.bind.dialect.name == "postgresql":
            session.execute(
                text("UPDATE chunks SET vector_embedding = CAST(:vector AS vector) WHERE id = :id"),
                {"vector": str(vector.tolist()), "id": chunk_id},
            )
    session.commit()
    return doc


def search(session, user: Principal, query: str, k=5, mode="hybrid") -> list[dict]:
    docs = {d.id: d for d in allowed_documents(session, user)}
    if not docs:
        return []
    chunks = session.scalars(select(Chunk).where(Chunk.document_id.in_(docs))).all()
    if not chunks:
        return []
    q_vector = embed([query])[0]
    if session.bind.dialect.name == "postgresql":
        statement = text(
            "SELECT id, 1 - (vector_embedding <=> CAST(:vector AS vector)) AS similarity FROM chunks WHERE document_id IN :ids ORDER BY vector_embedding <=> CAST(:vector AS vector)"
        ).bindparams(bindparam("ids", expanding=True))
        scores = dict(session.execute(statement, {"vector": str(q_vector.tolist()), "ids": list(docs)}).all())
        dense = np.array([scores.get(c.id) or 0 for c in chunks])
    else:
        dense = np.array([np.dot(c.embedding, q_vector) for c in chunks])
    # Both candidate lists are built exclusively from authorized, current versions.
    tfidf = TfidfVectorizer(stop_words="english", sublinear_tf=True)
    matrix = tfidf.fit_transform([c.text for c in chunks] + [query])
    sparse = (matrix[:-1] @ matrix[-1].T).toarray().ravel()
    ranks = np.zeros(len(chunks))
    channels = [dense] if mode == "dense" else [dense, sparse]
    for scores in channels:
        for rank, index in enumerate(np.argsort(-scores)):
            if scores[index] > 0:
                ranks[index] += 1 / (60 + rank + 1)
    result = []
    for index in np.argsort(-ranks)[:k]:
        if ranks[index] <= 0:
            continue
        chunk, doc = chunks[index], docs[chunks[index].document_id]
        result.append(
            {
                "chunk_id": chunk.id,
                "document_id": doc.id,
                "title": doc.title,
                "version": doc.version,
                "text": chunk.text,
                "score": round(float(ranks[index]), 6),
                "source": f"/documents/{doc.id}",
                "untrusted": True,
            }
        )
    return result
