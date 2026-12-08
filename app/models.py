CREATE_DOCUMENTS_TABLE = """
CREATE TABLE IF NOT EXISTS documents (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    body TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


CREATE_SEARCH_INDEX = """
CREATE INDEX IF NOT EXISTS documents_search_idx
ON documents
USING GIN (
    to_tsvector('english', name || ' ' || body)
);
"""
