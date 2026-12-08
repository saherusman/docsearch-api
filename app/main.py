import logging
import time

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from psycopg import Connection
from pydantic import BaseModel, Field

from app.config import settings
from app.database import get_db_connection, lifespan

# Configure application logging
logging.basicConfig(
    level=settings.LOG_LEVEL.upper(),
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger(__name__)


# Request model
class DocumentCreate(BaseModel):
    name: str = Field(min_length=1)
    body: str = Field(min_length=1)


# Create FastAPI application
app = FastAPI(
    title="Document Search API",
    description="API for storing and searching documents using PostgreSQL",
    version="1.0.0",
    lifespan=lifespan,
)


# Log every HTTP request
@app.middleware("http")
async def log_requests(request, call_next):
    start_time = time.perf_counter()
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code
        return response

    finally:
        duration = (time.perf_counter() - start_time) * 1000

        logger.info(
            "%s %s status=%s duration_ms=%.2f",
            request.method,
            request.url.path,
            status_code,
            duration,
        )


# Database health endpoint
@app.get("/health")
def health():
    try:
        with app.state.db_pool.connection() as conn:
            conn.execute("SELECT 1")

        return {
            "status": "healthy",
            "database": "connected",
        }

    except Exception:
        logger.exception("Database health check failed")

        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "database": "unavailable",
            },
        )


# List documents with pagination
@app.get("/documents")
def list_documents(
    limit: int = Query(default=10, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    conn: Connection = Depends(get_db_connection),
):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, name, created_at
            FROM documents
            ORDER BY id
            LIMIT %s OFFSET %s
            """,
            (limit, offset),
        )

        rows = cur.fetchall()

    return [
        {
            "id": row[0],
            "name": row[1],
            "created_at": row[2],
        }
        for row in rows
    ]


# Get one document
@app.get("/documents/{document_id}")
def get_document(
    document_id: int,
    conn: Connection = Depends(get_db_connection),
):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, name, body, created_at
            FROM documents
            WHERE id = %s
            """,
            (document_id,),
        )

        row = cur.fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    return {
        "id": row[0],
        "name": row[1],
        "body": row[2],
        "created_at": row[3],
    }


# Create a document
@app.post("/documents", status_code=201)
def create_document(
    document: DocumentCreate,
    conn: Connection = Depends(get_db_connection),
):
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO documents (name, body)
            VALUES (%s, %s)
            ON CONFLICT (name) DO NOTHING
            RETURNING id, name, body, created_at
            """,
            (document.name, document.body),
        )

        row = cur.fetchone()

    if row is None:
        raise HTTPException(
            status_code=409,
            detail="A document with this name already exists",
        )

    return {
        "id": row[0],
        "name": row[1],
        "body": row[2],
        "created_at": row[3],
    }


# Delete a document
@app.delete("/documents/{document_id}", status_code=204)
def delete_document(
    document_id: int,
    conn: Connection = Depends(get_db_connection),
):
    with conn.cursor() as cur:
        cur.execute(
            """
            DELETE FROM documents
            WHERE id = %s
            RETURNING id
            """,
            (document_id,),
        )

        deleted = cur.fetchone()

    if deleted is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )


# Search documents using PostgreSQL full-text search
@app.get("/search")
def search_documents(
    q: str = Query(min_length=1),
    top_k: int = Query(default=5, ge=1, le=20),
    conn: Connection = Depends(get_db_connection),
):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                id,
                name,
                ts_rank(
                    to_tsvector('english', name || ' ' || body),
                    plainto_tsquery('english', %s)
                ) AS rank,
                ts_headline(
                    'english',
                    body,
                    plainto_tsquery('english', %s),
                    'StartSel=<b>, StopSel=</b>, MaxWords=35, MinWords=15'
                ) AS snippet
            FROM documents
            WHERE to_tsvector('english', name || ' ' || body)
                  @@ plainto_tsquery('english', %s)
            ORDER BY rank DESC
            LIMIT %s
            """,
            (q, q, q, top_k),
        )

        rows = cur.fetchall()

    return [
        {
            "id": row[0],
            "name": row[1],
            "rank": row[2],
            "snippet": row[3],
        }
        for row in rows
    ]
