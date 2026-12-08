import logging
import math
import os
import sys
from typing import List

import pandas as pd
from openai import AsyncOpenAI

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("EmbeddingGenerator")

API_KEY = os.environ.get("OPENAI_API_KEY", "")
MODEL = "text-embedding-3-small"
INPUT_CSV = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("INPUT_CSV", "../processed/taco_clean.csv")
file_name_to_save = INPUT_CSV.split("/")[-1].split(".")[0]
OUTPUT_CSV = f"../processed/{file_name_to_save}_embedded.csv"
BATCH_SIZE = 100

client = AsyncOpenAI(
    api_key=API_KEY,
)


async def get_embeddings_batched(texts: List[str], batch_size: int = 100) -> List[List[float]]:
    embeddings = []
    total_batches = math.ceil(len(texts) / batch_size)
    logger.info(f"Total batches to process: {total_batches}")
    for i in range(total_batches):
        batch = texts[i * batch_size:(i + 1) * batch_size]
        logger.info(f"Processing batch {i + 1}/{total_batches}...")
        response = await client.embeddings.create(input=batch, model=MODEL)
        batch_embeddings = [record.embedding for record in response.data]
        embeddings.extend(batch_embeddings)

    return embeddings


async def main():
    logger.info("Starting embedding generation...")
    df = pd.read_csv(INPUT_CSV)
    logger.info(f"Input CSV head:\n{df.head()}")
    logger.info(f"Loaded {len(df)} records from {INPUT_CSV}.")

    logger.info("Generating embeddings...")
    df["embeddings"] = await get_embeddings_batched(df["embedding_input"].tolist(), batch_size=BATCH_SIZE)
    logger.info("Embeddings generated successfully.")
    logger.info(f"Saving to {OUTPUT_CSV}...")
    df.to_csv(OUTPUT_CSV, index=False)
    logger.info(f"Embeddings saved to {OUTPUT_CSV}.")
    logger.info("Embedding generation completed.")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
