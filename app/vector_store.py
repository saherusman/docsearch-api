
import re
from uuid import NAMESPACE_URL, uuid5

from fastembed import TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from app.config import settings


COLLECTION_NAME = "docs"
VECTOR_SIZE = 384


class VectorStore:
    def __init__(self):
        self.client = QdrantClient(url=settings.QDRANT_URL)

        self.model = TextEmbedding(
            model_name=settings.EMBEDDING_MODEL
        )

        if not self.client.collection_exists(COLLECTION_NAME):
            self.client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(
                    size=VECTOR_SIZE,
                    distance=Distance.COSINE,
                ),
            )

    def split_into_chunks(self, body: str) -> list[str]:
        paragraphs = re.split(r"\n\s*\n", body.strip())

        return [
            paragraph.strip()
            for paragraph in paragraphs
            if paragraph.strip()
        ]

    def index_documents(self, documents: list[tuple[str, str]]) -> int:
        points = []

        for document_name, body in documents:
            chunks = self.split_into_chunks(body)

            embeddings = self.model.embed(chunks)

            for chunk_number, (chunk, embedding) in enumerate(
                zip(chunks, embeddings)
            ):
                point_id = str(
                    uuid5(
                        NAMESPACE_URL,
                        f"{document_name}:{chunk_number}",
                    )
                )

                points.append(
                    PointStruct(
                        id=point_id,
                        vector=embedding.tolist(),
                        payload={
                            "document": document_name,
                            "chunk": chunk_number,
                            "text": chunk,
                        },
                    )
                )

        if points:
            self.client.upsert(
                collection_name=COLLECTION_NAME,
                points=points,
                wait=True,
            )

        return len(points)

    def search(self, query: str, top_k: int = 5):
        query_vector = next(self.model.query_embed(query))

        results = self.client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector.tolist(),
            limit=top_k,
            with_payload=True,
        )

        return [
            {
                "document": point.payload["document"],
                "text": point.payload["text"],
                "score": point.score,
            }
            for point in results.points
        ]

    def is_ready(self) -> bool:
        if not self.client.collection_exists(COLLECTION_NAME):
            return False

        count = self.client.count(
            collection_name=COLLECTION_NAME,
            exact=True,
        )

        return count.count > 0

    def close(self):
        self.client.close()
