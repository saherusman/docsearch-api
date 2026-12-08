import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    # Starting TestClient also starts the FastAPI lifespan
    # and opens the PostgreSQL connection pool.
    with TestClient(app) as test_client:
        yield test_client


def create_test_document(client):
    """Create a document with a unique name for a test."""
    unique_name = f"pytest-{uuid.uuid4().hex}.md"

    response = client.post(
        "/documents",
        json={
            "name": unique_name,
            "body": "This document was created for automated pytest testing.",
        },
    )

    assert response.status_code == 201
    return response.json()


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["database"] == "connected"


def test_list_documents(client):
    response = client.get("/documents")

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_get_document(client):
    document = create_test_document(client)

    try:
        response = client.get(f"/documents/{document['id']}")

        assert response.status_code == 200
        assert response.json()["id"] == document["id"]
        assert response.json()["name"] == document["name"]
        assert "body" in response.json()
    finally:
        client.delete(f"/documents/{document['id']}")


def test_create_document(client):
    document = create_test_document(client)

    try:
        assert document["name"].startswith("pytest-")
        assert document["body"]
    finally:
        client.delete(f"/documents/{document['id']}")


def test_duplicate_document_returns_409(client):
    document = create_test_document(client)

    try:
        response = client.post(
            "/documents",
            json={
                "name": document["name"],
                "body": "Trying to create the same name again.",
            },
        )

        assert response.status_code == 409
    finally:
        client.delete(f"/documents/{document['id']}")


def test_search_documents(client):
    unique_term = f"pytestsearch{uuid.uuid4().hex}"
    unique_name = f"{unique_term}.md"

    create_response = client.post(
        "/documents",
        json={
            "name": unique_name,
            "body": f"This document contains {unique_term}.",
        },
    )

    assert create_response.status_code == 201
    document_id = create_response.json()["id"]

    try:
        response = client.get(
            "/search",
            params={"q": unique_term},
        )

        assert response.status_code == 200

        results = response.json()
        assert any(item["id"] == document_id for item in results)
    finally:
        client.delete(f"/documents/{document_id}")


def test_delete_document(client):
    document = create_test_document(client)

    response = client.delete(f"/documents/{document['id']}")

    assert response.status_code == 204

    get_response = client.get(f"/documents/{document['id']}")
    assert get_response.status_code == 404


def test_missing_document_returns_404(client):
    response = client.get("/documents/9223372036854775807")

    assert response.status_code == 404
