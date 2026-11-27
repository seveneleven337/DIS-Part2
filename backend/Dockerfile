FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app:/app/backend/shared

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt

RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend/shared /app/backend/shared
COPY backend/users /app/backend/users
COPY backend/catalogue /app/backend/catalogue
COPY backend/campus /app/backend/campus


FROM base AS test

COPY backend/requirements-dev.txt /app/backend/requirements-dev.txt

RUN pip install --no-cache-dir -r /app/backend/requirements-dev.txt

COPY backend/pyproject.toml /app/backend/pyproject.toml
COPY tests/backend /app/tests/backend

CMD ["python", "-m", "pytest", "-c", "/app/backend/pyproject.toml", "/app/tests/backend", "-v"]


FROM base AS runtime

EXPOSE 8000

CMD ["uvicorn", "backend.users.main:app", "--host", "0.0.0.0", "--port", "8000"]
