"""Tests for GET /api/formats endpoint."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.config.formats import FORMAT_MODES
from app.main import app


@pytest.fixture
def client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.asyncio
async def test_get_formats_returns_all_modes(client):
    """Endpoint returns every format mode in the registry."""
    async with client as c:
        resp = await c.get("/api/formats")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == len(FORMAT_MODES)


@pytest.mark.asyncio
async def test_get_formats_contains_expected_fields(client):
    """Each item has the required FormatMode fields."""
    async with client as c:
        resp = await c.get("/api/formats")
    item = resp.json()[0]
    assert set(item.keys()) == {
        "name", "code", "category", "time_limit_seconds",
        "rubric_weights", "enabled",
    }


@pytest.mark.asyncio
async def test_get_formats_enabled_modes(client):
    """MVP-enabled formats (OO, IX, USX, MX, EXC) are marked enabled."""
    async with client as c:
        resp = await c.get("/api/formats")
    data = resp.json()
    enabled_codes = {f["code"] for f in data if f["enabled"]}
    assert enabled_codes == {"OO", "IX", "USX", "MX", "EXC"}


@pytest.mark.asyncio
async def test_get_formats_disabled_modes_exist(client):
    """Disabled formats are present in the response."""
    async with client as c:
        resp = await c.get("/api/formats")
    data = resp.json()
    disabled = [f for f in data if not f["enabled"]]
    assert len(disabled) > 0
