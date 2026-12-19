
import argparse
import json
import secrets
import sys
import time
import uuid

from datetime import date, timedelta, timezone, datetime
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError


class SmokeTest:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")
        self.results = []

    def request(
        self,
        method,
        path,
        payload=None,
        token=None,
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

        request = Request(
            self.base_url + path,
            data=body,
            headers=headers,
            method=method,
        )

        try:
            with urlopen(request, timeout=30) as response:
                status = response.status
                content = response.read()

        except HTTPError as exc:
            status = exc.code
            content = exc.read()

        try:
            content = json.loads(content.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            content = content.decode("utf-8", errors="replace")

        return status, content

    def check(self, condition, message):
        if not condition:
            raise AssertionError(message)

    def run_test(self, name, function):
        start = time.perf_counter()

        try:
            function()
            passed = True
            error = None

        except Exception as exc:
            passed = False
            error = str(exc)

        elapsed = time.perf_counter() - start

        self.results.append({
            "test": name,
            "passed": passed,
            "duration_ms": round(elapsed * 1000, 2),
            "error": error,
        })

        status = "PASS" if passed else "FAIL"

        print(f"[{status}] {name} ({elapsed:.3f}s)")

        if error:
            print(f"       {error}")

    def register_and_login(self):
        email = f"smoke-{uuid.uuid4().hex}@example.com"
        password = secrets.token_hex(16)

        credentials = {
            "email": email,
            "password": password,
        }

        status, response = self.request(
            "POST",
            "/api/v1/auth/register",
            payload=credentials,
        )

        self.check(
            status == 201,
            f"Registration returned HTTP {status}",
        )

        status, response = self.request(
            "POST",
            "/api/v1/auth/login",
            payload=credentials,
        )

        self.check(
            status == 200,
            f"Login returned HTTP {status}",
        )

        self.check(
            isinstance(response, dict)
            and bool(response.get("access_token")),
            "Login did not return an access token",
        )

        return response["access_token"]

    def upload_csv(self, token):
        # Use recent dates so forecasting tests remain
        # valid when executed in future environments.
        today = date.today()

        merchants = [
            ("Starbucks Coffee", 5.75),
            ("Uber Ride", 18.50),
            ("Netflix Subscription", 15.99),
            ("Trader Joes Grocery", 48.75),
            ("Amazon Marketplace", 35.99),
            ("Verizon Wireless", 65.00),
            ("CVS Pharmacy", 12.50),
            ("Delta Airlines", 215.00),
        ]

        rows = ["date,merchant,amount"]

        for index, (merchant, amount) in enumerate(merchants):
            tx_date = today - timedelta(days=8 - index)

            rows.append(
                f"{tx_date.isoformat()},{merchant},{amount}"
            )

        csv_content = "\n".join(rows) + "\n"

        boundary = uuid.uuid4().hex

        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; '
            'name="file"; filename="smoke-test.csv"\r\n'
            "Content-Type: text/csv\r\n\r\n"
            f"{csv_content}\r\n"
            f"--{boundary}--\r\n"
        ).encode("utf-8")

        return self.request(
            "POST",
            "/api/v1/transactions/upload",
            token=token,
            raw_body=body,
            content_type=(
                f"multipart/form-data; boundary={boundary}"
            ),
        )

    def run(self):
        state = {}

        def frontend():
            status, _ = self.request("GET", "/")
            self.check(status == 200, f"HTTP {status}")

        def readiness():
            status, response = self.request(
                "GET", "/api/health"
            )

            self.check(status == 200, f"HTTP {status}")

            self.check(
                response.get("status") == "healthy"
                and response.get("database") == "connected"
                and response.get("redis") == "connected",
                "Backend dependencies are not healthy",
            )

        def liveness():
            status, response = self.request(
                "GET", "/api/health/live"
            )

            self.check(
                status == 200
                and response.get("status") == "alive",
                "Liveness probe failed",
            )

        def authentication():
            state["token"] = self.register_and_login()

        def unauthorized_access():
            status, _ = self.request(
                "GET", "/api/v1/transactions/"
            )

            self.check(status == 401, f"HTTP {status}")

        def empty_transactions():
            status, response = self.request(
                "GET",
                "/api/v1/transactions/",
                token=state["token"],
            )

            self.check(status == 200, f"HTTP {status}")

            self.check(
                response == [],
                "New user already has transaction records",
            )

        def csv_upload():
            status, response = self.upload_csv(
                state["token"]
            )

            self.check(status == 201, f"HTTP {status}")

            self.check(
                isinstance(response, list)
                and len(response) == 8,
                "Expected eight uploaded transactions",
            )

            state["uploaded"] = response

        def classification():
            expected = {
                "Starbucks Coffee": "Food & Drink",
                "Uber Ride": "Transportation",
                "Netflix Subscription": "Entertainment",
                "Trader Joes Grocery": "Groceries",
                "Amazon Marketplace": "Shopping",
                "Verizon Wireless": "Utilities",
                "CVS Pharmacy": "Healthcare",
                "Delta Airlines": "Travel",
            }

            for transaction in state["uploaded"]:
                merchant = transaction["merchant"]
                actual = transaction["category"]

                self.check(
                    expected.get(merchant) == actual,
                    f"Incorrect category for {merchant}: {actual}",
                )

        def retrieve_transactions():
            status, response = self.request(
                "GET",
                "/api/v1/transactions/",
                token=state["token"],
            )

            self.check(status == 200, f"HTTP {status}")

            self.check(
                isinstance(response, list)
                and len(response) == 8,
                "Expected eight persisted transactions",
            )

            uploaded_ids = {
                tx["id"] for tx in state["uploaded"]
            }

            retrieved_ids = {
                tx["id"] for tx in response
            }

            self.check(
                uploaded_ids == retrieved_ids,
                "Retrieved transaction IDs do not match",
            )

        def forecasting():
            status, response = self.request(
                "GET",
                "/api/v1/analytics/forecast",
                token=state["token"],
            )

            self.check(status == 200, f"HTTP {status}")

            self.check(
                bool(response.get("historical")),
                "No historical data returned",
            )

            self.check(
                len(response.get("forecast", [])) == 30,
                "Expected 30 forecast days",
            )

        def user_isolation():
            second_token = self.register_and_login()

            status, response = self.request(
                "GET",
                "/api/v1/transactions/",
                token=second_token,
            )

            self.check(status == 200, f"HTTP {status}")

            self.check(
                response == [],
                "Second user can access another user's data",
            )

        def disabled_endpoints():
            for endpoint in [
                "/api/test-user",
                "/api/v1/ml/train",
            ]:
                status, _ = self.request(
                    "POST", endpoint
                )

                self.check(
                    status == 404,
                    f"{endpoint} returned HTTP {status}",
                )

        self.run_test("Frontend accessibility", frontend)
        self.run_test("Backend readiness", readiness)
        self.run_test("Backend liveness", liveness)
        self.run_test("Registration and login", authentication)
        self.run_test("Unauthenticated access", unauthorized_access)
        self.run_test("Initial empty database records", empty_transactions)
        self.run_test("CSV transaction upload", csv_upload)
        self.run_test("ML transaction classification", classification)
        self.run_test("Persisted transaction retrieval", retrieve_transactions)
        self.run_test("Financial forecasting", forecasting)
        self.run_test("Cross-user data isolation", user_isolation)
        self.run_test("Disabled development endpoints", disabled_endpoints)

        passed = sum(
            result["passed"] for result in self.results
        )

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "base_url": self.base_url,
            "total_tests": len(self.results),
            "passed": passed,
            "failed": len(self.results) - passed,
            "results": self.results,
        }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--base-url",
        default="http://localhost",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("smoke-test-results.json"),
    )

    args = parser.parse_args()

    tester = SmokeTest(args.base_url)

    print(f"\nTesting deployment: {args.base_url}\n")

    report = tester.run()

    args.output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    args.output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\n--- Test Summary ---")
    print(f"Passed: {report['passed']}")
    print(f"Failed: {report['failed']}")
    print(f"Report: {args.output}")

    sys.exit(1 if report["failed"] else 0)


if __name__ == "__main__":
    main()
