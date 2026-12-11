from collections.abc import Iterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from psycopg import Connection
from psycopg_pool import ConnectionPool
from psycopg.conninfo import make_conninfo
from app.config import settings
from app.models import CREATE_DOCUMENTS_TABLE, CREATE_SEARCH_INDEX

database_password = settings.DB_PASSWORD_FILE.read_text(
    encoding="utf-8"
).strip()

database_url = make_conninfo(
    host=settings.DB_HOST,
    port=settings.DB_PORT,
    dbname=settings.DB_NAME,
    user=settings.DB_USER,
    password=database_password,
)

pool = ConnectionPool(
    conninfo=database_url,
    min_size=2,
    max_size=10,
    open=False,
)


def initialize_database(conn: Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(CREATE_DOCUMENTS_TABLE)
        cur.execute(CREATE_SEARCH_INDEX)

        cur.execute("SELECT COUNT(*) FROM documents")
        document_count = cur.fetchone()[0]

        if document_count == 0:
            docs_dir = Path(settings.DOCS_DIR)

            for file_path in docs_dir.glob("*.md"):
                body = file_path.read_text(encoding="utf-8")

                cur.execute(
                    """
                    INSERT INTO documents (name, body)
                    VALUES (%s, %s)
                    ON CONFLICT (name) DO NOTHING
                    """,
                    (file_path.name, body),
                )


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool.open(wait=True)

    app.state.db_pool = pool

    try:
        with pool.connection() as conn:
            initialize_database(conn)
        yield
    finally:
        pool.close()


def get_db_connection(request: Request) -> Iterator[Connection]:
    pool = request.app.state.db_pool

    with pool.connection() as conn:
        yield conn
