# syntax=docker/dockerfile:1

# ---------- Stage 1: build the virtualenv ----------
FROM python:3.12-slim-bookworm AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /build
# copy only requirements first -> this layer is cached until requirements change
COPY requirements.txt .
RUN pip install -r requirements.txt


# ---------- Stage 2: small runtime image ----------
FROM python:3.12-slim-bookworm AS runtime

LABEL org.opencontainers.image.title="campus-route" \
      org.opencontainers.image.description="Routes student messages to the right university department"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    MODEL_PATH=/app/models/model.joblib

# non-root user with a fixed UID (Kubernetes runAsNonRoot can check it)
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

WORKDIR /app

# only what the service needs at runtime (no tests, no training code, no data)
COPY --from=builder /opt/venv /opt/venv
COPY app/ ./app/
# the model is produced by `make train` (or the CI promotion gate) before docker build
COPY models/model.joblib ./models/model.joblib

USER 10001

EXPOSE 8000

# slim image has no curl, so we use python for the healthcheck
HEALTHCHECK --interval=30s --timeout=3s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1

# exec form -> uvicorn is PID 1 and receives SIGTERM for a clean shutdown
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
