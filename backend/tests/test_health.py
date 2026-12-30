"""Tests for health and static file endpoints."""
import pytest


@pytest.mark.asyncio
async def test_health(app_client):
    r = await app_client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_root_serves_html(app_client):
    r = await app_client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert b"Alumnx" in r.content
