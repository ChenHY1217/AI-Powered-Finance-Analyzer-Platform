import csv
import random
from datetime import date, timedelta
from pathlib import Path


SEED = 42

DATA_DIR = Path(__file__).resolve().parent / "data"

MERCHANTS = {
    "Food & Drink": [
        "Starbucks Coffee", "Dunkin Coffee",
        "Chipotle Mexican Grill", "Subway Sandwiches",
    ],
    "Transportation": [
        "Uber Ride", "Lyft Ride",
        "Shell Gas Station", "Amtrak Train",
    ],
    "Entertainment": [
        "Netflix Subscription", "Spotify Music",
        "AMC Movie Theater", "Steam Games",
    ],
    "Shopping": [
        "Amazon Marketplace", "Target Retail",
        "Best Buy Electronics", "Nike Store",
    ],
    "Groceries": [
        "Whole Foods Market", "Trader Joes Grocery",
        "Aldi Grocery", "Wegmans Food Market",
    ],
    "Utilities": [
        "National Grid Electricity", "Verizon Wireless",
        "Spectrum Internet", "City Water Bill",
    ],
    "Healthcare": [
        "CVS Pharmacy", "Walgreens Pharmacy",
        "Dental Care Clinic", "Urgent Care Clinic",
    ],
    "Travel": [
        "Marriott Hotel", "Hilton Hotel",
        "Delta Airlines", "United Airlines",
    ],
}


def generate_transactions(count=1000):
    rng = random.Random(SEED)
    output = DATA_DIR / f"transactions_{count}.csv"

    # Fixed reference date for identical datasets
    # across all three environments.
    start_date = date(2026, 9, 1)

    categories = list(MERCHANTS)

    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")

        # Omitting category forces ML inference.
        writer.writerow(["date", "merchant", "amount"])

        for i in range(count):
            category = rng.choice(categories)
            merchant = rng.choice(MERCHANTS[category])

            tx_date = start_date + timedelta(
                days=i * 90 // count
            )

            amount = rng.randint(200, 30000) / 100

            writer.writerow([
                tx_date.isoformat(),
                merchant,
                f"{amount:.2f}",
            ])

    print(f"Generated {count} transactions: {output}")


def generate_training(count=10000):
    rng = random.Random(SEED)
    output = DATA_DIR / f"training_{count}.csv"

    categories = list(MERCHANTS)

    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["merchant", "category"])

        for i in range(count):
            category = categories[i % len(categories)]
            merchant = rng.choice(MERCHANTS[category])

            # Unique synthetic descriptions satisfy
            # the trainer's duplicate validation.
            description = (
                f"{merchant} Branch {i:05d}"
            )

            writer.writerow([description, category])

    print(f"Generated {count} training records: {output}")


if __name__ == "__main__":
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    generate_transactions()
    generate_training()
