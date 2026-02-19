import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
import respx
from httpx import ASGITransport, AsyncClient

from api import app


def _mock_openai_response(data: dict) -> MagicMock:
    """Create a mock OpenAI-style chat completion response."""
    mock_message = MagicMock()
    mock_message.content = json.dumps(data)
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    return mock_response


@pytest.mark.asyncio
async def test_health():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_get_routing_config():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.get("/config/routing")
    assert resp.status_code == 200
    data = resp.json()
    assert "routes" in data
    assert "default_webhook" in data


@pytest.mark.asyncio
@respx.mock
async def test_process_ticket_full_flow():
    # Mock webhook
    respx.post("https://hooks.example.com/oncall").mock(
        return_value=httpx.Response(200)
    )

    classify_response = _mock_openai_response({
        "category": "bug",
        "severity": "CRITICAL",
        "summary": "Production database is completely down",
        "key_fields": {
            "affected_system": "postgres",
            "error_message": "FATAL: too many connections",
        },
    })

    draft_resp = _mock_openai_response({
        "subject": "Urgent: Database Outage Acknowledged",
        "body": "We are aware of the production database outage and our engineering team has been mobilized.",
        "tone": "urgent-empathetic",
    })

    with patch("llm._get_client") as mock_get_client:
        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(
            side_effect=[classify_response, draft_resp]
        )
        mock_get_client.return_value = mock_client

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as ac:
            resp = await ac.post(
                "/tickets",
                json={
                    "text": "Production database has been down for 30 minutes. All services returning 500 errors."
                },
            )

    assert resp.status_code == 200
    body = resp.json()

    assert body["ticket_id"].startswith("TKT-")
    assert body["analysis"]["category"] == "bug"
    assert body["analysis"]["severity"] == "CRITICAL"
    assert body["response_draft"]["tone"] == "urgent-empathetic"
    assert len(body["routing"]) == 1
    assert body["routing"][0]["team"] == "oncall-engineering"


@pytest.mark.asyncio
async def test_process_ticket_validation_error():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        resp = await ac.post("/tickets", json={"text": "short"})

    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_process_ticket_llm_failure():
    with patch("llm._get_client") as mock_get_client:
        mock_client = MagicMock()
        mock_client.chat.completions.create = AsyncMock(
            side_effect=Exception("API rate limit exceeded")
        )
        mock_get_client.return_value = mock_client

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as ac:
            resp = await ac.post(
                "/tickets",
                json={"text": "This is a ticket that should fail due to LLM error"},
            )

    assert resp.status_code == 502
    assert "LLM classification failed" in resp.json()["detail"]
