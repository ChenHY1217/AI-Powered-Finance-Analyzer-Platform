import argparse
import csv
import json
import math
import secrets
import statistics
import subprocess
import threading
import time
import uuid

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "benchmarks" / "data"


def docker(*args):
    return subprocess.check_output(
        ["docker", *args],
        cwd=ROOT,
        text=True,
    ).strip()


def percentile(values, p):
    ordered = sorted(values)
    index = math.ceil(len(ordered) * p / 100) - 1
    return ordered[max(0, index)]


def summarize(values):
    return {
        "samples": len(values),
        "mean_ms": round(statistics.mean(values), 3),
        "median_ms": round(statistics.median(values), 3),
        "p95_ms": round(percentile(values, 95), 3),
        "min_ms": round(min(values), 3),
        "max_ms": round(max(values), 3),
        "stddev_ms": round(
            statistics.stdev(values)
            if len(values) > 1 else 0,
            3,
        ),
    }


def memory_to_mib(value):
    units = {
        "GiB": 1024,
        "MiB": 1,
        "KiB": 1 / 1024,
        "B": 1 / (1024 * 1024),
    }

    value = value.strip()

    for unit, multiplier in units.items():
        if value.endswith(unit):
            return float(value[:-len(unit)]) * multiplier

    raise ValueError(f"Unsupported memory unit: {value}")


class ResourceMonitor:
    def __init__(self, interval=2):
        self.interval = interval
        self.records = []
        self.errors = []
        self.stop_event = threading.Event()
        self.thread = None
        self.started_at = None

    def sample(self):
        output = docker(
            "stats",
            "--no-stream",
            "--format", "{{json .}}",
            "finance_backend",
            "finance_frontend",
            "finance_postgres",
            "finance_redis",
            "finance_nginx",
        )

        for line in output.splitlines():
            row = json.loads(line)

            usage = row["MemUsage"].split("/")[0].strip()

            self.records.append({
                "elapsed_seconds": round(
                    time.perf_counter() - self.started_at, 3
                ),
                "container": row["Name"],
                "cpu_percent": float(
                    row["CPUPerc"].rstrip("%")
                ),
                "memory_mib": round(
                    memory_to_mib(usage), 3
                ),
                "pids": int(row["PIDs"]),
            })

    def loop(self):
        while not self.stop_event.is_set():
            try:
                self.sample()
            except Exception as exc:
                self.errors.append(str(exc))

            self.stop_event.wait(self.interval)

    def start(self):
        self.started_at = time.perf_counter()

        self.thread = threading.Thread(
            target=self.loop,
            daemon=True,
        )

        self.thread.start()

    def stop(self):
        self.stop_event.set()
        self.thread.join()

        return self.records

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)

        fields = [
            "elapsed_seconds",
            "container",
            "cpu_percent",
            "memory_mib",
            "pids",
        ]

        with path.open("w", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=fields,
            )

            writer.writeheader()
            writer.writerows(self.records)


class Benchmark:
    def __init__(self, base_url, output_dir):
        self.base_url = base_url.rstrip("/")
        self.output_dir = output_dir
        self.results = {}

    def request(
        self,
        method,
        path,
        token=None,
        payload=None,
        raw_body=None,
        content_type="application/json",
    ):
        headers = {}

        if token:
            headers["Authorization"] = f"Bearer {token}"

        body = raw_body

        if payload is not None:
            body = json.dumps(payload).encode("utf-8")

        if body is not None:
            headers["Content-Type"] = content_type

        req = Request(
            self.base_url + path,
            data=body,
            headers=headers,
            method=method,
        )

        start = time.perf_counter()

        try:
            with urlopen(req, timeout=120) as response:
                status = response.status
                content = response.read()

        except HTTPError as exc:
            status = exc.code
            content = exc.read()

        elapsed = (
            time.perf_counter() - start
        ) * 1000

        return status, content, elapsed

    def register_user(self):
        credentials = {
            "email": (
                f"benchmark-{uuid.uuid4().hex}@example.com"
            ),
            "password": secrets.token_hex(16),
        }

        status, _, _ = self.request(
            "POST",
            "/api/v1/auth/register",
            payload=credentials,
        )

        if status != 201:
            raise RuntimeError(
                f"Registration failed: HTTP {status}"
            )

        status, content, _ = self.request(
            "POST",
            "/api/v1/auth/login",
            payload=credentials,
        )

        if status != 200:
            raise RuntimeError(
                f"Login failed: HTTP {status}"
            )

        return json.loads(content)["access_token"]

    def startup(self):
        # Cached startup: images and volumes already exist.
        docker("compose", "down")

        start = time.perf_counter()

        docker("compose", "up", "-d")

        deadline = start + 300

        while time.perf_counter() < deadline:
            try:
                status, content, _ = self.request(
                    "GET",
                    "/api/health",
                )

                frontend_status, _, _ = self.request(
                    "GET", "/"
                )

                if (
                    status == 200
                    and frontend_status == 200
                    and json.loads(content).get("status")
                    == "healthy"
                ):
                    elapsed = time.perf_counter() - start

                    self.results["startup"] = {
                        "seconds": round(elapsed, 3)
                    }

                    return

            except Exception:
                pass

            time.sleep(0.5)

        raise RuntimeError("Startup readiness timed out")

    def idle(self, seconds=30):
        monitor = ResourceMonitor()
        monitor.start()

        time.sleep(seconds)

        monitor.stop()

        monitor.save(
            self.output_dir / "idle_resources.csv"
        )

        self.results["idle"] = {
            "duration_seconds": seconds,
            "resource_samples": len(monitor.records),
            "sampling_errors": monitor.errors,
        }

    def ingestion(self, token):
        path = DATA_DIR / "transactions_1000.csv"

        csv_data = path.read_bytes()

        boundary = uuid.uuid4().hex

        body = (
            (
                f"--{boundary}\r\n"
                'Content-Disposition: form-data; '
                'name="file"; filename="benchmark.csv"\r\n'
                "Content-Type: text/csv\r\n\r\n"
            ).encode()
            + csv_data
            + f"\r\n--{boundary}--\r\n".encode()
        )

        monitor = ResourceMonitor()
        monitor.start()

        try:
            status, content, elapsed = self.request(
                "POST",
                "/api/v1/transactions/upload",
                token=token,
                raw_body=body,
                content_type=(
                    f"multipart/form-data; boundary={boundary}"
                ),
            )

        finally:
            monitor.stop()

            monitor.save(
                self.output_dir / "ingestion_resources.csv"
            )

        if status != 201:
            raise RuntimeError(
                f"CSV upload failed: HTTP {status}"
            )

        records = json.loads(content)

        if len(records) != 1000:
            raise RuntimeError(
                f"Expected 1000 records, got {len(records)}"
            )

        self.results["ingestion"] = {
            "records": len(records),
            "duration_ms": round(elapsed, 3),
            "records_per_second": round(
                len(records) / (elapsed / 1000), 3
            ),
            "sampling_errors": monitor.errors,
        }

    def api_benchmark(
        self,
        name,
        path,
        token,
        requests=100,
        concurrency=1,
    ):
        # Warm-up requests are excluded from results.
        for _ in range(10):
            status, _, _ = self.request(
                "GET",
                path,
                token=token,
            )

            if status != 200:
                raise RuntimeError(
                    f"Warm-up failed: HTTP {status}"
                )

        def execute(_):
            try:
                status, _, elapsed = self.request(
                    "GET",
                    path,
                    token=token,
                )

                return status, elapsed

            except Exception:
                return 0, None

        monitor = ResourceMonitor()
        monitor.start()

        start = time.perf_counter()

        try:
            with ThreadPoolExecutor(
                max_workers=concurrency
            ) as executor:
                responses = list(
                    executor.map(
                        execute,
                        range(requests),
                    )
                )

            wall_seconds = time.perf_counter() - start

        finally:
            monitor.stop()

            monitor.save(
                self.output_dir / f"{name}_resources.csv"
            )

        latencies = [
            latency
            for status, latency in responses
            if status == 200 and latency is not None
        ]

        errors = requests - len(latencies)

        result = summarize(latencies) if latencies else {}

        result.update({
            "requests": requests,
            "concurrency": concurrency,
            "successful_requests": len(latencies),
            "failed_requests": errors,
            "error_rate_percent": (
                errors / requests * 100
            ),
            "wall_seconds": round(wall_seconds, 3),
            "requests_per_second": round(
                len(latencies) / wall_seconds, 3
            ),
            "sampling_errors": monitor.errors,
        })

        self.results[name] = result

        with (
            self.output_dir / f"{name}_latencies.csv"
        ).open("w", newline="") as f:

            writer = csv.writer(f)

            writer.writerow([
                "request",
                "http_status",
                "latency_ms",
            ])

            for i, (status, latency) in enumerate(responses):
                writer.writerow([
                    i + 1,
                    status,
                    latency,
                ])

    def run(self):
        self.output_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        print("Benchmarking cached application startup...")
        self.startup()

        print("Allowing application to settle...")
        time.sleep(15)

        print("Measuring idle resource consumption...")
        self.idle()

        print("Creating benchmark user...")
        token = self.register_user()

        print("Benchmarking CSV ingestion...")
        self.ingestion(token)

        print("Benchmarking sequential transaction retrieval...")
        self.api_benchmark(
            "transactions_sequential",
            "/api/v1/transactions/",
            token,
            requests=100,
            concurrency=1,
        )

        print("Benchmarking concurrent transaction retrieval...")
        self.api_benchmark(
            "transactions_concurrent",
            "/api/v1/transactions/",
            token,
            requests=100,
            concurrency=5,
        )

        print("Benchmarking financial forecasting...")
        self.api_benchmark(
            "forecast",
            "/api/v1/analytics/forecast",
            token,
            requests=30,
            concurrency=1,
        )

        return self.results


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--environment",
        required=True,
        choices=["local", "vmware", "aws"],
    )

    parser.add_argument(
        "--trial",
        type=int,
        required=True,
    )

    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1",
    )

    args = parser.parse_args()

    output_dir = (
        ROOT / "benchmarks" / "results"
        / args.environment
        / f"trial_{args.trial}"
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    benchmark = Benchmark(
        args.base_url,
        output_dir,
    )

    report = {
        "environment": args.environment,
        "trial": args.trial,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "git_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            text=True,
        ).strip(),
        "docker_version": docker("--version"),
        "compose_version": docker("compose", "version"),
        "status": "running",
    }

    try:
        benchmark.run()
        report["status"] = "complete"

    except Exception as exc:
        report["status"] = "failed"
        report["error"] = str(exc)
        raise

    finally:
        report["results"] = benchmark.results

        output = output_dir / "summary.json"

        output.write_text(
            json.dumps(report, indent=2),
            encoding="utf-8",
        )

        print(f"\nResults saved to {output}")


if __name__ == "__main__":
    main()
