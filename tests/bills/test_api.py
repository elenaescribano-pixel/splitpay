"""Tests for the Bills frontend page."""


def test_the_bills_page(client):
    """The Bills route serves an HTML page."""
    response = client.get("/bills")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<h1>Bills</h1>" in response.text
