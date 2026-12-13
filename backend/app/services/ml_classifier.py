import logging
import os
from pathlib import Path

import joblib

logger = logging.getLogger(__name__)

DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parents[1]
    / "static"
    / "models"
    / "merchant_classifier.pkl"
)

class MLClassifierService:

    def __init__(self):
        self.pipeline = None
        self.model_path = self._resolve_model_path()

        self._load_model()

    @staticmethod
    def _resolve_model_path() -> Path:
        """
        Prefer an explicitly deployed model when available.
        Otherwise, use the bundled default model.
        """

        custom_path = os.getenv("ML_MODEL_PATH")

        if custom_path:
            custom_model = Path(custom_path)

            if custom_model.is_file():
                return custom_model

        return DEFAULT_MODEL_PATH

    def _load_model(self):
        if not self.model_path.is_file():
            raise RuntimeError(
                "No classifier model available. "
                "Build the backend image or run the training script."
            )

        try:
            self.pipeline = joblib.load(self.model_path)

            logger.info(
                "Classifier loaded from %s",
                self.model_path,
            )

        except Exception as exc:
            raise RuntimeError(
                "Failed to load the classifier model."
            ) from exc

    def predict_category(self, merchant: str) -> str:

        if not merchant or not merchant.strip():
            return "Uncategorized"

        try:
            prediction = self.pipeline.predict(
                [merchant.strip().lower()]
            )

            return str(prediction[0])

        except Exception:
            logger.warning("Merchant classification failed")

            return "Uncategorized"

classifier_service = MLClassifierService()