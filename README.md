# AI-Powered Finance Analyzer Platform

A full-stack personal finance platform for importing transactions, automatically categorizing merchants, visualizing spending, forecasting future expenditure, and interacting with an OpenAI-powered financial assistant.

## Features

- CSV transaction ingestion and user-scoped financial records
- JWT authentication and automatic merchant classification (TF-IDF + logistic regression)
- Spending dashboard, category summaries, charts, and predictive analytics
- OpenAI-backed conversational financial assistant (requires a valid API key)
- PostgreSQL persistence, Redis support, automated Alembic migrations
- Multi-stage container builds, isolated networks, health checks, resource limits, and standalone ML training
- Automated integration tests and cross-environment benchmarks

## Screenshots

### Transaction upload

![Transaction upload screen](images/upload.png)

### Financial dashboard

![Financial analytics dashboard](images/dashboard.png)

## Architecture

```mermaid
flowchart LR
    U[Browser] -->|HTTP :80| N
    subgraph A[app_network]
        N[Nginx] -->|/ :3000| F[Next.js]
        N -->|/api/ :8000| B[FastAPI]
    end
    subgraph D[data_network - internal]
        P[(PostgreSQL)]
        R[(Redis)]
        M[Migration job]
        M --> P
    end
    B --> P
    B --> R
    B --> O[OpenAI API]
    P --- PV[(postgres_data)]
    R --- RV[(redis_data)]
    T[Offline trainer] -->|write| V[(model_data)]
    V -->|read-only| B
```

Nginx is the only service publishing a host port. Browser requests use the same origin; `/api/` is forwarded to FastAPI without stripping the prefix. The backend joins both networks; PostgreSQL and Redis are reachable only on the internal data network. A one-shot migration container applies the schema before backend startup. An optional trainer reuses the backend image, runs without networking or application secrets, and writes model artifacts to a named volume. The backend mounts that volume read-only and falls back to the bundled model when no custom model exists.

| Service | Purpose | CPU quota | Memory limit | PID limit |
|---|---|---:|---:|---:|
| nginx | Reverse proxy | 0.25 | 48 MiB | 64 |
| frontend | Next.js / Node 20 | 0.5 | 128 MiB | 128 |
| backend | FastAPI / Python 3.11 | 1.0 | 384 MiB | 128 |
| postgres | PostgreSQL 16 | 0.5 | 128 MiB | 100 |
| redis | Redis 7 | 0.25 | 48 MiB | 32 |
| migration | Alembic (one-shot) | 1.0 | 256 MiB | 64 |
| trainer | Optional offline ML job | 1.0 | 384 MiB | 128 |

The five steady-state services have a combined memory ceiling of 736 MiB. This is not a host memory estimate. Container swap limits equal memory limits; the frontend, backend, migration and trainer drop capabilities and disallow new privileges. Application images run as non-root users. Logs rotate at 10 MB with up to three files per container. PostgreSQL and Redis memory settings are tuned for small VMs.

## Repository layout

```text
backend/                  FastAPI, Alembic, model pipeline, Dockerfile
  data/training_dataset.csv
  scripts/train_classifier.py
  scripts/benchmark_inference.py
frontend/                 Next.js UI and Dockerfile
nginx/nginx.conf           Reverse proxy configuration
scripts/deploy.sh          Build, migrate, start and verify readiness
scripts/setup-ubuntu.sh    Ubuntu Docker provisioning
tests/smoke_test.py       Integration tests
benchmarks/               Dataset generator, runner and analysis
images/                   Application screenshots
.env.example              Configuration template
docker-compose.yml        Services, networks, volumes and resource limits
```

## Quick start

### Prerequisites

Git, Docker Desktop (Linux containers) or Docker Engine with Compose, Bash, curl, and Python 3 for tests and benchmarks. Node.js and Python application dependencies are installed inside the images; no native installation is required. Use Git Bash on Windows. Allow sufficient disk space and memory for builds; 1 GiB hosts may need swap or temporarily larger build resources.

```bash
git clone --branch cloud-ready https://github.com/ChenHY1217/AI-Powered-Finance-Analyzer-Platform.git
cd AI-Powered-Finance-Analyzer-Platform
cp .env.example .env
```

Generate two independent secrets (use `python` instead of `python3` on Windows if necessary):

```bash
python3 -c "import secrets; print(secrets.token_hex(24))"
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Edit the root `.env` file using these values:

```dotenv
POSTGRES_USER=finance_admin
POSTGRES_PASSWORD=YOUR_GENERATED_PASSWORD
POSTGRES_DB=finance_dev_db
JWT_SECRET_KEY=YOUR_GENERATED_SECRET
OPENAI_API_KEY=sk-test-placeholder
CORS_ORIGINS=http://localhost:3000
ENABLE_API_DOCS=false
```

Use a real OpenAI key only for AI chat; the placeholder satisfies Compose configuration for other workflows. Use distinct credentials per deployment. Hex passwords avoid URL-encoding problems in the database connection string. On Linux, run `chmod 600 .env`. Never commit `.env` or private keys. Existing database volumes retain their original PostgreSQL credentials; changing `.env` alone does not rotate them.

```bash
bash scripts/deploy.sh
```

The script validates Compose, builds frontend and backend images, starts the services in dependency order, runs migrations and waits for readiness. Open **http://localhost** (port 80 must be available). Do not access internal ports directly.

For low-memory builds, use the following alternative, then check readiness:

```bash
docker compose build backend
docker compose build frontend
docker compose up -d
curl -f http://localhost/api/health
```

### Health and operations

```bash
docker compose ps -a
docker compose logs migration
curl -f http://localhost/api/health
curl -f http://localhost/api/health/live
docker stats --no-stream
docker compose logs --tail=100 backend
```

Readiness returns HTTP 200 with `status: healthy`, `database: connected`, and `redis: connected`; dependency failure returns 503. Liveness reports `status: alive`. Five services should become healthy; migration should exit with code 0. The trainer is inactive by default.

```bash
docker compose down
```

Named volumes survive container recreation. Do not use `down -v` unless intentionally deleting all project data. Fixed container names and port 80 prevent multiple copies on the same Docker host without configuration changes.

## VM and AWS deployment

### VMware

The tested VM uses Ubuntu Desktop 22.04.5 LTS, x86_64, 2 vCPUs, approximately 1 GiB RAM, and 2 GiB swap. Use NAT networking, sufficient virtual disk space, and install/enable SSH if remote access is needed:

```bash
sudo apt update
sudo apt install -y git openssh-server
sudo systemctl enable --now ssh
hostname -I
```

Clone `cloud-ready` inside the VM, then run `bash scripts/setup-ubuntu.sh` as a normal sudo-enabled user on a clean Ubuntu installation. If compatible Docker Engine and Compose are already installed, skip provisioning. Log out and reconnect to refresh Docker group membership (the group grants root-equivalent access). Follow the environment configuration and deployment steps above. From the physical host, access `http://VM_PRIVATE_IP` if VMware networking permits; alternatively use an SSH tunnel.

### AWS EC2

The tested cloud host uses Ubuntu Server 24.04.5 LTS (x86_64), 2 vCPUs, approximately 1 GiB RAM, and a 30 GiB root EBS disk. The following reproduces the project design in `us-east-1`:

| AWS component | Configuration |
|---|---|
| VPC | `finance-vpc`, `10.0.0.0/16` |
| Public subnet | `finance-public-subnet`, `10.0.1.0/24` |
| Internet gateway | `finance-igw`, attached to VPC |
| Route table | `finance-public-rt`, local route + `0.0.0.0/0` to gateway; associate subnet |
| Security group | `finance-app-sg`, inbound TCP 22 from your public IP only; outbound enabled |
| EC2 | Ubuntu Server 24.04 LTS, x86_64, t3.micro target (2 vCPU/1 GiB); larger build host if needed |
| Storage | 30 GiB gp3 EBS root, encryption enabled recommended |
| Access | SSH key pair, auto-assigned public IPv4, IMDSv2 required recommended |

Create these resources in the AWS console, launch the instance in the subnet, and download the private key outside the repository. Check your actual account credits and costs; compute, public IPv4 and EBS may be billed. Standard CPU credit mode avoids surplus credit charges but can throttle sustained workloads.

```bash
chmod 400 /path/to/finance-ec2-key.pem  # Linux/macOS; Windows: restrict key ACLs
ssh -i /path/to/finance-ec2-key.pem ubuntu@EC2_PUBLIC_IP
```

Inside EC2, install Git, clone the branch, provision Docker with `bash scripts/setup-ubuntu.sh`, reconnect, configure independent `.env` credentials and deploy as above. The provisioning script detects the Ubuntu codename automatically. Keep public HTTP and internal service ports blocked. For browser access, run this on your physical computer:

```bash
ssh -i /path/to/finance-ec2-key.pem -N -L 127.0.0.1:8080:127.0.0.1:80 ubuntu@EC2_PUBLIC_IP
```

Open **http://localhost:8080**. Keep the tunnel open. Run smoke tests and benchmarks inside the VM using `http://127.0.0.1`, not through the tunnel. Stop EC2 when unused; EBS remains billable and public IP may change on restart. Termination can delete the root volume. This is a single-instance demonstration, not a publicly hardened production service; public access requires TLS and additional hardening.

## Testing and demonstration

```bash
python3 tests/smoke_test.py --base-url http://localhost --output benchmarks/results/smoke-test.json
```

The 12 checks cover frontend access, readiness/liveness, registration/login, authentication enforcement, CSV ingestion, categorization, persistence, forecasting, user isolation and removed endpoints. Each run creates synthetic test accounts and records. The local pre-benchmark smoke test passed 12/12. For a manual demonstration, register, log in, upload a CSV, inspect the dashboard and forecast, and optionally test AI chat with a valid key.

Example CSV (`category` may be omitted to trigger inference):

```csv
date,merchant,amount
2026-09-01,Starbucks Coffee,5.75
2026-09-02,Uber Ride,18.50
```

Use the generated 90-day benchmark dataset for forecasting. To verify persistence, record database counts and model checksum, run `docker compose down` and `docker compose up -d`, and compare values after readiness. Never delete volumes during this test.

## API reference

| Method | Path | Authentication |
|---|---|---|
| GET | `/api/health/live` | No |
| GET | `/api/health` | No |
| POST | `/api/v1/auth/register` | No |
| POST | `/api/v1/auth/login` | No |
| POST | `/api/v1/transactions/upload` | Bearer JWT; multipart `file` |
| GET | `/api/v1/transactions/` | Bearer JWT |
| GET | `/api/v1/analytics/forecast` | Bearer JWT |
| POST | `/api/v1/chat/` | Bearer JWT; JSON `message` |

API docs are disabled by default. The current proxy forwards `/api/` only; enabling backend docs does not expose `/docs` through Nginx. There is no public training endpoint.

## Machine learning pipeline

The backend build trains a default TF-IDF (word unigrams/bigrams) and logistic regression classifier from `backend/data/training_dataset.csv`. Runtime inference is independent of training. To train a replacement model:

```bash
docker compose build backend
docker compose --profile training run --rm --no-deps trainer
docker compose restart backend
```

The trainer writes `/opt/model-artifacts/merchant_classifier.pkl` to `model_data`; the backend loads it at startup if present. Otherwise it loads the bundled model. On low-memory hosts, stop regular services before training and restore them with `docker compose up -d` afterward. Train only on trusted datasets and load only trusted serialized artifacts. Native training is also possible with backend dependencies installed: from `backend/`, run `python -m scripts.train_classifier`. Synthetic evaluation accuracy is not evidence of generalization to real bank transactions.

## Comparative benchmarks

The experiment compares complete deployment environments, not native vs. container execution or isolated hypervisor overhead. The measured revision was `e8ac1653cbeb2e86f290eb4cbe262eeb820fcce7`.

| Environment | Host/runtime | Available CPUs | RAM visible to Docker |
|---|---|---:|---:|
| Local | Windows / Docker Desktop | 8 | 7.607 GiB |
| VMware | Ubuntu Desktop 22.04.5 / VMware | 2 | 913 MiB |
| AWS | Ubuntu Server 24.04.5 / KVM | 2 | 909 MiB |

Run only on dedicated test deployments: the runner recreates containers, stops services for training, and creates synthetic records. Preserve existing results before rerunning; the same output paths are reused. Use the same Git revision, resource limits and generated datasets on each host. Avoid simultaneous local/VMware load; record CPU credits and host swap activity if available.

```bash
# Build and start first (inference script is part of backend image).
bash scripts/deploy.sh

# Windows Git Bash
PYTHON=python bash benchmarks/run_all.sh local

# On each respective Linux VM
bash benchmarks/run_all.sh vmware
bash benchmarks/run_all.sh aws
```

The runner generates deterministic datasets (seed 42), performs three trials with cached startup, 30-second idle sampling, 1,000-row ingestion, 100 sequential and 100 concurrent GET requests (concurrency five), 30 forecast requests, 1,000 in-process predictions and isolated training on 10,000 examples. Training output is temporary and does not replace the served model. External OpenAI calls are excluded.

Copy `benchmarks/results/vmware/` and `benchmarks/results/aws/` back to the local repository using `scp -r` (with the EC2 key for AWS). Keep all three environment directories under `benchmarks/results/`. Generate the analysis:

```bash
python -m pip install matplotlib
python benchmarks/analyze_results.py --results benchmarks/results --output benchmarks/results/comparison
```

### Measured results

Mean ± sample standard deviation across three trials per environment (December 14, 2026):

| Metric | Local | VMware | AWS |
|---|---:|---:|---:|
| Startup (s) | 25.99 ± 5.05 | 22.29 ± 0.64 | 22.66 ± 0.46 |
| Sequential median (ms) | 34.34 ± 3.60 | 21.82 ± 3.77 | 22.10 ± 0.14 |
| Concurrent throughput (req/s) | 22.07 ± 3.88 | 30.08 ± 2.60 | 27.05 ± 1.68 |
| Ingestion (rows/s) | 411.68 ± 34.72 | 618.32 ± 115.43 | 584.23 ± 24.25 |
| Forecast median (ms) | 20.22 ± 1.56 | 11.72 ± 1.74 | 11.25 ± 0.09 |
| Inference (predictions/s) | 981.79 ± 63.02 | 1253.03 ± 147.38 | 1167.59 ± 30.32 |
| Internal training (s) | 1.76 ± 0.55 | 0.96 ± 0.06 | 1.25 ± 0.31 |
| Idle container memory (MiB) | 237.83 ± 30.17 | 250.07 ± 1.20 | 238.34 ± 4.10 |

All nine trials completed; all 2,070 measured GET requests succeeded and 9,000 transactions were ingested. VMware led most mean performance metrics, while AWS had the lowest forecast median and concurrent p95 latency. Idle container memory was similar across hosts. No post-trial OOM flags or nonzero restart counts were recorded; those snapshots do not prove absence of transient failures.

### Limitations

Host CPU topology, memory allocation, OS/kernel, Docker versions, storage and image IDs differ. VMware had 2 GiB swap, AWS had none in recorded benchmark metadata. Local and VMware loaded the persistent classifier, whereas AWS loaded the bundled classifier; model equivalence was not verified by checksum. CPU credit data was unavailable, some resource workloads had only one sample, trials accumulated database records, and only three repetitions were performed. Results are descriptive and cannot isolate pure virtualization overhead or establish statistical significance. Synthetic training accuracy is not production accuracy. The system uses a single VM, has no high availability, and requires HTTPS for public use.

## License

[MIT](LICENSE).
