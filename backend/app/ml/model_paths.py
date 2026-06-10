from pathlib import Path


ML_LOCAL_DIR = Path("app/ml/local_artifacts")

FEATURE_METADATA_PATH = ML_LOCAL_DIR / "feature_metadata.json"

RAW_EXPORT_DIR = Path("ml_exports")
RAW_MATCHES_JSONL_PATH = RAW_EXPORT_DIR / "matches.jsonl"
RAW_PLAYERS_JSONL_PATH = RAW_EXPORT_DIR / "players.jsonl"
HERO_METADATA_JSON_PATH = RAW_EXPORT_DIR / "heroes.json"
ITEM_METADATA_JSON_PATH = RAW_EXPORT_DIR / "items.json"

PIPELINE_NAME = "pickyourpick-xgboost-pipeline"

PROCESSING_OUTPUT_DIR = "/opt/ml/processing/output"
PROCESSING_INPUT_DIR = "/opt/ml/processing/input"
