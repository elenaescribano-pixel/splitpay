"""Tests of CORS: which web pages can call the API from a browser.

The browser sends the address of the page in the Origin header. The API answers
with Access-Control-Allow-Origin only if that origin is in CORS_ORIGINS
(by default http://localhost:5500, see settings.py).
"""

ALLOWED = "http://localhost:5500"
OTHER = "https://another-site.example.com"


def test_an_allowed_origin_can_read_the_answers(client):
    response = client.get("/api/members", headers={"Origin": ALLOWED})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ALLOWED


def test_another_origin_gets_no_permission(client):
    response = client.get("/api/members", headers={"Origin": OTHER})

    # The API still answers, but without this header the browser hides the answer.
    assert "access-control-allow-origin" not in response.headers


def test_the_browser_can_ask_before_changing_data(client):
    # Before a PUT with JSON, the browser first asks with OPTIONS (a "preflight").
    response = client.options(
        "/api/members/1",
        headers={
            "Origin": ALLOWED,
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )

    assert response.status_code == 200
    assert "PUT" in response.headers["access-control-allow-methods"]
