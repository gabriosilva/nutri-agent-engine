import asyncio
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

import asyncpg
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("RawDBInsert")

INSERT_QUERY = """
    INSERT INTO food_references (content, embedding, created_at, updated_at)
    VALUES ($1, $2, $3, $4)
"""


async def insert_from_csv(csv_path: str, db_url: str):
    logger.info(f"Loading CSV from: {csv_path}")
    df = pd.read_csv(csv_path)

    if "embeddings" not in df.columns or "embedding_input" not in df.columns:
        raise ValueError("CSV must contain 'embeddings' and 'embedding_input' columns.")

    # Extract all metadata columns except the excluded ones
    excluded = {"embeddings", "embedding_input"}
    metadata_cols = [col for col in df.columns if col not in excluded]

    logger.info(f"Connecting to database...")
    conn = await asyncpg.connect(dsn=db_url)
    now = datetime.utcnow()

    total = len(df)
    for i, row in df.iterrows():
        content = {col: (None if pd.isna(row[col]) else row[col]) for col in metadata_cols}
        embedding = row["embeddings"]

        await conn.execute(INSERT_QUERY, json.dumps(content), embedding, now, now)

        if (i + 1) % 100 == 0 or i == total - 1:
            logger.info(f"Inserted {i + 1}/{total} rows")

    await conn.close()
    logger.info("All rows inserted successfully.")


if __name__ == "__main__":
    csv_path = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("EMBEDDED_CSV", "../processed/taco_clean_embedded.csv")
    db_url = os.environ.get("DATABASE_URL", "").replace("+asyncpg", "")

    if not db_url:
        logger.error("DATABASE_URL environment variable is required.")
        sys.exit(1)

    if not Path(csv_path).exists():
        logger.error("CSV file not found.")
        sys.exit(1)

    asyncio.run(insert_from_csv(csv_path, db_url))
