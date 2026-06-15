from ml_pipeline.start_pipeline import main as start_pipeline
from ml_pipeline.src.preprocess import main as preprocess
from ml_pipeline.src.upsert_pipeline import main as upsert_pipeline


def main() -> None:
    preprocess()
    upsert_pipeline()
    start_pipeline()


if __name__ == "__main__":
    main()
