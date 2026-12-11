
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


def build_search_query():
    return """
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
    """
