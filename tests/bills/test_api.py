"""Tests for the Bills API and frontend migration."""

from pathlib import Path


def test_bills_frontend_files_exist():
    """The Bills page uses the shared static frontend."""
    frontend = Path(__file__).resolve().parents[2] / "frontend"

    html = (frontend / "bills.html").read_text(encoding="utf-8")
    javascript = (frontend / "bills.js").read_text(encoding="utf-8")

    assert '<script src="config.js" defer></script>' in html
    assert '<script src="nav.js" defer></script>' in html
    assert '<script src="bills.js" defer></script>' in html
    assert 'id="bill-form"' in html
    assert 'id="bills"' in html
    assert "API_BASE" in javascript


def test_old_bills_route_removed(client):
    """The API no longer serves the standalone Bills HTML page."""
    response = client.get("/bills")

    assert response.status_code == 404
