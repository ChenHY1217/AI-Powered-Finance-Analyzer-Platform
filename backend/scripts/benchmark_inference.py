import json
import math
import statistics
import time

from app.services.ml_classifier import classifier_service


MERCHANTS = [
    "Starbucks Coffee",
    "Uber Ride",
    "Netflix Subscription",
    "Trader Joes Grocery",
    "Amazon Marketplace",
    "Verizon Wireless",
    "CVS Pharmacy",
    "Delta Airlines",
]


def main():
    # Warm up the classifier.
    for i in range(100):
        classifier_service.predict_category(
            MERCHANTS[i % len(MERCHANTS)]
        )

    latencies = []
    uncategorized = 0

    start = time.perf_counter()

    for i in range(1000):
        merchant = MERCHANTS[i % len(MERCHANTS)]

        request_start = time.perf_counter_ns()

        category = classifier_service.predict_category(
            merchant
        )

        elapsed = (
            time.perf_counter_ns() - request_start
        ) / 1_000_000

        latencies.append(elapsed)

        if category == "Uncategorized":
            uncategorized += 1

    wall_seconds = time.perf_counter() - start

    ordered = sorted(latencies)

    result = {
        "predictions": len(latencies),
        "model_path": str(classifier_service.model_path),
        "mean_ms": statistics.mean(latencies),
        "median_ms": statistics.median(latencies),
        "p95_ms": ordered[
            math.ceil(len(ordered) * 0.95) - 1
        ],
        "total_seconds": wall_seconds,
        "predictions_per_second": (
            len(latencies) / wall_seconds
        ),
        "uncategorized": uncategorized,
    }

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
