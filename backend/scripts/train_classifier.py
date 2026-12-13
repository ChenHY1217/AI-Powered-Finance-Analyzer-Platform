import argparse
import csv
import os
import tempfile
import time
from collections import Counter
from pathlib import Path

import joblib
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split

from app.services.classifier_pipeline import build_classifier

BACKEND_DIR = Path(__file__).resolve().parents[1]

DEFAULT_DATASET = (
    BACKEND_DIR / "data" / "training_dataset.csv"
)

DEFAULT_OUTPUT = (
    BACKEND_DIR
    / "app"
    / "static"
    / "models"
    / "merchant_classifier.pkl"
)

def load_dataset(dataset_path: Path):
    merchants = []
    categories = []
    seen = set()

    with dataset_path.open(
        "r",
        encoding="utf-8-sig",
        newline="",
    ) as csv_file:

        reader = csv.DictReader(csv_file)

        required = {"merchant", "category"}

        if not required.issubset(reader.fieldnames or []):
            raise ValueError(
                "Dataset must contain merchant and category columns."
            )

        for row in reader:
            merchant = (row["merchant"] or "").strip().lower()
            category = (row["category"] or "").strip()

            if not merchant or not category:
                continue

            if category.lower() == "uncategorized":
                continue

            if merchant in seen:
                raise ValueError(
                    f"Duplicate merchant: {merchant}"
                )

            seen.add(merchant)

            merchants.append(merchant)
            categories.append(category)

    class_counts = Counter(categories)

    if len(class_counts) < 2:
        raise ValueError(
            "At least two categories are required."
        )

    if min(class_counts.values()) < 4:
        raise ValueError(
            "Each category must contain at least four examples."
        )

    return merchants, categories


def save_model(pipeline, output_path: Path):
    """
    Write the model atomically so an interrupted training
    process cannot overwrite a working model with a partial file.
    """

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with tempfile.NamedTemporaryFile(
        dir=output_path.parent,
        suffix=".pkl",
        delete=False,
    ) as temp_file:
        temp_path = Path(temp_file.name)

    try:
        joblib.dump(pipeline, temp_path, compress=3)

        temp_path.chmod(0o644)

        os.replace(temp_path, output_path)

    finally:
        temp_path.unlink(missing_ok=True)


def train(dataset_path: Path, output_path: Path):

    start_time = time.perf_counter()

    X, y = load_dataset(dataset_path)

    print(f"Dataset: {dataset_path}")
    print(f"Training records: {len(X)}")
    print(f"Categories: {dict(Counter(y))}")

    # Reproducible, stratified evaluation split
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.25,
        random_state=42,
        stratify=y,
    )

    evaluation_model = build_classifier()

    evaluation_model.fit(X_train, y_train)

    predictions = evaluation_model.predict(X_test)

    accuracy = accuracy_score(y_test, predictions)

    print("\n--- Evaluation Results ---")
    print(f"Evaluation training samples: {len(X_train)}")
    print(f"Held-out test samples: {len(X_test)}")
    print(f"Accuracy: {accuracy:.4f}")

    print(
        classification_report(
            y_test,
            predictions,
            zero_division=0,
        )
    )

    # Train the final deployable model using all records.
    final_model = build_classifier()
    final_model.fit(X, y)

    save_model(final_model, output_path)

    elapsed = time.perf_counter() - start_time

    print("\n--- Training Complete ---")
    print(f"Model saved to: {output_path}")
    print(f"Model size: {output_path.stat().st_size} bytes")
    print(f"Total elapsed time: {elapsed:.4f} seconds")


def main():
    parser = argparse.ArgumentParser(
        description="Train the merchant category classifier."
    )

    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET,
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
    )

    args = parser.parse_args()

    train(args.dataset, args.output)


if __name__ == "__main__":
    main()
