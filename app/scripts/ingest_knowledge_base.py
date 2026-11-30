from pathlib import Path
import json

from app.services.rag.ingestion_service import (
    ingest_knowledge_base,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

KNOWLEDGE_BASE_DIR = (
    PROJECT_ROOT / "data" / "knowledge_base"
)

RAW_DIR = KNOWLEDGE_BASE_DIR / "raw"

MANIFEST_PATH = (
    KNOWLEDGE_BASE_DIR / "manifest.json"
)

OUTPUT_DIR = (
    KNOWLEDGE_BASE_DIR / "processed"
)


def main():

    report = ingest_knowledge_base(
        raw_dir=RAW_DIR,
        manifest_path=MANIFEST_PATH,
        output_dir=OUTPUT_DIR,
        max_chars=1800,
        overlap_chars=200,
    )

    print("\nKnowledge ingestion completed.\n")

    print(
        json.dumps(
            report,
            indent=4
        )
    )


if __name__ == "__main__":
    main()