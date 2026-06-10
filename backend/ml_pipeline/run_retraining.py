from ml_pipeline.start_pipeline import main as start_pipeline
from ml_pipeline.src.export_source_data import main as export_source_data
from ml_pipeline.src.upsert_pipeline import main as upsert_pipeline


def main() -> None:
    export_source_data()
    upsert_pipeline()
    start_pipeline()


if __name__ == "__main__":
    main()
