FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/home/hireflow/.cache/huggingface

RUN addgroup --system hireflow && adduser --system --ingroup hireflow hireflow
WORKDIR /app
COPY pyproject.toml README.md alembic.ini ./
COPY backend ./backend
RUN pip install --no-cache-dir .
RUN mkdir -p "$HF_HOME" && chown -R hireflow:hireflow /home/hireflow

FROM base AS migration
USER hireflow

FROM base AS runtime
RUN pip install --no-cache-dir ".[semantic]"
USER hireflow
EXPOSE 8000
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]

