from app.clients.openai import client


async def input_to_embedding(text: str) -> str:
    """Get embedding for the provided text using OpenAI API."""
    response = await client.embeddings.create(input=text, model="text-embedding-3-small")
    return str(response.data[0].embedding)


async def multiple_input_to_embedding(texts: list[str]) -> list[str]:
    """Get embeddings for the provided texts using OpenAI API."""
    response = await client.embeddings.create(input=texts, model="text-embedding-3-small")
    return [str(record.embedding) for record in response.data]
