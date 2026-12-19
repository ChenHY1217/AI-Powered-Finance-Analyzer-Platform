#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT"

ENVIRONMENT="${1:-}"
PYTHON="${PYTHON:-python3}"
TRIALS=3

# Prevent Git Bash from converting Linux container paths
# into Windows filesystem paths.
case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*)
        export MSYS_NO_PATHCONV=1
        export MSYS2_ARG_CONV_EXCL="*"
        HOST_ROOT="$(cygpath -m "$ROOT")"
        ;;
    *)
        HOST_ROOT="$ROOT"
        ;;
esac

case "$ENVIRONMENT" in
    local|vmware|aws)
        ;;
    *)
        echo "Usage: bash benchmarks/run_all.sh local|vmware|aws"
        exit 1
        ;;
esac

RESULTS="$ROOT/benchmarks/results/$ENVIRONMENT"

mkdir -p "$RESULTS"

echo "Generating benchmark datasets..."

"$PYTHON" benchmarks/generate_datasets.py

echo "Recording environment information..."

{
    echo "=== Timestamp ==="
    date -Iseconds

    echo "=== Git revision ==="
    git rev-parse HEAD

    echo "=== Git status ==="
    git status --short

    echo "=== Host kernel ==="
    uname -a

    echo "=== Docker ==="
    docker --version
    docker compose version

    docker info --format \
        'OS={{.OperatingSystem}} Arch={{.Architecture}} CPUs={{.NCPU}} Memory={{.MemTotal}} Cgroups={{.CgroupVersion}}'

    echo "=== Container images ==="
    docker compose images

    if command -v lscpu >/dev/null; then
        echo "=== CPU ==="
        lscpu
    fi

    if command -v free >/dev/null; then
        echo "=== Memory ==="
        free -h
    fi

    if command -v swapon >/dev/null; then
        echo "=== Swap ==="
        swapon --show
    fi

    echo "=== Filesystem ==="
    df -h .

} > "$RESULTS/environment.txt"

restore_application() {
    docker compose up -d || true
}

trap restore_application EXIT

for ((trial=1; trial<=TRIALS; trial++)); do

    TRIAL_DIR="$RESULTS/trial_$trial"

    mkdir -p "$TRIAL_DIR"

    echo ""
    echo "======================================"
    echo "$ENVIRONMENT: Trial $trial / $TRIALS"
    echo "======================================"

    "$PYTHON" benchmarks/run_benchmarks.py \
        --environment "$ENVIRONMENT" \
        --trial "$trial"

    echo "Running ML inference benchmark..."

    docker compose exec -T backend \
        python -m scripts.benchmark_inference \
        > "$TRIAL_DIR/inference.json"

    echo "Stopping application for isolated training..."

    docker compose stop

    echo "Running ML training benchmark..."

    start_time="$("$PYTHON" -c 'import time; print(time.time())')"

    docker compose --profile training run --rm \
        --no-deps \
        -v "$HOST_ROOT/benchmarks/data/training_10000.csv:/tmp/training.csv:ro" \
        trainer \
        python -m scripts.train_classifier \
        --dataset /tmp/training.csv \
        --output /tmp/benchmark-model.pkl \
        2>&1 | tee "$TRIAL_DIR/training.log"

    end_time="$("$PYTHON" -c 'import time; print(time.time())')"

    "$PYTHON" -c "
import json
print(json.dumps({
    'wall_seconds': float('$end_time') - float('$start_time')
}, indent=2))
" > "$TRIAL_DIR/training_wall_time.json"

    echo "Restoring application..."

    docker compose up -d

    echo "Recording container state..."

    docker compose ps -a \
        > "$TRIAL_DIR/container_status.txt"

    docker inspect \
        finance_backend \
        finance_frontend \
        finance_postgres \
        finance_redis \
        finance_nginx \
        --format '{{.Name}} OOMKilled={{.State.OOMKilled}} RestartCount={{.RestartCount}}' \
        > "$TRIAL_DIR/container_restarts.txt"

    echo "Trial $trial completed."

    sleep 15

done

echo ""
echo "All experiments completed."
echo "Results directory: $RESULTS"
