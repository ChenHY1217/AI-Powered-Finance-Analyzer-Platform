#!/usr/bin/env bash

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$PROJECT_ROOT"

BASE_URL="${BASE_URL:-http://localhost}"

if [[ ! -f .env ]]; then
    echo "Error: .env file does not exist."
    echo "Copy .env.example to .env and configure credentials."
    exit 1
fi

command -v docker >/dev/null 2>&1 || {
    echo "Error: Docker is not installed."
    exit 1
}

command -v curl >/dev/null 2>&1 || {
    echo "Error: curl is not installed."
    exit 1
}

docker compose version >/dev/null

echo "Validating Docker Compose configuration..."
docker compose config --quiet

echo "Building application images..."
docker compose build backend frontend

echo "Starting application..."
docker compose up -d

echo "Waiting for application readiness..."

MAX_ATTEMPTS=60

for ((attempt=1; attempt<=MAX_ATTEMPTS; attempt++)); do
    if curl --silent --fail \
        --max-time 5 \
        "$BASE_URL/api/health" >/dev/null \
        && curl --silent --fail \
        --max-time 5 \
        "$BASE_URL/" >/dev/null; then

        echo "Application is ready."
        docker compose ps -a

        echo "Application URL: $BASE_URL"
        exit 0
    fi

    echo "Readiness attempt $attempt/$MAX_ATTEMPTS"
    sleep 2
done

echo "Error: Application did not become ready."

docker compose ps -a
docker compose logs --tail=50

exit 1
