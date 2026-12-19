# --- Build Stage ---
FROM python:3.11-slim AS builder

WORKDIR /code

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        gcc \
        build-essential \
        libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Create an isolated Python environment
RUN python -m venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# --- Runtime Stage ---
FROM python:3.11-slim AS runner

WORKDIR /code

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Create an unprivileged application user
RUN groupadd --gid 10001 appgroup \
    && useradd --uid 10001 \
        --gid appgroup \
        --create-home appuser

# Copy the Python runtime dependencies
COPY --from=builder /opt/venv /opt/venv

# Application source remains owned by root
COPY . .

ENV PATH="/opt/venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Limit numerical library thread usage
ENV OMP_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1
ENV MKL_NUM_THREADS=1

# Generate the default classifier
RUN python -m scripts.train_classifier

# Prepare the persistent custom model volume directory.
# The marker ensures Docker can populate a fresh volume
# with the directory's initial contents and ownership.
RUN mkdir -p /opt/model-artifacts \
    && touch /opt/model-artifacts/.keep \
    && chown -R appuser:appgroup /opt/model-artifacts

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
