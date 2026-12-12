FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FASTEMBED_CACHE_PATH=/opt/fastembed_cache

ARG APP_VERSION=development
ENV APP_VERSION=${APP_VERSION}
LABEL org.opencontainers.image.source="https://github.com/saherusman/docsearch-api" \
      org.opencontainers.image.title="docsearch-api" \
      org.opencontainers.image.description="Document Search API"

COPY requirements.txt requirements-dev.txt ./

RUN pip install --no-cache-dir -r requirements-dev.txt

# Download embedding model during image build
RUN python -c "from fastembed import TextEmbedding; list(TextEmbedding(model_name='BAAI/bge-small-en-v1.5').embed(['model download test']))"

COPY app/ ./app/
COPY docs/ ./docs/
COPY tests/ ./tests/

# Create non-root user and allow access to model cache
RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /opt/fastembed_cache

# Run application as non-root
USER appuser

EXPOSE 8000

# Check API health
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
