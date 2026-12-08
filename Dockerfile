
FROM python:3.13-slim

WORKDIR /app

# Install Python dependencies
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt

# Copy application code and documents
COPY app/ ./app/
COPY docs/ ./docs/
COPY tests/ ./tests/
# Run the API
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
