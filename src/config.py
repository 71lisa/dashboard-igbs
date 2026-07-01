from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "instagram_analytics.db"

IG_CLEANED = DATA_DIR / "ig_insight_cleaned.csv"
FE_PROCESSED = DATA_DIR / "fe_processed_insight.csv"
ML_DATASET = DATA_DIR / "dataset_final_model.csv"
MODEL_DIR = DATA_DIR / "models"

DAY_NAMES = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
