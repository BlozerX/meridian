FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY apps/api apps/api
COPY apps/__init__.py apps/__init__.py
COPY pipelines pipelines
COPY migrations migrations
COPY alembic.ini pyproject.toml ./
COPY scripts scripts
RUN useradd --create-home meridian && mkdir -p data/generated && chown -R meridian:meridian /app
USER meridian
EXPOSE 8000
CMD ["uvicorn", "apps.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
